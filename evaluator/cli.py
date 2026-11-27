from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .benchmarks import DEFAULT_BENCHMARK, LANGUAGES, load_benchmarks
from .checkpoints import list_checkpoints
from .reports import compare_summaries, render_summary
from .runner import evaluate_checkpoint
from .storage import RESULTS_ROOT, latest_result_dirs, read_json


def _language(value: str) -> str:
    for language in LANGUAGES:
        if value.casefold() == language.casefold():
            return language
    raise argparse.ArgumentTypeError(
        "language must be one of " + ", ".join(LANGUAGES)
    )


def _latest_for_benchmark(
    checkpoint: str,
    benchmark_path: Path,
    *,
    language: str | None = None,
) -> tuple[Path, dict[str, Any]] | None:
    run_dir = latest_result_dirs().get(checkpoint)
    if run_dir is None:
        return None
    summary = read_json(run_dir / "summary.json")
    requested = [
        case["id"] for case in load_benchmarks(benchmark_path, language=language)
    ]
    if summary.get("benchmark_tests") != requested or summary.get("language_filter") != language:
        return None
    return run_dir, summary


def _run(
    checkpoint: str,
    benchmark_path: Path,
    *,
    language: str | None,
    use_ai_judge: bool,
    sandbox_behavior: bool,
    engine: str = "scratch",
    model_id: str | None = None,
    adapter: Path | None = None,
) -> tuple[Path, dict[str, Any]]:
    result = evaluate_checkpoint(
        checkpoint,
        benchmark_path=benchmark_path,
        language=language,
        use_ai_judge=use_ai_judge,
        sandbox_behavior=sandbox_behavior,
        engine=engine,
        model_id=model_id,
        adapter=adapter,
    )
    print(f"Saved immutable evaluation results to {result[0]}")
    return result


def _ensure_results(
    checkpoint: str,
    benchmark_path: Path,
    *,
    language: str | None,
    use_ai_judge: bool = False,
    sandbox_behavior: bool = False,
) -> tuple[Path, dict[str, Any]]:
    latest = _latest_for_benchmark(checkpoint, benchmark_path, language=language)
    if latest is not None:
        return latest
    return _run(
        checkpoint,
        benchmark_path,
        language=language,
        use_ai_judge=use_ai_judge,
        sandbox_behavior=sandbox_behavior,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="codeforge-eval",
        description="Evaluate and compare local CodeForge AI checkpoints.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list-checkpoints", help="list available local model checkpoints")

    run_parser = commands.add_parser("run", help="run the fixed benchmark on checkpoints")
    run_group = run_parser.add_mutually_exclusive_group(required=True)
    run_group.add_argument("--checkpoint")
    run_group.add_argument("--all", action="store_true", help="evaluate every discovered checkpoint")
    run_parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    run_parser.add_argument("--language", type=_language)
    run_parser.add_argument("--ai-judge", action="store_true")
    run_parser.add_argument("--sandbox-behavior", action="store_true")
    run_parser.add_argument(
        "--engine", choices=("scratch", "pretrained"), default="scratch"
    )
    run_parser.add_argument("--model-id")
    run_parser.add_argument("--adapter", type=Path)

    compare_parser = commands.add_parser(
        "compare", help="compare latest same-benchmark results or evaluate missing ones"
    )
    compare_parser.add_argument("checkpoints", nargs="+")
    compare_parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    compare_parser.add_argument("--ai-judge", action="store_true")
    compare_parser.add_argument("--sandbox-behavior", action="store_true")

    report_parser = commands.add_parser("report", help="print a checkpoint's latest summary")
    report_parser.add_argument("checkpoint")

    test_parser = commands.add_parser("test", help="run a selected language benchmark")
    test_parser.add_argument("--language", type=_language, required=True)
    test_group = test_parser.add_mutually_exclusive_group()
    test_group.add_argument("--checkpoint")
    test_group.add_argument("--all", action="store_true")
    test_parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    test_parser.add_argument("--ai-judge", action="store_true")
    test_parser.add_argument("--sandbox-behavior", action="store_true")
    test_parser.add_argument(
        "--engine", choices=("scratch", "pretrained"), default="scratch"
    )
    test_parser.add_argument("--model-id")
    test_parser.add_argument("--adapter", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "list-checkpoints":
        checkpoints = list_checkpoints()
        if not checkpoints:
            print("No checkpoints found.")
            return 0
        for name, path in checkpoints.items():
            print(f"{name}\t{path}")
        return 0

    if args.command == "run":
        if args.engine == "pretrained" and args.all:
            raise ValueError("--all only applies to scratch checkpoints")
        names = list(list_checkpoints()) if args.all else [args.checkpoint]
        if not names:
            raise ValueError("No checkpoints found.")
        for name in names:
            run_dir, summary = _run(
                name,
                args.benchmark,
                language=args.language,
                use_ai_judge=args.ai_judge,
                sandbox_behavior=args.sandbox_behavior,
                engine=args.engine,
                model_id=args.model_id,
                adapter=args.adapter,
            )
            print(render_summary(summary))
            print(f"Details: {run_dir}")
        return 0

    if args.command == "test":
        if args.engine == "pretrained" and (args.all or args.checkpoint is None):
            raise ValueError("--engine pretrained needs --checkpoint <name>")
        names = (
            list(list_checkpoints())
            if args.all or args.checkpoint is None
            else [args.checkpoint]
        )
        if not names:
            raise ValueError("No checkpoints found.")
        for name in names:
            run_dir, summary = _run(
                name,
                args.benchmark,
                language=args.language,
                use_ai_judge=args.ai_judge,
                sandbox_behavior=args.sandbox_behavior,
                engine=args.engine,
                model_id=args.model_id,
                adapter=args.adapter,
            )
            print(render_summary(summary))
            print(f"Details: {run_dir}")
        return 0

    if args.command == "report":
        run_dir = latest_result_dirs().get(args.checkpoint)
        if run_dir is None:
            raise FileNotFoundError(f"No evaluation report for {args.checkpoint!r}")
        print(render_summary(read_json(run_dir / "summary.json")))
        print(f"Details: {run_dir}")
        return 0

    if args.command == "compare":
        names = args.checkpoints
        summaries = {}
        detail_runs: dict[str, list[dict[str, Any]]] = {}
        for name in names:
            run_dir, summary = _ensure_results(
                name,
                args.benchmark,
                language=None,
                use_ai_judge=args.ai_judge,
                sandbox_behavior=args.sandbox_behavior,
            )
            summaries[name] = summary
            detail_runs[name] = read_json(run_dir / "detailed_results.json")
        comparison = compare_summaries(summaries, names)
        print("Checkpoint comparison (same benchmark):")
        print(f"{'Checkpoint':<24} {'Step':>10} {'Score':>10}")
        for row in comparison["checkpoints"]:
            print(
                f"{row['checkpoint']:<24} {row['checkpoint_step']:>10} "
                f"{row['overall_score']:>9.2f}%"
            )
        print("\nLanguage score matrix:")
        print(f"{'Checkpoint':<24}" + "".join(f"{language[:6]:>9}" for language in LANGUAGES))
        for row in comparison["checkpoints"]:
            values = row["score_by_language"]
            print(
                f"{row['checkpoint']:<24}"
                + "".join(
                    f"{(values.get(language, 0)):>8.2f}%"
                    for language in LANGUAGES
                )
            )
        print("\nChanges from each preceding checkpoint:")
        for change in comparison["changes"]:
            print(
                f"{change['to_checkpoint']} {change['language']}: "
                f"{change['change_points']:+.2f} points ({change['status']})"
            )
        previous_name: str | None = None
        for name in names:
            if previous_name is not None:
                before = {
                    item["test_id"]: item["score"]
                    for item in detail_runs[previous_name]
                }
                worse = [
                    item for item in detail_runs[name]
                    if item["test_id"] in before and item["score"] < before[item["test_id"]]
                ]
                if worse:
                    print(
                        f"\nTests worse in {name} than {previous_name}: "
                        + ", ".join(
                            f"{item['test_id']} ({before[item['test_id']]:.1f} -> {item['score']:.1f})"
                            for item in worse
                        )
                    )
            previous_name = name
        return 0
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as error:
        print(f"codeforge-eval: {error}", file=sys.stderr)
        raise SystemExit(2)
