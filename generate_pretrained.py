"""Generate code with a pretrained model, optionally using a LoRA adapter."""

from __future__ import annotations

import argparse
from pathlib import Path

from pretrained_engine import DEFAULT_MODEL_ID, GenerationSettings, PretrainedEngine


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-id", default=DEFAULT_MODEL_ID)
    parser.add_argument("--adapter", type=Path)
    parser.add_argument("--language", required=True)
    parser.add_argument("--task", required=True)
    parser.add_argument("--prompt", default="", help="existing code to continue")
    parser.add_argument("--required-name", action="append", default=[])
    parser.add_argument("--max-new-tokens", type=int, default=256)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--top-p", type=float, default=0.9)
    parser.add_argument("--seed", type=int, default=20261006)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.max_new_tokens < 1:
        raise ValueError("max-new-tokens must be positive")
    if not 0 <= args.temperature <= 2:
        raise ValueError("temperature must be between 0 and 2")
    if not 0 < args.top_p <= 1:
        raise ValueError("top-p must be in (0, 1]")
    engine = PretrainedEngine(args.model_id, adapter=args.adapter)
    completion = engine.generate(
        args.language,
        args.task,
        code_prefix=args.prompt,
        required_names=args.required_name or None,
        settings=GenerationSettings(
            max_new_tokens=args.max_new_tokens,
            temperature=args.temperature,
            top_p=args.top_p,
            seed=args.seed,
        ),
    )
    print(completion, end="")


if __name__ == "__main__":
    main()
