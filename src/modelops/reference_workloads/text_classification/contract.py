"""Task vocabulary constants; PAD/UNK are not credentials."""

from __future__ import annotations

from dataclasses import dataclass

TEXT_ADAPTER_NAME = "text_classification"
TEXT_MODEL_INPUT_IDS = "input_ids"
TEXT_MODEL_ATTENTION_MASK = "attention_mask"
TEXT_MODEL_OUTPUT_NAME = "logits"
TEXT_CLASS_LABELS: tuple[str, str] = ("negative", "positive")
TOKENIZER_VERSION = "whitespace-v1"
PAD_TOKEN = "padding"  # nosec B105
UNK_TOKEN = "unknown"  # nosec B105
DEFAULT_MAX_LENGTH = 32
DEFAULT_MAX_CHARACTERS = 5000
DEFAULT_MAX_BATCH_SIZE = 100
DEFAULT_VOCAB: dict[str, int] = {
    PAD_TOKEN: 0,
    UNK_TOKEN: 1,
    "i": 2,
    "love": 3,
    "great": 4,
    "good": 5,
    "excellent": 6,
    "like": 7,
    "hate": 8,
    "bad": 9,
    "terrible": 10,
    "awful": 11,
}


@dataclass(frozen=True)
class TextAdapterInput:
    text: str
    input_ids: tuple[int, ...]
    attention_mask: tuple[int, ...]
    token_count: int
    character_count: int
    truncated: bool
    unknown_token_count: int
    tokenizer_version: str
