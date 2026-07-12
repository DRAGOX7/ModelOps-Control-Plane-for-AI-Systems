from __future__ import annotations

import re
from dataclasses import dataclass

from modelops.reference_workloads.text_classification.contract import (
    DEFAULT_MAX_LENGTH,
    DEFAULT_VOCAB,
    PAD_TOKEN,
    TOKENIZER_VERSION,
    UNK_TOKEN,
    TextAdapterInput,
)

_TOKEN_PATTERN = re.compile(r"[a-z0-9']+")


@dataclass(frozen=True)
class DeterministicTokenizer:
    vocab: dict[str, int]
    max_length: int = DEFAULT_MAX_LENGTH
    version: str = TOKENIZER_VERSION

    def __post_init__(self) -> None:
        if self.max_length <= 0:
            raise ValueError("max_length must be greater than zero.")
        if PAD_TOKEN not in self.vocab or UNK_TOKEN not in self.vocab:
            raise ValueError("vocab must contain PAD and UNK tokens.")

    def tokenize(self, text: str) -> TextAdapterInput:
        tokens = _TOKEN_PATTERN.findall(text.lower())
        truncated = len(tokens) > self.max_length
        selected = tokens[: self.max_length]
        unknown_count = sum(token not in self.vocab for token in selected)
        ids = [self.vocab.get(token, self.vocab[UNK_TOKEN]) for token in selected]
        attention = [1] * len(ids)
        ids.extend([self.vocab[PAD_TOKEN]] * (self.max_length - len(ids)))
        attention.extend([0] * (self.max_length - len(attention)))
        return TextAdapterInput(
            text=text,
            input_ids=tuple(ids),
            attention_mask=tuple(attention),
            token_count=len(selected),
            character_count=len(text),
            truncated=truncated,
            unknown_token_count=unknown_count,
            tokenizer_version=self.version,
        )


def build_default_tokenizer(max_length: int = DEFAULT_MAX_LENGTH) -> DeterministicTokenizer:
    return DeterministicTokenizer(vocab=dict(DEFAULT_VOCAB), max_length=max_length)
