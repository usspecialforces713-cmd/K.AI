from __future__ import annotations

import json
import hashlib
import time
from pathlib import Path
from typing import Any

import torch

from .benchmarks import DEFAULT_BENCHMARK, load_benchmarks
from .checkpoints import resolve_checkpoint
from .generation import generate, load_model
from .judge import evaluate_with_ai
from .scoring import DEFAULT_WEIGHTS, score_case, summarize
from .sandbox import run_python_behavior
from .storage import save_result_bundle
from .validators import validate_output

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = Path(__file__).resolve().parent / "config.json"


def load_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    config = json.loads(path.read_text(encoding="utf-8"))
    weights = config.get("score_weights")
    if not isinstance(weights, dict) or set(weights) != set(DEFAULT_WEIGHTS):
        raise ValueError(f"invalid score_weights configuration: {path}")
    if any(not isinstance(value, (int, float)) or value < 0 for value in weights.values()):
        raise ValueError("score weights must be non-negative numbers")
    return config


def evaluate_checkpoint(
    checkpoint_name: str,
    *,
    benchmark_path: Path = DEFAULT_BENCHMARK,
    config: dict[str, Any] | None = None,
    language: str | None = None,
    use_ai_judge: bool = False,
    sandbox_behavior: bool = False,
    results_root: Path | None = None,
    engine: str = "scratch",
    model_id: str | None = None,
    adapter: Path | None = None,
) -> tuple[Path, dict[str, Any]]:
    config = config or load_config()
    if engine not in {"scratch", "pretrained"}:
        raise ValueError("engine must be 'scratch' or 'pretrained'")
    cases = load_benchmarks(benchmark_path, language=language)
    if not cases:
        raise ValueError(f"no benchmark tests for language {language!r}")
    if sandbox_behavior:
        import shutil

        has_behavior_tests = any(
            case["validation_type"] == "syntax_and_behavior"
            and isinstance(case.get("checks", {}).get("behavior"), dict)
            for case in cases
        )
        if has_behavior_tests and shutil.which("docker") is None:
            raise RuntimeError(
                "Behavioral execution was requested but Docker is unavailable. "
                "Start Docker Desktop or omit --sandbox-behavior."
            )
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    generation_config = config["generation"]
    checkpoint_file: Path | None = None
    pretrained = None
    if engine == "pretrained":
        from pretrained_engine import (
            DEFAULT_MODEL_ID,
            GenerationSettings,
            PretrainedEngine,
            render_prompt,
        )

        resolved_model_id = model_id or DEFAULT_MODEL_ID
        pretrained = PretrainedEngine(resolved_model_id, adapter=adapter)
        checkpoint = {"step": 0, "val_loss": 0.0}
        checkpoint_sha256 = hashlib.sha256(
            f"{resolved_model_id}:{adapter or ''}".encode("utf-8")
        ).hexdigest()
    else:
        checkpoint_file = resolve_checkpoint(checkpoint_name)
        model, checkpoint = load_model(checkpoint_file, device)
        checkpoint_sha256 = hashlib.sha256(checkpoint_file.read_bytes()).hexdigest()

    details: list[dict[str, Any]] = []
    outputs: list[dict[str, Any]] = []

    for case in cases:
        started = time.perf_counter()
        if pretrained is not None:
            checks = case.get("checks", {})
            required_names = list(checks.get("required_functions", [])) + list(
                checks.get("required_classes", [])
            )
            output = pretrained.generate(
                case["language"],
                case["request"],
                code_prefix=case.get("prefix", ""),
                required_names=required_names or None,
                settings=GenerationSettings(
                    max_new_tokens=int(generation_config["max_new_tokens"]),
                    temperature=0.2,
                    top_p=0.95,
                    seed=int(generation_config["seed"]),
                ),
            )
            prompt = render_prompt(
                case["language"],
                case["request"],
                code_prefix=case.get("prefix", ""),
                required_names=required_names or None,
            )
        else:
            output, prompt = generate(
                model,
                case,
                device=device,
                max_new_tokens=int(generation_config["max_new_tokens"]),
                temperature=float(generation_config["temperature"]),
                top_k=int(generation_config["top_k"]),
                base_seed=int(generation_config["seed"]),
            )
        validation = validate_output(case, output)
        behavior_result: dict[str, Any] | None = None
        checks = case.get("checks", {})
        behavior_spec = checks.get("behavior") if isinstance(checks, dict) else None
        if (
            sandbox_behavior
            and case["language"] == "Python"
            and isinstance(behavior_spec, dict)
        ):
            sandbox_config = config["sandbox"]
            behavior_result = run_python_behavior(
                output,
                behavior_spec,
                image=sandbox_config["docker_image"],
                timeout_seconds=int(sandbox_config["timeout_seconds"]),
                memory=sandbox_config["memory"],
                cpus=str(sandbox_config["cpus"]),
                pids_limit=int(sandbox_config["pids_limit"]),
            )
            validation["behavioral_correctness"] = float(
                bool(behavior_result["passed"])
            )
            validation["task_fulfillment"] = float(bool(behavior_result["passed"]))
            if not behavior_result["passed"]:
                validation["errors"] = list(validation["errors"])
                if behavior_result.get("runtime_error"):
                    validation["errors"].append("RUNTIME_ERROR")
                validation["errors"].append("TASK_NOT_FULFILLED")
                validation["correct"] = False
            elif validation["syntax"] is True and validation["relevance"] == 1.0:
                validation["correct"] = True
                validation["errors"] = ["GOOD"]
        ai_evaluation: dict[str, Any] | None = None
        if use_ai_judge and validation["syntax"] is not False:
            ai_evaluation = evaluate_with_ai(
                language=case["language"],
                request=case["request"],
                generated_code=output,
                expected_behavior=case["expected_behavior"],
            )
            if validation["task_fulfillment"] is None:
                validation["task_fulfillment"] = ai_evaluation["score"]
        score = score_case(validation, config["score_weights"])
        detail = {
            "test_id": case["id"],
            "language": case["language"],
            "difficulty": case["difficulty"],
            "request": case["request"],
            "prefix": case.get("prefix", ""),
            "expected_behavior": case["expected_behavior"],
            "validation_type": case["validation_type"],
            "correct": validation["correct"],
            "score": score,
            "errors": validation["errors"],
            "validation": validation,
            "expected_language": validation.get("expected_language", case["language"]),
            "detected_languages": validation.get("detected_languages", []),
            "syntax_valid": validation.get("syntax_valid", False),
            "task_fulfilled": validation.get("task_fulfilled", False),
            "complete": validation.get("complete", False),
            "result": validation.get("result", "FAIL" if not validation["correct"] else "PASS"),
            "behavioral_run": behavior_result,
            "ai_evaluation": ai_evaluation,
            "duration_seconds": round(time.perf_counter() - started, 4),
        }
        details.append(detail)
        outputs.append(
            {
                "test_id": case["id"],
                "checkpoint": checkpoint_name,
                "prompt": prompt,
                "generated_code": output,
            }
        )

    summary = summarize(
        details,
        checkpoint=checkpoint_name,
        step=int(checkpoint["step"]),
        val_loss=float(checkpoint["val_loss"]),
        weights=config["score_weights"],
    )
    summary.update(
        {
            "benchmark_file": benchmark_path.name,
            "benchmark_tests": [case["id"] for case in cases],
            "language_filter": language,
            "device": str(device),
            "engine": engine,
            "ai_judge_enabled": use_ai_judge,
            "sandbox_behavior_enabled": sandbox_behavior,
            "checkpoint_sha256": checkpoint_sha256,
            "started_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
    )
    run_dir = save_result_bundle(
        checkpoint_name,
        summary,
        details,
        outputs,
        **({"results_root": results_root} if results_root else {}),
    )
    return run_dir, summary
