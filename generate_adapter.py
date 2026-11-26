"""Generate text from a fine-tuned LoRA adapter."""

from __future__ import annotations

import argparse
from pathlib import Path

import torch

from finetune import DEFAULT_MODEL


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--model-id", default=DEFAULT_MODEL)
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--max-new-tokens", type=int, default=200)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--top-p", type=float, default=0.9)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.max_new_tokens < 1:
        raise ValueError("max-new-tokens must be positive")
    if args.temperature < 0 or not 0 < args.top_p <= 1:
        raise ValueError("temperature must be non-negative and top-p in (0, 1]")
    if not args.adapter.is_dir():
        raise FileNotFoundError(f"adapter directory not found: {args.adapter}")

    try:
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as error:
        raise RuntimeError(
            "Generation dependencies are missing. Install requirements-finetune.txt."
        ) from error

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    dtype = (
        torch.bfloat16
        if device.type == "cuda" and torch.cuda.is_bf16_supported()
        else torch.float16
        if device.type == "cuda"
        else torch.float32
    )
    tokenizer = AutoTokenizer.from_pretrained(args.model_id)
    model = AutoModelForCausalLM.from_pretrained(
        args.model_id, torch_dtype=dtype, low_cpu_mem_usage=True
    )
    model = PeftModel.from_pretrained(model, args.adapter).to(device)
    model.eval()
    inputs = tokenizer(args.prompt, return_tensors="pt").to(device)
    generation_args = {
        "max_new_tokens": args.max_new_tokens,
        "pad_token_id": tokenizer.pad_token_id or tokenizer.eos_token_id,
    }
    if args.temperature > 0:
        generation_args.update(
            do_sample=True, temperature=args.temperature, top_p=args.top_p
        )
    else:
        generation_args["do_sample"] = False
    with torch.no_grad():
        generated = model.generate(**inputs, **generation_args)
    print(tokenizer.decode(generated[0], skip_special_tokens=True), end="")


if __name__ == "__main__":
    main()
