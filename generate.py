"""Generate a local completion from a trained byte-level coding model."""

from __future__ import annotations

import argparse
from pathlib import Path

import torch

from model import GPTLanguageModel


def encode_prompt(prompt: str, context_size: int) -> list[int]:
    prompt_bytes = prompt.encode("utf-8")
    if len(prompt_bytes) > context_size:
        unit = "byte" if context_size == 1 else "bytes"
        raise ValueError(
            f"Prompt is {len(prompt_bytes)} bytes, but this model's context "
            f"window is {context_size} {unit}. Shorten the task or code prefix."
        )
    return list(prompt_bytes)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--max-new-tokens", type=int, default=300)
    parser.add_argument("--temperature", type=float, default=0.8)
    parser.add_argument("--top-k", type=int, default=56)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.max_new_tokens < 0:
        raise ValueError("max-new-tokens cannot be negative")
    if not args.checkpoint.is_file():
        raise FileNotFoundError(f"checkpoint not found: {args.checkpoint}")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    checkpoint = torch.load(args.checkpoint, map_location=device, weights_only=True)
    context_size = checkpoint["model_config"]["context_size"]
    prompt_tokens = encode_prompt(args.prompt, context_size)
    model = GPTLanguageModel(**checkpoint["model_config"]).to(device)
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()

    prompt = torch.tensor(
        [prompt_tokens], dtype=torch.long, device=device
    )
    generated = model.generate(
        prompt,
        max_new_tokens=args.max_new_tokens,
        temperature=args.temperature,
        top_k=args.top_k,
    )
    print(bytes(generated[0].tolist()).decode("utf-8", errors="replace"), end="")


if __name__ == "__main__":
    main()
