"""Immutable domain values shared by generation and RAG contracts."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType

from modelops.core.contracts import Citation
from modelops.generation.contracts.errors import GenerationValidationError

__all__ = [
    "Citation",
    "GenerationCapabilities",
    "GenerationChunk",
    "GenerationMessage",
    "GenerationMetadata",
    "GenerationRequest",
    "GenerationResult",
    "GenerationRole",
    "GenerationStopReason",
    "GenerationUsage",
]


class GenerationRole(str, Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class GenerationStopReason(str, Enum):
    STOP = "stop"
    LENGTH = "length"
    CONTENT_FILTER = "content_filter"
    TOOL_CALL = "tool_call"
    CANCELLED = "cancelled"
    ERROR = "error"


@dataclass(frozen=True)
class GenerationMessage:
    role: GenerationRole
    content: str
    name: str | None = None

    def __post_init__(self) -> None:
        if not self.content.strip():
            raise GenerationValidationError("Generation message content must not be empty.")


@dataclass(frozen=True)
class GenerationUsage:
    input_tokens: int
    output_tokens: int
    total_tokens: int | None = None

    def __post_init__(self) -> None:
        if self.input_tokens < 0 or self.output_tokens < 0:
            raise GenerationValidationError("Token counts must be non-negative.")
        total = self.input_tokens + self.output_tokens
        if self.total_tokens is None:
            object.__setattr__(self, "total_tokens", total)
        elif self.total_tokens != total or self.total_tokens < 0:
            raise GenerationValidationError("total_tokens must equal input plus output tokens.")


@dataclass(frozen=True)
class GenerationMetadata:
    provider: str | None = None
    model_identifier: str | None = None
    prompt_version: str | None = None
    request_id: str | None = None
    attributes: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "attributes", MappingProxyType(dict(self.attributes)))


@dataclass(frozen=True)
class GenerationCapabilities:
    synchronous: bool = True
    asynchronous: bool = False
    streaming: bool = False
    cancellation: bool = False
    tool_calling: bool = False
    structured_output: bool = False
    token_usage: bool = True
    local_model: bool = False
    external_provider: bool = False


@dataclass(frozen=True)
class GenerationRequest:
    model_identifier: str
    prompt: str | None = None
    messages: tuple[GenerationMessage, ...] = ()
    max_output_tokens: int | None = None
    temperature: float = 0.0
    top_p: float = 1.0
    stop_sequences: tuple[str, ...] = ()
    stream: bool = False
    metadata: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.model_identifier.strip():
            raise GenerationValidationError("model_identifier must not be empty.")
        if self.prompt is None and not self.messages:
            raise GenerationValidationError("A prompt or at least one message is required.")
        if self.prompt is not None and not self.prompt.strip():
            raise GenerationValidationError("prompt must not be empty.")
        if self.max_output_tokens is not None and self.max_output_tokens <= 0:
            raise GenerationValidationError("max_output_tokens must be greater than zero.")
        if not 0.0 <= self.temperature <= 2.0:
            raise GenerationValidationError("temperature must be between 0 and 2.")
        if not 0.0 < self.top_p <= 1.0:
            raise GenerationValidationError("top_p must be greater than 0 and at most 1.")
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))


@dataclass(frozen=True)
class GenerationResult:
    text: str
    stop_reason: GenerationStopReason
    usage: GenerationUsage | None = None
    metadata: GenerationMetadata = field(default_factory=GenerationMetadata)
    latency_ms: float | None = None
    safety_metadata: Mapping[str, str] = field(default_factory=dict)
    citations: tuple[Citation, ...] = ()

    def __post_init__(self) -> None:
        if self.latency_ms is not None and self.latency_ms < 0:
            raise GenerationValidationError("latency_ms must be non-negative.")
        object.__setattr__(self, "safety_metadata", MappingProxyType(dict(self.safety_metadata)))


@dataclass(frozen=True)
class GenerationChunk:
    sequence_number: int
    text_delta: str
    terminal: bool = False
    usage: GenerationUsage | None = None
    stop_reason: GenerationStopReason | None = None

    def __post_init__(self) -> None:
        if self.sequence_number < 0:
            raise GenerationValidationError("Chunk sequence_number must be non-negative.")
        if self.terminal and self.stop_reason is None:
            raise GenerationValidationError("Terminal chunks require a stop_reason.")
