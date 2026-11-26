from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import torch

from model import GPTLanguageModel

from .checkpoints import ROOT

COMMENTS = {
    "Python": "#",
    "JavaScript": "//",
    "PHP": "//",
    "HTML": "<!--",
    "CSS": "/*",
    "SQL": "--",
}


def format_prompt(case: dict[str, Any]) -> str:
    language = case["language"]
    request = " ".join(case["request"].split())
    if language == "HTML":
        instruction = f"<!-- Language: {language}; Request: {request} -->\n"
    elif language == "CSS":
        instruction = f"/* Language: {language}; Request: {request} */\n"
    else:
        instruction = f"{COMMENTS[language]} Language: {language}; Request: {request}\n"
    return instruction + case.get("prefix", "")


def load_model(
    checkpoint_path: Path, device: torch.device
) -> tuple[GPTLanguageModel, dict[str, Any]]:
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=True)
    required = {"model_config", "model_state_dict", "step", "val_loss"}
    if not isinstance(checkpoint, dict) or not required.issubset(checkpoint):
        raise ValueError(f"unsupported checkpoint format: {checkpoint_path}")
    config = checkpoint["model_config"]
    if not isinstance(config, dict) or "context_size" not in config:
        raise ValueError(f"invalid model config in checkpoint: {checkpoint_path}")
    model = GPTLanguageModel(**config).to(device)
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()
    return model, checkpoint


@torch.inference_mode()
def generate(
    model: GPTLanguageModel,
    case: dict[str, Any],
    *,
    device: torch.device,
    max_new_tokens: int,
    temperature: float,
    top_k: int,
    base_seed: int,
) -> tuple[str, str]:
    prompt_text = format_prompt(case)
    prompt_bytes = prompt_text.encode("utf-8")
    if len(prompt_bytes) > model.context_size:
        raise ValueError(
            f"benchmark {case['id']} prompt is {len(prompt_bytes)} bytes, "
            f"exceeding the model context size of {model.context_size}"
        )
    seed_material = (
        f"{base_seed}:{case['id']}".encode()
    )
    seed = int.from_bytes(hashlib.sha256(seed_material).digest()[:8], "big")
    generator = torch.Generator(device=device)
    generator.manual_seed(seed)
    token_ids = torch.tensor(
        [list(prompt_bytes)], dtype=torch.long, device=device
    )
    generated = model.generate(
        token_ids,
        max_new_tokens=max_new_tokens,
        temperature=temperature,
        top_k=top_k,
        generator=generator,
    )
    completion = bytes(
        generated[0, token_ids.shape[1] :].cpu().tolist()
    ).decode("utf-8", errors="replace")
    return case.get("prefix", "") + completion, prompt_text
