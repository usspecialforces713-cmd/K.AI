"""Combine cataloged local datasets into one training/validation corpus."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=Path("data"))
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="defaults to <data-root>/combined",
    )
    parser.add_argument(
        "--datasets",
        help="comma-separated catalog names to include; defaults to all",
    )
    parser.add_argument(
        "--holdout-datasets",
        help="comma-separated projects reserved entirely for data/combined/test.txt",
    )
    parser.add_argument("--context-size", type=int, default=128)
    return parser.parse_args()


def combine_datasets(
    data_root: Path,
    output_dir: Path,
    *,
    datasets: tuple[str, ...] | None = None,
    holdout_datasets: tuple[str, ...] = (),
    context_size: int = 128,
) -> dict[str, object]:
    if context_size < 1:
        raise ValueError("context-size must be positive")
    catalog_path = data_root / "catalog.json"
    if not catalog_path.is_file():
        raise FileNotFoundError(f"dataset catalog not found: {catalog_path}")
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    catalog_datasets = catalog.get("datasets")
    if not isinstance(catalog_datasets, dict):
        raise ValueError(f"invalid dataset catalog format: {catalog_path}")

    held_out = sorted(set(holdout_datasets))
    selected = (
        sorted(set(datasets))
        if datasets is not None
        else sorted(set(catalog_datasets) - set(held_out))
    )
    if not selected:
        raise ValueError("no training datasets selected")
    overlap = sorted(set(selected) & set(held_out))
    if overlap:
        raise ValueError(
            "datasets cannot be used for both training and holdout: "
            + ", ".join(overlap)
        )
    missing = [
        name
        for name in selected + held_out
        if name not in catalog_datasets
    ]
    if missing:
        raise ValueError(
            f"dataset names not found in catalog: {', '.join(sorted(set(missing)))}"
        )

    train_parts: list[bytes] = []
    val_parts: list[bytes] = []
    test_parts: list[bytes] = []
    included: list[dict[str, object]] = []
    for name in selected + held_out:
        if (
            name in {".", ".."}
            or Path(name).name != name
            or any(character in name for character in '<>:"/\\|?*')
        ):
            raise ValueError(f"invalid dataset name in catalog: {name!r}")
        dataset_dir = data_root / name
        train_path = dataset_dir / "train.txt"
        val_path = dataset_dir / "val.txt"
        if not train_path.is_file() or not val_path.is_file():
            raise FileNotFoundError(
                f"dataset {name!r} is missing train.txt or val.txt under {dataset_dir}"
            )

        train_bytes = train_path.read_bytes()
        val_bytes = val_path.read_bytes()
        if not train_bytes or not val_bytes:
            raise ValueError(f"dataset {name!r} has an empty train or validation file")
        if name in held_out:
            test_parts.extend((train_bytes, val_bytes))
        else:
            train_parts.append(train_bytes)
            val_parts.append(val_bytes)
        included.append(
            {
                "name": name,
                "train_bytes": len(train_bytes),
                "val_bytes": len(val_bytes),
                "held_out": name in held_out,
            }
        )

    train_content = b"\n\n".join(train_parts)
    val_content = b"\n\n".join(val_parts)
    test_content = b"\n\n".join(test_parts)
    if len(train_content) <= context_size or len(val_content) <= context_size:
        raise ValueError(
            f"combined files must each exceed {context_size} bytes; got "
            f"{len(train_content)} training bytes and {len(val_content)} "
            "validation bytes"
        )
    if held_out and len(test_content) <= context_size:
        raise ValueError(
            f"held-out project data must exceed {context_size} bytes; got "
            f"{len(test_content)} bytes"
        )

    if output_dir.resolve() == data_root.resolve():
        raise ValueError("output-dir cannot be the data root folder")
    train_output = output_dir / "train.txt"
    val_output = output_dir / "val.txt"
    output_dir.mkdir(parents=True, exist_ok=True)
    for destination, content in (
        (train_output, train_content),
        (val_output, val_content),
    ):
        temporary = destination.with_name(f"{destination.name}.tmp")
        temporary.write_bytes(content)
        temporary.replace(destination)

    result: dict[str, object] = {
        "datasets": included,
        "train_path": train_output,
        "val_path": val_output,
        "train_bytes": len(train_content),
        "val_bytes": len(val_content),
    }
    if held_out:
        test_output = output_dir / "test.txt"
        temporary = test_output.with_name(f"{test_output.name}.tmp")
        temporary.write_bytes(test_content)
        temporary.replace(test_output)
        result["test_path"] = test_output
        result["test_bytes"] = len(test_content)
    return result


def main() -> None:
    args = parse_args()
    selected = (
        tuple(name.strip() for name in args.datasets.split(",") if name.strip())
        if args.datasets is not None
        else None
    )
    holdout = (
        tuple(
            name.strip()
            for name in args.holdout_datasets.split(",")
            if name.strip()
        )
        if args.holdout_datasets is not None
        else ()
    )
    result = combine_datasets(
        args.data_root,
        args.output_dir or args.data_root / "combined",
        datasets=selected,
        holdout_datasets=holdout,
        context_size=args.context_size,
    )
    print("Included datasets:")
    for dataset in result["datasets"]:
        print(
            f"  {dataset['name']}: {dataset['train_bytes']:,} train bytes, "
            f"{dataset['val_bytes']:,} validation bytes"
        )
    print(
        f"Combined training: {result['train_bytes']:,} bytes -> "
        f"{result['train_path']}"
    )
    print(
        f"Combined validation: {result['val_bytes']:,} bytes -> "
        f"{result['val_path']}"
    )
    print(
        "Validation files are combined only from each selected dataset's "
        "validation split; they are not added to training."
    )
    if "test_path" in result:
        print(
            f"Project-held-out test: {result['test_bytes']:,} bytes -> "
            f"{result['test_path']}"
        )
        print("Held-out project files are excluded from training and validation.")


if __name__ == "__main__":
    main()
