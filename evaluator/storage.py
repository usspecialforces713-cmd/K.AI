from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
RESULTS_ROOT = ROOT / "results"
NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,47}$")


def save_result_bundle(
    checkpoint: str,
    summary: dict[str, Any],
    details: list[dict[str, Any]],
    outputs: list[dict[str, Any]],
    *,
    results_root: Path = RESULTS_ROOT,
) -> Path:
    if not NAME_PATTERN.fullmatch(checkpoint):
        raise ValueError(f"invalid checkpoint name for result storage: {checkpoint!r}")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    run_id = f"{stamp}-{uuid.uuid4().hex[:8]}"
    run_dir = results_root / checkpoint / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    errors = [
        item for item in details if item["errors"] and item["errors"] != ["GOOD"]
    ]
    documents = {
        "summary.json": summary,
        "detailed_results.json": details,
        "errors.json": errors,
        "generated_outputs.json": outputs,
    }
    try:
        for filename, document in documents.items():
            path = run_dir / filename
            temporary = path.with_suffix(path.suffix + ".tmp")
            temporary.write_text(
                json.dumps(document, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            temporary.replace(path)
    except OSError:
        for path in run_dir.iterdir():
            path.unlink()
        run_dir.rmdir()
        raise
    return run_dir


def latest_result_dirs(
    results_root: Path = RESULTS_ROOT,
) -> dict[str, Path]:
    latest: dict[str, Path] = {}
    if not results_root.is_dir():
        return latest
    for checkpoint_dir in sorted(results_root.iterdir()):
        if not checkpoint_dir.is_dir() or not NAME_PATTERN.fullmatch(checkpoint_dir.name):
            continue
        runs = [
            run_dir for run_dir in checkpoint_dir.iterdir()
            if run_dir.is_dir() and (run_dir / "summary.json").is_file()
        ]
        if runs:
            latest[checkpoint_dir.name] = max(
                runs, key=lambda path: path.name
            )
    return latest


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))
