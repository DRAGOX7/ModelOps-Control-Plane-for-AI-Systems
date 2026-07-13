"""Transport-neutral generation response and streaming event values."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from modelops.generation.contracts.types import GenerationChunk, GenerationResult, GenerationUsage


@dataclass(frozen=True)
class GenerationResponse:
    """Non-streaming response ready for an application transport adapter."""

    result: GenerationResult

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.result.text,
            "stop_reason": self.result.stop_reason.value,
            "usage": _usage_dict(self.result.usage),
            "metadata": self.result.metadata,
            "latency_ms": self.result.latency_ms,
            "safety_metadata": dict(self.result.safety_metadata),
            "citations": [citation.__dict__ for citation in self.result.citations],
        }


@dataclass(frozen=True)
class GenerationSSEEvent:
    """SSE-compatible event shape without coupling the core to an HTTP framework."""

    event: str
    data: dict[str, Any]

    @classmethod
    def from_chunk(cls, chunk: GenerationChunk) -> GenerationSSEEvent:
        return cls(
            event="done" if chunk.terminal else "delta",
            data={
                "sequence_number": chunk.sequence_number,
                "text_delta": chunk.text_delta,
                "terminal": chunk.terminal,
                "stop_reason": chunk.stop_reason.value if chunk.stop_reason else None,
                "usage": _usage_dict(chunk.usage),
            },
        )


@dataclass(frozen=True)
class CancellationRequest:
    request_id: str


@dataclass(frozen=True)
class StructuredErrorEvent:
    code: str
    message: str


@dataclass(frozen=True)
class FinalUsageEvent:
    usage: GenerationUsage


def _usage_dict(usage: GenerationUsage | None) -> dict[str, int] | None:
    if usage is None:
        return None
    return {
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "total_tokens": usage.total_tokens or 0,
    }
