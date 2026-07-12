from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from typing import Any

from modelops.monitoring.contracts import MonitoringCapability, TaskMonitoringContract
from modelops.reference_workloads.text_classification.adapter import TextClassificationPrediction
from modelops.reference_workloads.text_classification.contract import (
    TEXT_ADAPTER_NAME,
    TextAdapterInput,
)


class TextClassificationMonitoringContract(
    TaskMonitoringContract[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]
):
    @property
    def monitoring_name(self) -> str:
        return TEXT_ADAPTER_NAME

    @property
    def supported_capabilities(self) -> tuple[MonitoringCapability, ...]:
        return (
            MonitoringCapability.PREDICTION_OBSERVATION,
            MonitoringCapability.PREDICTION_SUMMARY,
            MonitoringCapability.DRIFT_REPORT,
        )

    def create_observation(self, **kwargs: Any) -> dict[str, Any]:
        self.require_capability(MonitoringCapability.PREDICTION_OBSERVATION)
        text_input = kwargs["text_input"]
        result = kwargs["prediction_result"]
        if not isinstance(text_input, TextAdapterInput) or not isinstance(
            result, TextClassificationPrediction
        ):
            raise ValueError("Invalid text monitoring inputs.")
        return self.validate_observation(
            {
                "request_id": kwargs["request_id"],
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "model_name": kwargs["model_name"],
                "model_alias": kwargs["model_alias"],
                "model_uri": kwargs["model_uri"],
                "prediction": result.prediction,
                "label": result.label,
                "confidence": result.confidence,
                "character_count": text_input.character_count,
                "token_count": text_input.token_count,
                "truncated": text_input.truncated,
                "unknown_token_count": text_input.unknown_token_count,
                "latency_ms": kwargs["latency_ms"],
                "tokenizer_version": text_input.tokenizer_version,
                "model_checksum": kwargs.get("model_checksum"),
            }
        )

    def validate_observation(self, observation: Any) -> dict[str, Any]:
        if not isinstance(observation, dict):
            raise ValueError("Text monitoring observation must be a mapping.")
        if "request_id" not in observation or "label" not in observation:
            raise ValueError("Text monitoring observation is missing required fields.")
        return observation

    def summarize_predictions(self, records: list[dict[str, Any]]) -> dict[str, Any]:
        self.require_capability(MonitoringCapability.PREDICTION_SUMMARY)
        return {
            "total_predictions": len(records),
            "prediction_distribution": dict(Counter(str(r["label"]) for r in records)),
            "average_confidence": _average(records, "confidence"),
            "average_character_count": _average(records, "character_count"),
            "average_token_count": _average(records, "token_count"),
            "truncation_rate": _rate(records, "truncated"),
            "unknown_token_rate": _rate(records, "unknown_token_count", positive=True),
            "average_latency_ms": _average(records, "latency_ms"),
        }

    def build_drift_report(self, **kwargs: Any) -> dict[str, Any]:
        self.require_capability(MonitoringCapability.DRIFT_REPORT)
        records = kwargs.get("records", [])
        if not isinstance(records, list):
            raise ValueError("records must be a list of text observations.")
        return {
            "method": "text_input_statistics",
            "record_count": len(records),
            "monitored_fields": [
                "character_count",
                "token_count",
                "confidence",
                "label",
                "unknown_token_count",
            ],
            "prediction_distribution": dict(Counter(str(r["label"]) for r in records)),
            "average_character_count": _average(records, "character_count"),
            "average_token_count": _average(records, "token_count"),
            "average_confidence": _average(records, "confidence"),
            "unknown_token_rate": _rate(records, "unknown_token_count", positive=True),
            "drift_detected": False,
            "note": "Reference monitoring tracks text statistics only; it is not semantic drift.",
        }

    def monitoring_metadata(self) -> dict[str, Any]:
        return {"monitoring_name": self.monitoring_name, "drift_method": "text_input_statistics"}


def _average(records: list[dict[str, Any]], field: str) -> float | None:
    values = [float(record[field]) for record in records if record.get(field) is not None]
    return sum(values) / len(values) if values else None


def _rate(records: list[dict[str, Any]], field: str, *, positive: bool = False) -> float | None:
    if not records:
        return None
    count = (
        sum(float(record.get(field, 0)) > 0 for record in records)
        if positive
        else sum(bool(record.get(field, False)) for record in records)
    )
    return count / len(records)
