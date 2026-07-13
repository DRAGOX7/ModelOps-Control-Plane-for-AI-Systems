"""Privacy-safe monitoring for the deterministic RAG reference workload."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from typing import Any

from modelops.generation.contracts import GenerationResult


class DeterministicRAGMonitoringContract:
    monitoring_name = "deterministic_rag"

    def create_observation(self, **kwargs: Any) -> dict[str, Any]:
        result: GenerationResult = kwargs["result"]
        usage = result.usage
        return {
            "request_id": str(kwargs["request_id"]),
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "prompt_id": result.metadata.attributes.get("prompt_id"),
            "prompt_version": result.metadata.prompt_version,
            "model_identifier": result.metadata.model_identifier,
            "provider": result.metadata.provider,
            "question_character_count": int(kwargs["question_character_count"]),
            "input_tokens": usage.input_tokens if usage else None,
            "output_tokens": usage.output_tokens if usage else None,
            "total_tokens": usage.total_tokens if usage else None,
            "retrieval_latency_ms": kwargs.get("retrieval_latency_ms"),
            "generation_latency_ms": result.latency_ms,
            "total_latency_ms": kwargs.get("total_latency_ms"),
            "retrieved_document_count": kwargs.get("retrieved_document_count", 0),
            "citation_count": len(result.citations),
            "stop_reason": result.stop_reason.value,
            "insufficient_context": bool(kwargs.get("insufficient_context", False)),
            "top_k": int(kwargs.get("top_k", 0)),
            "source_ids": [citation.document_id for citation in result.citations],
        }

    def summarize_predictions(self, records: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "total_requests": len(records),
            "average_latency_ms": _average(records, "total_latency_ms"),
            "average_retrieval_latency_ms": _average(records, "retrieval_latency_ms"),
            "average_generation_latency_ms": _average(records, "generation_latency_ms"),
            "average_input_tokens": _average(records, "input_tokens"),
            "average_output_tokens": _average(records, "output_tokens"),
            "average_total_tokens": _average(records, "total_tokens"),
            "citation_rate": _rate(records, "citation_count"),
            "insufficient_context_rate": _rate(records, "insufficient_context", boolean=True),
            "average_retrieved_document_count": _average(records, "retrieved_document_count"),
            "stop_reason_distribution": dict(Counter(str(r.get("stop_reason")) for r in records)),
        }

    def build_drift_report(self, records: list[dict[str, Any]]) -> dict[str, Any]:
        fields = (
            "question_character_count",
            "input_tokens",
            "output_tokens",
            "retrieved_document_count",
            "citation_count",
            "total_latency_ms",
        )
        return {
            "method": "rag_operational_statistics",
            "record_count": len(records),
            "monitored_fields": list(fields),
            "averages": {field: _average(records, field) for field in fields},
            "drift_detected": False,
            "note": (
                "Reference monitoring tracks operational statistics only; it is not semantic drift."
            ),
        }


def _average(records: list[dict[str, Any]], field: str) -> float | None:
    values = [float(record[field]) for record in records if record.get(field) is not None]
    return sum(values) / len(values) if values else None


def _rate(records: list[dict[str, Any]], field: str, *, boolean: bool = False) -> float | None:
    if not records:
        return None
    if boolean:
        return sum(bool(record.get(field)) for record in records) / len(records)
    return sum(int(record.get(field, 0)) > 0 for record in records) / len(records)
