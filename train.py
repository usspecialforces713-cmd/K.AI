"""Train a small GPT model from random initialization using local text files."""

from __future__ import annotations

import argparse
import math
import random
from pathlib import Path

import torch
from torch.nn import functional as F

from model import GPTLanguageModel


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-file", type=Path, required=True)
    parser.add_argument("--val-file", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("checkpoints"))
    parser.add_argument("--steps", type=int, default=2000)
    parser.add_argument("--eval-interval", type=int, default=100)
    parser.add_argument("--eval-batches", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--context-size", type=int, default=128)
    parser.add_argument("--embedding-size", type=int, default=128)
    parser.add_argument("--num-heads", type=int, default=4)
    parser.add_argument("--num-layers", type=int, default=4)
    parser.add_argument("--dropout", type=float, default=0.1)
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--seed", type=int, default=1337)
    parser.add_argument(
        "--resume-from",
        type=Path,
        help="continue training from an existing best.pt checkpoint",
    )
    return parser.parse_args()


def load_bytes(path: Path, split_name: str, context_size: int) -> torch.Tensor:
    if not path.is_file():
        raise FileNotFoundError(f"{split_name} file not found: {path}")
    data = torch.frombuffer(bytearray(path.read_bytes()), dtype=torch.uint8)
    if data.numel() <= context_size:
        raise ValueError(
            f"{split_name} file must contain more than {context_size} bytes"
        )
    return data


def get_batch(
    data: torch.Tensor, batch_size: int, context_size: int, device: torch.device
) -> tuple[torch.Tensor, torch.Tensor]:
    starts = torch.randint(data.numel() - context_size, (batch_size,))
    offsets = torch.arange(context_size)
    x = data[starts[:, None] + offsets]
    y = data[starts[:, None] + offsets + 1]
    return x.to(device=device, dtype=torch.long), y.to(device=device, dtype=torch.long)


@torch.no_grad()
def estimate_loss(
    model: GPTLanguageModel,
    train_data: torch.Tensor,
    val_data: torch.Tensor,
    *,
    batch_size: int,
    context_size: int,
    eval_batches: int,
    device: torch.device,
) -> dict[str, float]:
    model.eval()
    results: dict[str, float] = {}
    for name, data in (("train", train_data), ("val", val_data)):
        losses = []
        for _ in range(eval_batches):
            x, y = get_batch(data, batch_size, context_size, device)
            logits = model(x)
            losses.append(
                F.cross_entropy(logits.reshape(-1, logits.size(-1)), y.reshape(-1))
            )
        results[name] = torch.stack(losses).mean().item()
    model.train()
    return results


def main() -> None:
    args = parse_args()
    if args.steps < 1 or args.eval_interval < 1 or args.eval_batches < 1:
        raise ValueError("steps, eval-interval, and eval-batches must be positive")
    if args.batch_size < 1:
        raise ValueError("batch-size must be positive")

    random.seed(args.seed)
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Training from random initialization on {device}")
    train_data = load_bytes(args.train_file, "training", args.context_size)
    val_data = load_bytes(args.val_file, "validation", args.context_size)
    print(
        f"Loaded {train_data.numel():,} training bytes and "
        f"{val_data.numel():,} validation bytes"
    )

    model_config = {
        "vocab_size": 256,
        "context_size": args.context_size,
        "embedding_size": args.embedding_size,
        "num_heads": args.num_heads,
        "num_layers": args.num_layers,
        "dropout": args.dropout,
    }
    if args.resume_from is not None:
        if not args.resume_from.is_file():
            raise FileNotFoundError(f"checkpoint not found: {args.resume_from}")
        checkpoint = torch.load(
            args.resume_from, map_location=device, weights_only=True
        )
        saved_config = checkpoint.get("model_config")
        if not isinstance(saved_config, dict):
            raise ValueError(f"invalid checkpoint config: {args.resume_from}")
        mismatched = [
            key
            for key, value in model_config.items()
            if saved_config.get(key) != value
        ]
        if mismatched:
            raise ValueError(
                "checkpoint architecture does not match the requested "
                "arguments: " + ", ".join(mismatched)
            )
        model_config = saved_config
        model = GPTLanguageModel(**model_config).to(device)
        model.load_state_dict(checkpoint["model_state_dict"])
        print(
            f"Resumed from {args.resume_from} "
            f"(step {checkpoint.get('step')}, "
            f"val loss {checkpoint.get('val_loss', float('nan')):.4f})"
        )
    else:
        model = GPTLanguageModel(**model_config).to(device)
    parameter_count = sum(parameter.numel() for parameter in model.parameters())
    print(f"Model parameters: {parameter_count:,}")

    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate)
    args.output.mkdir(parents=True, exist_ok=True)
    best_val_loss = math.inf

    for step in range(1, args.steps + 1):
        x, y = get_batch(train_data, args.batch_size, args.context_size, device)
        logits = model(x)
        loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)), y.reshape(-1))
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
        optimizer.step()

        if step == 1 or step % args.eval_interval == 0 or step == args.steps:
            losses = estimate_loss(
                model,
                train_data,
                val_data,
                batch_size=args.batch_size,
                context_size=args.context_size,
                eval_batches=args.eval_batches,
                device=device,
            )
            print(
                f"step {step:>6} | train loss {losses['train']:.4f} "
                f"| val loss {losses['val']:.4f}"
            )
            if losses["val"] < best_val_loss:
                best_val_loss = losses["val"]
                checkpoint = {
                    "model_config": model_config,
                    "model_state_dict": model.state_dict(),
                    "step": step,
                    "val_loss": best_val_loss,
                }
                torch.save(checkpoint, args.output / "best.pt")

    print(f"Best validation loss: {best_val_loss:.4f}")
    print(f"Saved best checkpoint to {args.output / 'best.pt'}")


if __name__ == "__main__":
    main()
