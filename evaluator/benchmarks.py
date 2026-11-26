from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BENCHMARK = ROOT / "benchmarks" / "code_generation.json"
LANGUAGES = ("Python", "JavaScript", "PHP", "HTML", "CSS", "SQL")


def load_benchmarks(
    path: Path = DEFAULT_BENCHMARK, *, language: str | None = None
) -> list[dict[str, Any]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    tests = raw.get("tests") if isinstance(raw, dict) else raw
    if not isinstance(tests, list) or not tests:
        raise ValueError(f"benchmark must contain a non-empty tests list: {path}")

    seen: set[str] = set()
    for index, case in enumerate(tests):
        if not isinstance(case, dict):
            raise ValueError(f"benchmark test {index} must be an object")
        required = {
            "id",
            "language",
            "request",
            "expected_behavior",
            "validation_type",
            "difficulty",
        }
        missing = required - case.keys()
        if missing:
            raise ValueError(
                f"benchmark test {index} is missing fields: {', '.join(sorted(missing))}"
            )
        if case["language"] not in LANGUAGES:
            raise ValueError(f"unsupported language in test {case['id']!r}")
        if not isinstance(case["id"], str) or not case["id"] or case["id"] in seen:
            raise ValueError(f"benchmark test id must be unique: {case['id']!r}")
        seen.add(case["id"])
        if not isinstance(case["request"], str) or not case["request"].strip():
            raise ValueError(f"benchmark request cannot be empty: {case['id']}")
        if not isinstance(case.get("prefix", ""), str):
            raise ValueError(f"benchmark prefix must be text: {case['id']}")
        if case["difficulty"] not in {"easy", "medium", "hard"}:
            raise ValueError(f"unsupported difficulty in test {case['id']!r}")
        if case["validation_type"] not in {"syntax_and_behavior", "syntax_and_structure"}:
            raise ValueError(f"unsupported validation type in test {case['id']!r}")

    return [case for case in tests if language is None or case["language"] == language]
