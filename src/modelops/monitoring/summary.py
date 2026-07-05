from __future__ import annotations

from collections import Counter
from typing import TypedDict

from modelops.monitoring.prediction_logger import read_prediction_logs


class PredictionSummary(TypedDict):
    total_predictions: int
    average_latency_ms: float | None
    prediction_distribution: dict[str, int]
    latest_timestamp_utc: str | None
    model_uri: str | None


def _extract_latency_ms(record: dict[str, object]) -> float | None:
    latency = record.get("latency_ms")

    if isinstance(latency, int | float):
        return float(latency)

    return None


def build_prediction_summary(
    records: list[dict[str, object]],
) -> PredictionSummary:
    if not records:
        return {
            "total_predictions": 0,
            "average_latency_ms": None,
            "prediction_distribution": {},
            "latest_timestamp_utc": None,
            "model_uri": None,
        }

    latencies = [
        latency for record in records if (latency := _extract_latency_ms(record)) is not None
    ]

    predictions = [
        str(record["prediction"]) for record in records if record.get("prediction") is not None
    ]

    latest_record = records[-1]

    return {
        "total_predictions": len(records),
        "average_latency_ms": sum(latencies) / len(latencies) if latencies else None,
        "prediction_distribution": dict(Counter(predictions)),
        "latest_timestamp_utc": (
            str(latest_record["timestamp_utc"])
            if latest_record.get("timestamp_utc") is not None
            else None
        ),
        "model_uri": (
            str(latest_record["model_uri"]) if latest_record.get("model_uri") is not None else None
        ),
    }


def get_prediction_summary() -> PredictionSummary:
    from modelops.serving.adapters import get_monitoring_contract

    return get_monitoring_contract().summarize_predictions(read_prediction_logs())
