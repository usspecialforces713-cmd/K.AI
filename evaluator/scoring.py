from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

DEFAULT_WEIGHTS = {
    "syntax": 25,
    "task_fulfillment": 40,
    "relevance": 15,
    "completeness": 10,
    "behavioral_correctness": 10,
}


def score_case(validation: dict[str, Any], weights: dict[str, float]) -> float:
    available = [
        (
            name,
            float(value) if value is not None else 0.0,
            float(weights.get(name, 0)),
        )
        for name, value in validation.items()
        if name in weights
        and weights.get(name, 0) > 0
        and not (name == "behavioral_correctness" and value is None)
    ]
    total_weight = sum(weight for _, _, weight in available)
    if total_weight <= 0:
        return 0.0
    return round(100 * sum(value * weight for _, value, weight in available) / total_weight, 2)


def summarize(
    details: list[dict[str, Any]],
    *,
    checkpoint: str,
    step: int,
    val_loss: float,
    weights: dict[str, float],
) -> dict[str, Any]:
    count = len(details)
    if not count:
        raise ValueError("cannot score an empty evaluation")
    by_language: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_difficulty: dict[str, list[dict[str, Any]]] = defaultdict(list)
    frequencies: Counter[str] = Counter()
    for detail in details:
        by_language[detail["language"]].append(detail)
        by_difficulty[detail["difficulty"]].append(detail)
        frequencies.update(error for error in detail["errors"] if error != "GOOD")

    def group_score(group: list[dict[str, Any]]) -> float:
        return round(sum(item["score"] for item in group) / len(group), 2)

    def success_rate(name: str, group: list[dict[str, Any]] = details) -> float | None:
        applicable = [
            item["validation"].get(name) for item in group
            if item["validation"].get(name) is not None
        ]
        if not applicable:
            return None
        return round(100 * sum(applicable) / len(applicable), 2)

    syntax = [item for item in details if item["validation"]["syntax"] is not None]
    tasks = [item for item in details if item["validation"]["task_fulfillment"] is not None]
    behavior = [
        item for item in details
        if item["validation"]["behavioral_correctness"] is not None
    ]
    return {
        "checkpoint": checkpoint,
        "checkpoint_step": step,
        "checkpoint_val_loss": val_loss,
        "total_tests": count,
        "overall_score": group_score(details),
        "passed_tests": sum(item["correct"] for item in details),
        "syntax_success_rate": success_rate("syntax", syntax),
        "task_success_rate": success_rate("task_fulfillment", tasks),
        "behavioral_success_rate": success_rate(
            "behavioral_correctness", behavior
        ),
        "score_by_language": {
            language: group_score(group)
            for language, group in sorted(by_language.items())
        },
        "score_by_difficulty": {
            difficulty: group_score(group)
            for difficulty, group in sorted(by_difficulty.items())
        },
        "error_frequency": dict(frequencies.most_common()),
        "score_weights": weights,
    }
