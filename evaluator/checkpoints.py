from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKPOINT_ROOT = ROOT / "checkpoints"
CHECKPOINT_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,47}$")


def list_checkpoints(root: Path = CHECKPOINT_ROOT) -> dict[str, Path]:
    checkpoints: dict[str, Path] = {}
    default = root / "best.pt"
    if default.is_file():
        checkpoints["default"] = default
    if root.is_dir():
        for folder in sorted(root.iterdir()):
            path = folder / "best.pt"
            if folder.is_dir() and CHECKPOINT_PATTERN.fullmatch(folder.name) and path.is_file():
                checkpoints[folder.name] = path
    return checkpoints


def resolve_checkpoint(name: str, root: Path = CHECKPOINT_ROOT) -> Path:
    if name == "default":
        path = root / "best.pt"
    elif CHECKPOINT_PATTERN.fullmatch(name):
        path = root / name / "best.pt"
    else:
        raise ValueError(f"invalid checkpoint name: {name!r}")
    if not path.is_file():
        raise FileNotFoundError(f"checkpoint not found: {name}")
    return path
