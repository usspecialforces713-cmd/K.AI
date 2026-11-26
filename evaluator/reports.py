from __future__ import annotations

from typing import Any

from .benchmarks import LANGUAGES
from .storage import latest_result_dirs, read_json


def load_latest_summaries(results_root=None) -> dict[str, dict[str, Any]]:
    if results_root is None:
        runs = latest_result_dirs()
    else:
        runs = latest_result_dirs(results_root)
    return {
        checkpoint: read_json(path / "summary.json")
        for checkpoint, path in runs.items()
    }


def compare_summaries(
    summaries: dict[str, dict[str, Any]], checkpoints: list[str]
) -> dict[str, Any]:
    missing = [name for name in checkpoints if name not in summaries]
    if missing:
        raise ValueError("missing evaluation summaries for: " + ", ".join(missing))
    rows = [
        {
            "checkpoint": name,
            "overall_score": summaries[name]["overall_score"],
            "score_by_language": summaries[name]["score_by_language"],
            "checkpoint_step": summaries[name]["checkpoint_step"],
        }
        for name in checkpoints
    ]
    regressions: list[dict[str, Any]] = []
    for previous, current in zip(rows, rows[1:]):
        languages = set(previous["score_by_language"]) | set(current["score_by_language"])
        for language in sorted(languages):
            before = previous["score_by_language"].get(language)
            after = current["score_by_language"].get(language)
            if before is None or after is None:
                continue
            delta = round(after - before, 2)
            regressions.append(
                {
                    "from_checkpoint": previous["checkpoint"],
                    "to_checkpoint": current["checkpoint"],
                    "language": language,
                    "change_points": delta,
                    "status": "improved" if delta > 0 else "regressed" if delta < 0 else "unchanged",
                }
            )
    return {"checkpoints": rows, "changes": regressions}


def render_summary(summary: dict[str, Any]) -> str:
    lines = [
        f"Checkpoint: {summary['checkpoint']} (step {summary['checkpoint_step']})",
        f"Overall score: {summary['overall_score']:.2f}/100",
        f"Validation loss: {summary['checkpoint_val_loss']:.4f}",
        f"Passed tests: {summary['passed_tests']}/{summary['total_tests']}",
        f"Syntax success: {summary['syntax_success_rate']}%",
        f"Task success: {summary['task_success_rate']}%",
        f"Behavior success: {summary['behavioral_success_rate']}%",
        "",
        "Language scores:",
    ]
    for language in LANGUAGES:
        value = summary["score_by_language"].get(language)
        if value is not None:
            lines.append(f"  {language:<12} {value:.2f}%")
    lines.extend(("", "Most frequent errors:"))
    if summary["error_frequency"]:
        lines.extend(
            f"  {error:<24} {count}"
            for error, count in summary["error_frequency"].items()
        )
    else:
        lines.append("  None")
    return "\n".join(lines)
