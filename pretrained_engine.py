"""Run a pretrained coding model, optionally with a LoRA adapter.

This is the answer engine for the project. The from-scratch byte-level model in
``model.py`` is an educational baseline; it cannot answer free-form requests.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_MODEL_ID = "Qwen/Qwen2.5-Coder-0.5B-Instruct"
DEFAULT_SYSTEM_PROMPT = (
    "You are a precise coding assistant. Return only the requested code. "
    "Do not add comments or explanations and do not wrap the answer in "
    "Markdown fences. Use the requested programming language and the exact "
    "identifiers given."
)

_FENCE_OPEN_RE = re.compile(r"```[A-Za-z0-9_+.-]*[ \t]*\r?\n")
_SPECIAL_TOKEN_RE = re.compile(r"<\|[^|>]+\|>")

LANGUAGE_PREAMBLE = {
    "PHP": "Start the code with `<?php` on its own line and end it with `?>`.",
    "HTML": "Return a complete HTML fragment.",
    "CSS": "Return only CSS rules.",
    "SQL": "Return only SQL statements.",
}


def clean_completion(text: str) -> str:
    """Remove chat tokens and extract the first fenced code block.

    Models sometimes wrap code in a fence and append an explanation. Keeping
    only the block avoids syntax errors and false language detection.
    """
    text = _SPECIAL_TOKEN_RE.sub("", text).strip()
    opener = _FENCE_OPEN_RE.search(text)
    if opener:
        body = text[opener.end() :]
        close = body.rfind("```")
        if close != -1:
            body = body[:close]
        text = body.strip()
    return text


def build_messages(
    language: str,
    task: str,
    *,
    code_prefix: str = "",
    required_names: list[str] | None = None,
) -> list[dict[str, str]]:
    lines = [f"Language: {language}", f"Task: {task.strip()}"]
    preamble = LANGUAGE_PREAMBLE.get(language)
    if preamble:
        lines.append(preamble)
    if required_names:
        names = ", ".join(f"`{name}`" for name in required_names)
        lines.append(f"Use exactly this identifier: {names}.")
    if code_prefix.strip():
        lines.append("Continue from this code:")
        lines.append(code_prefix.rstrip())
    lines.append("Return only the code.")
    return [
        {"role": "system", "content": DEFAULT_SYSTEM_PROMPT},
        {"role": "user", "content": "\n".join(lines)},
    ]


def render_prompt(
    language: str,
    task: str,
    *,
    code_prefix: str = "",
    required_names: list[str] | None = None,
) -> str:
    """Return the user-facing prompt text, for result records and debugging."""
    return build_messages(
        language,
        task,
        code_prefix=code_prefix,
        required_names=required_names,
    )[1]["content"]


@dataclass
class GenerationSettings:
    max_new_tokens: int = 256
    temperature: float = 0.2
    top_p: float = 0.9
    seed: int = 20261006


class PretrainedEngine:
    """Lazily loaded causal LM with an optional PEFT adapter."""

    def __init__(
        self,
        model_id: str = DEFAULT_MODEL_ID,
        *,
        adapter: Path | None = None,
        device: str | None = None,
    ) -> None:
        self.model_id = model_id
        self.adapter = adapter
        self._device = device
        self._model: Any = None
        self._tokenizer: Any = None

    def _load(self) -> None:
        if self._model is not None:
            return
        try:
            import torch
            import transformers
            from transformers import AutoModelForCausalLM, AutoTokenizer
        except ImportError as error:  # pragma: no cover - dependency guard
            raise RuntimeError(
                "The pretrained engine needs transformers and torch. "
                "Install them with: python -m pip install -r requirements-finetune.txt"
            ) from error

        self._torch = torch
        if self._device is None:
            self._device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = (
            torch.bfloat16
            if self._device == "cuda" and torch.cuda.is_bf16_supported()
            else torch.float16
            if self._device == "cuda"
            else torch.float32
        )
        self._tokenizer = AutoTokenizer.from_pretrained(self.model_id)
        major_version = int(transformers.__version__.split(".", 1)[0])
        dtype_keyword = "dtype" if major_version >= 5 else "torch_dtype"
        self._model = AutoModelForCausalLM.from_pretrained(
            self.model_id,
            low_cpu_mem_usage=True,
            **{dtype_keyword: dtype},
        )
        if self.adapter is not None:
            if not self.adapter.is_dir():
                raise FileNotFoundError(f"adapter directory not found: {self.adapter}")
            from peft import PeftModel

            self._model = PeftModel.from_pretrained(self._model, self.adapter)
        self._model = self._model.to(self._device)
        self._model.eval()

    def generate(
        self,
        language: str,
        task: str,
        *,
        code_prefix: str = "",
        required_names: list[str] | None = None,
        settings: GenerationSettings | None = None,
    ) -> str:
        self._load()
        settings = settings or GenerationSettings()
        torch = self._torch
        messages = build_messages(
            language,
            task,
            code_prefix=code_prefix,
            required_names=required_names,
        )
        prompt = self._tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
        )
        inputs = self._tokenizer(prompt, return_tensors="pt").to(self._device)
        torch.manual_seed(settings.seed)
        with torch.inference_mode():
            output = self._model.generate(
                **inputs,
                max_new_tokens=settings.max_new_tokens,
                do_sample=settings.temperature > 0,
                temperature=max(settings.temperature, 1e-5),
                top_p=settings.top_p,
                pad_token_id=self._tokenizer.pad_token_id
                or self._tokenizer.eos_token_id,
            )
        new_tokens = output[0, inputs["input_ids"].shape[1] :]
        text = self._tokenizer.decode(new_tokens, skip_special_tokens=True)
        return clean_completion(text)
