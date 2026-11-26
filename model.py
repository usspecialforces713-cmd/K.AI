"""A small byte-level GPT model for local coding-model experiments."""

from __future__ import annotations

import torch
from torch import nn


class GPTLanguageModel(nn.Module):
    """Decoder-only Transformer over UTF-8 byte tokens."""

    def __init__(
        self,
        *,
        vocab_size: int = 256,
        context_size: int = 128,
        embedding_size: int = 128,
        num_heads: int = 4,
        num_layers: int = 4,
        dropout: float = 0.1,
    ) -> None:
        super().__init__()
        if embedding_size % num_heads:
            raise ValueError("embedding_size must be divisible by num_heads")

        self.context_size = context_size
        self.token_embedding = nn.Embedding(vocab_size, embedding_size)
        self.position_embedding = nn.Embedding(context_size, embedding_size)
        layer = nn.TransformerEncoderLayer(
            d_model=embedding_size,
            nhead=num_heads,
            dim_feedforward=4 * embedding_size,
            dropout=dropout,
            batch_first=True,
            norm_first=True,
            activation="gelu",
        )
        self.transformer = nn.TransformerEncoder(layer, num_layers=num_layers)
        self.final_norm = nn.LayerNorm(embedding_size)
        self.output = nn.Linear(embedding_size, vocab_size, bias=False)
        nn.init.normal_(self.token_embedding.weight, mean=0.0, std=0.02)
        nn.init.normal_(self.position_embedding.weight, mean=0.0, std=0.02)
        self.output.weight = self.token_embedding.weight

    def forward(self, token_ids: torch.Tensor) -> torch.Tensor:
        if token_ids.ndim != 2:
            raise ValueError("token_ids must have shape (batch, sequence)")
        _, sequence_length = token_ids.shape
        if sequence_length > self.context_size:
            raise ValueError(
                f"sequence length {sequence_length} exceeds context size "
                f"{self.context_size}"
            )

        positions = torch.arange(sequence_length, device=token_ids.device)
        hidden = self.token_embedding(token_ids) + self.position_embedding(positions)
        causal_mask = torch.triu(
            torch.ones(
                sequence_length,
                sequence_length,
                dtype=torch.bool,
                device=token_ids.device,
            ),
            diagonal=1,
        )
        hidden = self.transformer(hidden, mask=causal_mask)
        return self.output(self.final_norm(hidden))

    @torch.no_grad()
    def generate(
        self,
        token_ids: torch.Tensor,
        *,
        max_new_tokens: int,
        temperature: float = 0.8,
        top_k: int = 40,
        generator: torch.Generator | None = None,
    ) -> torch.Tensor:
        if temperature <= 0:
            raise ValueError("temperature must be greater than zero")
        if top_k < 1:
            raise ValueError("top_k must be at least 1")

        for _ in range(max_new_tokens):
            context = token_ids[:, -self.context_size :]
            logits = self(context)[:, -1, :] / temperature
            k = min(top_k, logits.size(-1))
            values, _ = torch.topk(logits, k)
            logits[logits < values[:, [-1]]] = float("-inf")
            probabilities = torch.softmax(logits, dim=-1)
            next_token = torch.multinomial(
                probabilities, num_samples=1, generator=generator
            )
            token_ids = torch.cat((token_ids, next_token), dim=1)
        return token_ids
