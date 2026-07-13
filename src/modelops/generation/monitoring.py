"""Privacy-safe monitoring values for future generation and RAG workloads."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from modelops.generation.contracts.types import GenerationResult, GenerationUsage


@dataclass(frozen=True)
class GenerationMonitoringRecord:
    """Operational metadata; raw prompts and generated text are excluded."""

    prompt_id: str | None
    prompt_version: str | None
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    time_to_first_token_ms: float | None
    total_latency_ms: float | None
    stop_reason: str
    streaming_used: bool
    retrieval_latency_ms: float | None
    documents_retrieved: int | None
    citation_count: int
    safety_outcome: str | None
    provider: str | None
    model_identifier: str | None
    input_cost: float | None = None
    output_cost: float | None = None

    @classmethod
    def from_result(
        cls,
        result: GenerationResult,
        *,
        streaming_used: bool = False,
        retrieval_latency_ms: float | None = None,
        documents_retrieved: int | None = None,
    ) -> GenerationMonitoringRecord:
        usage: GenerationUsage | None = result.usage
        return cls(
            prompt_id=result.metadata.attributes.get("prompt_id"),
            prompt_version=result.metadata.prompt_version,
            input_tokens=usage.input_tokens if usage else None,
            output_tokens=usage.output_tokens if usage else None,
            total_tokens=usage.total_tokens if usage else None,
            time_to_first_token_ms=None,
            total_latency_ms=result.latency_ms,
            stop_reason=result.stop_reason.value,
            streaming_used=streaming_used,
            retrieval_latency_ms=retrieval_latency_ms,
            documents_retrieved=documents_retrieved,
            citation_count=len(result.citations),
            safety_outcome=result.safety_metadata.get("outcome"),
            provider=result.metadata.provider,
            model_identifier=result.metadata.model_identifier,
        )

    def as_dict(self) -> dict[str, Any]:
        return {key: value for key, value in asdict(self).items() if value is not None}
