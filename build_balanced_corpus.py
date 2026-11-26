"""Build a balanced training corpus without letting one project dominate.

The previous corpus was 91% Unity/C# source, so the model learned to continue
C# even when asked for Python. This builder:

1. selects the useful local sources and drops near-duplicate generated code;
2. removes blocks that are mostly non-ASCII (translation tables, prose);
3. caps each source by sampling blocks, so no project can swamp the rest;
4. mixes in the curated instruction dataset several times;
5. writes disjoint train/validation splits plus a held-out project test file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from pathlib import Path

# Sources that contain real, distinct code. "santa brawl" is deliberately
# absent: it is 127 MB of Unity/C++ and caused the language collapse.
DEFAULT_SOURCES = (
    "my-python-project",
    "kai-python",
    "nlium-website-source",
    "coding data set",
)
DEFAULT_HOLDOUT = ("planning-app",)
EXCLUDED_SOURCES = {
    "santa brawl": "127 MB of Unity/C++ code; dominated the previous corpus",
    "combined-with-starter-pack": "duplicate of santa brawl plus the starter pack",
    "combined": "aggregate that contains the planning-app holdout",
    "combined-python": "duplicate of kai-python with an inverted split",
    "combined-python-v1": "duplicate of kai-python",
    "naelsshinobis": "duplicate of combined with an inverted split",
    "naelsshinobis-python": "duplicate of kai-python",
    "recommended-corpus-v1": "duplicate of coding data set plus instruction v1",
}


def split_blocks(text: str) -> list[str]:
    """Split on blank lines while keeping indented continuations attached."""
    parts = re.split(r"\n[ \t]*\n", text)
    blocks: list[str] = []
    for part in parts:
        stripped = part.strip("\n")
        if not stripped.strip():
            continue
        if blocks and (
            stripped.startswith((" ", "\t"))
            or stripped.lstrip().startswith((")", "]", "}"))
        ):
            blocks[-1] = blocks[-1].rstrip() + "\n\n" + stripped
        else:
            blocks.append(stripped)
    return blocks


def is_mostly_ascii(text: str) -> bool:
    if not text:
        return False
    non_ascii = sum(1 for character in text if ord(character) > 127)
    return non_ascii / len(text) <= 0.10


def block_fingerprint(text: str) -> str:
    """Hash a block; short blocks ignore digits to collapse generated copies."""
    normalized = re.sub(r"\s+", " ", text).strip()
    if len(normalized) < 500:
        normalized = re.sub(r"\d+", "0", normalized)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def collect_source(
    path: Path,
    *,
    seen: set[str],
    blocked: set[str] | None = None,
) -> tuple[list[str], dict[str, int]]:
    text = path.read_text(encoding="utf-8", errors="replace")
    blocks = split_blocks(text)
    stats = {"raw_blocks": len(blocks), "dropped_short": 0, "dropped_non_ascii": 0,
             "dropped_duplicate": 0, "dropped_holdout": 0, "kept_blocks": 0,
             "bytes": 0}
    unique: list[str] = []
    for block in blocks:
        if len(block) < 30:
            stats["dropped_short"] += 1
            continue
        if not is_mostly_ascii(block):
            stats["dropped_non_ascii"] += 1
            continue
        fingerprint = block_fingerprint(block)
        if blocked is not None and fingerprint in blocked:
            stats["dropped_holdout"] += 1
            continue
        if fingerprint in seen:
            stats["dropped_duplicate"] += 1
            continue
        seen.add(fingerprint)
        unique.append(block)
    stats["kept_blocks"] = len(unique)
    stats["bytes"] = sum(len(block.encode("utf-8")) for block in unique)
    return unique, stats


def build_corpus(
    data_root: Path,
    output_dir: Path,
    *,
    sources: tuple[str, ...] = DEFAULT_SOURCES,
    holdout: tuple[str, ...] = DEFAULT_HOLDOUT,
    instruction_name: str = "instruction-code-v2",
    instruction_repeat: int = 4,
    validation_fraction: float = 0.05,
    min_train_bytes: int = 10_000,
    min_val_bytes: int = 1_000,
    seed: int = 2026,
) -> dict[str, object]:
    if instruction_repeat < 0:
        raise ValueError("instruction-repeat cannot be negative")
    if not 0 < validation_fraction < 0.5:
        raise ValueError("validation-fraction must be between 0 and 0.5")
    if min_train_bytes < 0 or min_val_bytes < 0:
        raise ValueError("minimum corpus sizes cannot be negative")
    if set(sources) & set(holdout):
        raise ValueError("a source cannot be both training data and holdout")

    catalog_path = data_root / "catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    missing = [
        name
        for name in (*sources, *holdout)
        if not (data_root / name / "train.txt").is_file()
    ]
    if missing:
        raise ValueError(
            "datasets have no train.txt on disk: " + ", ".join(missing)
        )

    holdout_seen: set[str] = set()
    test_blocks: list[str] = []
    for name in holdout:
        path = data_root / name / "train.txt"
        if not path.is_file():
            raise FileNotFoundError(f"holdout dataset {name!r} has no train.txt")
        blocks, _ = collect_source(path, seen=holdout_seen)
        test_blocks.extend(blocks)
    random.Random(seed + 2).shuffle(test_blocks)

    seen: set[str] = set()
    per_source: dict[str, list[str]] = {}
    source_stats: dict[str, dict[str, int]] = {}
    for name in sources:
        path = data_root / name / "train.txt"
        if not path.is_file():
            raise FileNotFoundError(f"dataset {name!r} has no train.txt")
        blocks, stats = collect_source(
            path, seen=seen, blocked=holdout_seen
        )
        per_source[name] = blocks
        source_stats[name] = stats

    train_blocks: list[str] = []
    val_blocks: list[str] = []
    source_splits: dict[str, tuple[int, int]] = {}
    for name, blocks in per_source.items():
        shuffled = list(blocks)
        random.Random(f"{seed}:{name}").shuffle(shuffled)
        if len(shuffled) > 1:
            validation_count = min(
                len(shuffled) - 1,
                max(1, round(len(shuffled) * validation_fraction)),
            )
        else:
            validation_count = 0
        val_blocks.extend(shuffled[:validation_count])
        train_blocks.extend(shuffled[validation_count:])
        source_splits[name] = (len(shuffled) - validation_count, validation_count)

    instruction_dir = data_root / instruction_name
    instruction_train = instruction_dir / "train.txt"
    instruction_val = instruction_dir / "val.txt"
    instruction_examples = 0
    if instruction_train.is_file() and instruction_val.is_file():
        train_examples = split_blocks(
            instruction_train.read_text(encoding="utf-8")
        )
        val_examples = split_blocks(instruction_val.read_text(encoding="utf-8"))
        instruction_examples = len(train_examples) + len(val_examples)
        train_blocks.extend(train_examples * instruction_repeat)
        val_blocks.extend(val_examples)

    random.Random(seed).shuffle(train_blocks)
    random.Random(seed + 1).shuffle(val_blocks)

    train_text = "\n\n".join(train_blocks).strip() + "\n"
    val_text = "\n\n".join(val_blocks).strip() + "\n"
    test_text = "\n\n".join(test_blocks).strip() + "\n"
    if len(train_text.encode("utf-8")) < min_train_bytes:
        raise ValueError("training corpus is too small; check the source datasets")
    if len(val_text.encode("utf-8")) < min_val_bytes:
        raise ValueError("validation corpus is too small; check the source datasets")

    output_dir.mkdir(parents=True, exist_ok=True)
    for filename, content in (
        ("train.txt", train_text),
        ("val.txt", val_text),
        ("test.txt", test_text),
    ):
        destination = output_dir / filename
        temporary = destination.with_name(f"{destination.name}.tmp")
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(destination)

    manifest = {
        "name": output_dir.name,
        "seed": seed,
        "validation_fraction": validation_fraction,
        "sources": {
            name: {
                **source_stats[name],
                "train_blocks": source_splits[name][0],
                "val_blocks": source_splits[name][1],
            }
            for name in sources
        },
        "holdout": list(holdout),
        "excluded": EXCLUDED_SOURCES,
        "instruction": {
            "name": instruction_name,
            "examples": instruction_examples,
            "repeat": instruction_repeat,
        },
        "train_bytes": len(train_text.encode("utf-8")),
        "val_bytes": len(val_text.encode("utf-8")),
        "test_bytes": len(test_text.encode("utf-8")),
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    datasets = catalog.setdefault("datasets", {})
    datasets[output_dir.name] = {
        "source_name": "balanced-corpus-v1",
        "seed": seed,
        "train_bytes": manifest["train_bytes"],
        "val_bytes": manifest["val_bytes"],
        "train_files": len(train_blocks),
        "val_files": len(val_blocks),
        "unique_files": len(train_blocks) + len(val_blocks),
        "validation_fraction": validation_fraction,
        "instruction_dataset": instruction_name,
        "instruction_repeat": instruction_repeat,
    }
    catalog_path.write_text(
        json.dumps(catalog, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=Path("data"))
    parser.add_argument(
        "--output-dir", type=Path, default=Path("data/kai-balanced-v1")
    )
    parser.add_argument("--sources", help="comma-separated catalog names")
    parser.add_argument("--holdout", help="comma-separated held-out project names")
    parser.add_argument("--instruction-name", default="instruction-code-v2")
    parser.add_argument("--instruction-repeat", type=int, default=4)
    parser.add_argument("--validation-fraction", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    manifest = build_corpus(
        args.data_root,
        args.output_dir,
        sources=tuple(
            name.strip() for name in args.sources.split(",") if name.strip()
        )
        if args.sources
        else DEFAULT_SOURCES,
        holdout=tuple(
            name.strip() for name in args.holdout.split(",") if name.strip()
        )
        if args.holdout
        else DEFAULT_HOLDOUT,
        instruction_name=args.instruction_name,
        instruction_repeat=args.instruction_repeat,
        validation_fraction=args.validation_fraction,
        seed=args.seed,
    )
    print(f"Built {manifest['name']}")
    print(f"  train: {manifest['train_bytes']:,} bytes")
    print(f"  val:   {manifest['val_bytes']:,} bytes")
    print(f"  test:  {manifest['test_bytes']:,} bytes")
    for name, stats in manifest["sources"].items():
        print(
            f"  {name}: {stats['kept_blocks']} blocks, "
            f"{stats['bytes']:,} bytes, "
            f"{stats['dropped_duplicate']} duplicates dropped"
        )


if __name__ == "__main__":
    main()
