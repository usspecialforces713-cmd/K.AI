"""Fine-tune a pretrained causal language model on local code with LoRA."""

from __future__ import annotations

import argparse
import math
import random
from contextlib import nullcontext
from pathlib import Path
from typing import Any

import torch
from torch.nn import functional as F

DEFAULT_MODEL = "Qwen/Qwen2.5-Coder-0.5B"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-file", type=Path, required=True)
    parser.add_argument("--val-file", type=Path, required=True)
    parser.add_argument("--test-file", type=Path)
    parser.add_argument("--output", type=Path, default=Path("checkpoints/qwen-python"))
    parser.add_argument("--model-id", default=DEFAULT_MODEL)
    parser.add_argument("--steps", type=int, default=1000)
    parser.add_argument("--eval-interval", type=int, default=100)
    parser.add_argument("--eval-batches", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--gradient-accumulation-steps", type=int, default=8)
    parser.add_argument("--max-seq-length", type=int, default=512)
    parser.add_argument("--learning-rate", type=float, default=2e-4)
    parser.add_argument("--warmup-ratio", type=float, default=0.05)
    parser.add_argument("--lora-rank", type=int, default=8)
    parser.add_argument("--lora-alpha", type=int, default=16)
    parser.add_argument("--lora-dropout", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=1337)
    parser.add_argument(
        "--resume-from",
        type=Path,
        help="latest checkpoint directory created under the output folder",
    )
    return parser.parse_args()


def load_tokens(path: Path, split_name: str, tokenizer: Any, sequence_length: int) -> torch.Tensor:
    if not path.is_file():
        raise FileNotFoundError(f"{split_name} file not found: {path}")
    text = path.read_text(encoding="utf-8")
    if not text:
        raise ValueError(f"{split_name} file is empty: {path}")
    token_ids = tokenizer(text, add_special_tokens=False)["input_ids"]
    tokens = torch.tensor(token_ids, dtype=torch.long)
    if tokens.numel() <= sequence_length:
        raise ValueError(
            f"{split_name} file must contain more than {sequence_length} tokens"
        )
    return tokens


def get_batch(
    data: torch.Tensor,
    *,
    batch_size: int,
    sequence_length: int,
    device: torch.device,
) -> tuple[torch.Tensor, torch.Tensor]:
    if data.numel() <= sequence_length:
        raise ValueError("token data must be longer than the requested sequence")
    starts = torch.randint(data.numel() - sequence_length, (batch_size,))
    offsets = torch.arange(sequence_length)
    x = data[starts[:, None] + offsets]
    y = data[starts[:, None] + offsets + 1]
    return x.to(device), y.to(device)


def autocast_context(device: torch.device, dtype: torch.dtype):
    if device.type == "cuda":
        return torch.autocast(device_type="cuda", dtype=dtype)
    return nullcontext()


@torch.no_grad()
def estimate_loss(
    model: torch.nn.Module,
    data: torch.Tensor,
    *,
    batch_size: int,
    sequence_length: int,
    eval_batches: int,
    device: torch.device,
    dtype: torch.dtype,
) -> float:
    model.eval()
    losses = []
    for _ in range(eval_batches):
        x, y = get_batch(
            data,
            batch_size=batch_size,
            sequence_length=sequence_length,
            device=device,
        )
        with autocast_context(device, dtype):
            logits = model(input_ids=x).logits
            loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)), y.reshape(-1))
        losses.append(loss.float())
    model.train()
    return torch.stack(losses).mean().item()


def learning_rate_scale(step: int, total_steps: int, warmup_steps: int) -> float:
    if warmup_steps and step <= warmup_steps:
        return step / warmup_steps
    decay_steps = max(1, total_steps - warmup_steps)
    progress = min(1.0, max(0.0, (step - warmup_steps) / decay_steps))
    return 0.5 * (1.0 + math.cos(math.pi * progress))


def save_latest(
    model: Any,
    optimizer: torch.optim.Optimizer,
    scheduler: torch.optim.lr_scheduler.LambdaLR,
    scaler: torch.cuda.amp.GradScaler,
    latest_dir: Path,
    *,
    step: int,
    best_step: int,
    best_val_loss: float,
    model_id: str,
) -> None:
    adapter_dir = latest_dir / "adapter"
    adapter_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(adapter_dir, safe_serialization=True)
    state_path = latest_dir / "training_state.pt"
    temporary_path = latest_dir / "training_state.pt.tmp"
    torch.save(
        {
            "step": step,
            "best_step": best_step,
            "best_val_loss": best_val_loss,
            "model_id": model_id,
            "optimizer_state_dict": optimizer.state_dict(),
            "scheduler_state_dict": scheduler.state_dict(),
            "scaler_state_dict": scaler.state_dict(),
        },
        temporary_path,
    )
    temporary_path.replace(state_path)


def main() -> None:
    args = parse_args()
    if min(args.steps, args.eval_interval, args.eval_batches, args.batch_size) < 1:
        raise ValueError("steps, eval-interval, eval-batches, and batch-size must be positive")
    if args.gradient_accumulation_steps < 1 or args.max_seq_length < 2:
        raise ValueError("gradient accumulation must be positive and sequence length at least 2")
    if args.learning_rate <= 0 or not 0 <= args.warmup_ratio < 1:
        raise ValueError("learning rate must be positive and warmup ratio in [0, 1)")
    if args.lora_rank < 1 or args.lora_alpha < 1 or not 0 <= args.lora_dropout < 1:
        raise ValueError("LoRA rank/alpha must be positive and dropout in [0, 1)")

    try:
        from peft import LoraConfig, PeftModel, get_peft_model
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as error:
        raise RuntimeError(
            "Fine-tuning dependencies are missing. Install requirements-finetune.txt."
        ) from error

    random.seed(args.seed)
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    else:
        dtype = torch.float32
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Fine-tuning {args.model_id} on {device} with LoRA")
    if device.type == "cpu":
        print("No GPU detected; fine-tuning may be very slow.")

    tokenizer = AutoTokenizer.from_pretrained(args.model_id)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    train_data = load_tokens(
        args.train_file, "training", tokenizer, args.max_seq_length
    )
    val_data = load_tokens(args.val_file, "validation", tokenizer, args.max_seq_length)
    test_data = (
        load_tokens(args.test_file, "held-out test", tokenizer, args.max_seq_length)
        if args.test_file is not None
        else None
    )
    print(
        f"Loaded {train_data.numel():,} train tokens and "
        f"{val_data.numel():,} validation tokens"
    )

    base_model = AutoModelForCausalLM.from_pretrained(
        args.model_id,
        dtype=dtype,
        low_cpu_mem_usage=True,
    )
    if args.resume_from is not None:
        if args.resume_from.resolve() != (args.output / "latest").resolve():
            raise ValueError(
                "--resume-from must be the latest folder inside the same --output directory"
            )
        adapter_path = args.resume_from / "adapter"
        state_path = args.resume_from / "training_state.pt"
        if (
            not adapter_path.is_dir()
            or not state_path.is_file()
            or not (args.output / "best_adapter").is_dir()
        ):
            raise FileNotFoundError(
                "resume output must contain latest/adapter, latest/training_state.pt, "
                f"and best_adapter: "
                f"{args.resume_from}"
            )
        model = PeftModel.from_pretrained(
            base_model, adapter_path, is_trainable=True
        )
    else:
        lora_config = LoraConfig(
            r=args.lora_rank,
            lora_alpha=args.lora_alpha,
            lora_dropout=args.lora_dropout,
            bias="none",
            task_type="CAUSAL_LM",
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
        )
        model = get_peft_model(base_model, lora_config)
    model.to(device)
    model.config.use_cache = False
    model.print_trainable_parameters()

    optimizer = torch.optim.AdamW(
        (parameter for parameter in model.parameters() if parameter.requires_grad),
        lr=args.learning_rate,
    )
    warmup_steps = int(args.steps * args.warmup_ratio)
    scheduler = torch.optim.lr_scheduler.LambdaLR(
        optimizer,
        lambda step: learning_rate_scale(step, args.steps, warmup_steps),
    )
    scaler = torch.amp.GradScaler(
        "cuda", enabled=device.type == "cuda" and dtype == torch.float16
    )
    start_step = 0
    best_step = 0
    best_val_loss = math.inf
    if args.resume_from is not None:
        state = torch.load(
            args.resume_from / "training_state.pt",
            map_location="cpu",
            weights_only=True,
        )
        if state["model_id"] != args.model_id:
            raise ValueError("resume checkpoint was created from a different base model")
        start_step = int(state["step"])
        best_step = int(state["best_step"])
        best_val_loss = float(state["best_val_loss"])
        if start_step >= args.steps:
            raise ValueError(
                f"checkpoint is already at step {start_step}; increase --steps above it"
            )
        optimizer.load_state_dict(state["optimizer_state_dict"])
        scheduler.load_state_dict(state["scheduler_state_dict"])
        scaler.load_state_dict(state["scaler_state_dict"])
        print(f"Resuming at step {start_step}")

    args.output.mkdir(parents=True, exist_ok=True)
    latest_dir = args.output / "latest"
    for step in range(start_step + 1, args.steps + 1):
        model.train()
        optimizer.zero_grad(set_to_none=True)
        for _ in range(args.gradient_accumulation_steps):
            x, y = get_batch(
                train_data,
                batch_size=args.batch_size,
                sequence_length=args.max_seq_length,
                device=device,
            )
            with autocast_context(device, dtype):
                logits = model(input_ids=x).logits
                loss = F.cross_entropy(
                    logits.reshape(-1, logits.size(-1)), y.reshape(-1)
                )
                loss = loss / args.gradient_accumulation_steps
            scaler.scale(loss).backward()
        scaler.unscale_(optimizer)
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
        scaler.step(optimizer)
        scaler.update()
        scheduler.step()

        if step == 1 or step % args.eval_interval == 0 or step == args.steps:
            train_loss = estimate_loss(
                model,
                train_data,
                batch_size=args.batch_size,
                sequence_length=args.max_seq_length,
                eval_batches=args.eval_batches,
                device=device,
                dtype=dtype,
            )
            val_loss = estimate_loss(
                model,
                val_data,
                batch_size=args.batch_size,
                sequence_length=args.max_seq_length,
                eval_batches=args.eval_batches,
                device=device,
                dtype=dtype,
            )
            print(
                f"step {step:>6} | train loss {train_loss:.4f} "
                f"| val loss {val_loss:.4f} "
                f"| lr {scheduler.get_last_lr()[0]:.2e}"
            )
            if val_loss < best_val_loss:
                best_val_loss = val_loss
                best_step = step
                model.save_pretrained(
                    args.output / "best_adapter", safe_serialization=True
                )
                tokenizer.save_pretrained(args.output / "best_adapter")
                print(f"Saved best adapter to {args.output / 'best_adapter'}")
            save_latest(
                model,
                optimizer,
                scheduler,
                scaler,
                latest_dir,
                step=step,
                best_step=best_step,
                best_val_loss=best_val_loss,
                model_id=args.model_id,
            )

    if test_data is not None:
        del model, base_model, optimizer, scheduler, scaler
        if device.type == "cuda":
            torch.cuda.empty_cache()
        test_model = AutoModelForCausalLM.from_pretrained(
            args.model_id,
            dtype=dtype,
            low_cpu_mem_usage=True,
        )
        test_model = PeftModel.from_pretrained(
            test_model, args.output / "best_adapter"
        ).to(device)
        test_model.config.use_cache = False
        test_loss = estimate_loss(
            test_model,
            test_data,
            batch_size=args.batch_size,
            sequence_length=args.max_seq_length,
            eval_batches=args.eval_batches,
            device=device,
            dtype=dtype,
        )
        print(
            f"Project-held-out test loss (best adapter, step {best_step}): "
            f"{test_loss:.4f}"
        )
    print(f"Best validation loss: {best_val_loss:.4f}")
    print(f"Best step: {best_step}")
    print(f"Best adapter: {args.output / 'best_adapter'}")


if __name__ == "__main__":
    main()
