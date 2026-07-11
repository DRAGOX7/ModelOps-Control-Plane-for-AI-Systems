from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from typing import Any

import numpy as np

from modelops.monitoring.contracts import MonitoringCapability, TaskMonitoringContract
from modelops.reference_workloads.image_classification.adapter import (
    ImageClassificationPrediction,
)
from modelops.reference_workloads.image_classification.contract import (
    IMAGE_ADAPTER_NAME,
    ImageAdapterInput,
)


class ImageClassificationMonitoringContract(
    TaskMonitoringContract[
        dict[str, Any],
        dict[str, Any],
        dict[str, Any],
        dict[str, Any],
    ]
):
    @property
    def monitoring_name(self) -> str:
        return IMAGE_ADAPTER_NAME

    @property
    def supported_capabilities(self) -> tuple[MonitoringCapability, ...]:
        return (
            MonitoringCapability.PREDICTION_OBSERVATION,
            MonitoringCapability.PREDICTION_SUMMARY,
            MonitoringCapability.DRIFT_REPORT,
        )

    def create_observation(self, **kwargs: Any) -> dict[str, Any]:
        self.require_capability(MonitoringCapability.PREDICTION_OBSERVATION)
        image_input = kwargs["image_input"]
        prediction_result = kwargs["prediction_result"]
        if not isinstance(image_input, ImageAdapterInput):
            raise ValueError("image_input must be an ImageAdapterInput.")
        if not isinstance(prediction_result, ImageClassificationPrediction):
            raise ValueError("prediction_result must be an ImageClassificationPrediction.")

        array = np.asarray(image_input.image, dtype=np.float32) / 255.0
        channel_means = array.mean(axis=(0, 1))
        confidence = max(prediction_result.probabilities.values())
        model_metadata = kwargs.get("model_metadata", {})
        if not isinstance(model_metadata, dict):
            model_metadata = {}
        all_probabilities = prediction_result.all_probabilities
        entropy = (
            float(
                -np.sum(
                    np.asarray(all_probabilities) * np.log(np.asarray(all_probabilities) + 1e-12)
                )
            )
            if all_probabilities
            else None
        )

        return self.validate_observation(
            {
                "request_id": kwargs["request_id"],
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "model_name": kwargs["model_name"],
                "model_alias": kwargs["model_alias"],
                "model_uri": kwargs["model_uri"],
                "prediction": prediction_result.prediction,
                "prediction_label": prediction_result.prediction_label,
                "probabilities": prediction_result.probabilities,
                "confidence": float(confidence),
                "image_width": image_input.image_width,
                "image_height": image_input.image_height,
                "image_mode": image_input.image_mode,
                "encoded_byte_size": image_input.encoded_byte_size,
                "mean_brightness": float(array.mean()),
                "mean_red": float(channel_means[0]),
                "mean_green": float(channel_means[1]),
                "mean_blue": float(channel_means[2]),
                "latency_ms": kwargs["latency_ms"],
                "profile": model_metadata.get("profile"),
                "architecture": model_metadata.get("architecture"),
                "class_count": model_metadata.get("class_count"),
                "input_size": model_metadata.get("input_size"),
                "preprocessing_version": model_metadata.get("preprocessing_version"),
                "model_checksum": model_metadata.get("model_checksum"),
                "prediction_entropy": entropy,
            }
        )

    def validate_observation(self, observation: Any) -> dict[str, Any]:
        if not isinstance(observation, dict):
            raise ValueError("Image monitoring observation must be a mapping.")
        for field in ("request_id", "prediction_label", "probabilities"):
            if field not in observation:
                raise ValueError(f"Image monitoring observation is missing {field}.")
        return observation

    def summarize_predictions(self, records: list[dict[str, Any]]) -> dict[str, Any]:
        self.require_capability(MonitoringCapability.PREDICTION_SUMMARY)
        if not records:
            return {
                "total_predictions": 0,
                "prediction_distribution": {},
                "average_confidence": None,
                "average_width": None,
                "average_height": None,
                "average_latency_ms": None,
            }
        return {
            "total_predictions": len(records),
            "prediction_distribution": dict(
                Counter(str(record["prediction_label"]) for record in records)
            ),
            "average_confidence": _average(records, "confidence"),
            "average_width": _average(records, "image_width"),
            "average_height": _average(records, "image_height"),
            "average_latency_ms": _average(records, "latency_ms"),
        }

    def build_drift_report(self, **kwargs: Any) -> dict[str, Any]:
        self.require_capability(MonitoringCapability.DRIFT_REPORT)
        records = kwargs.get("records", [])
        if not isinstance(records, list):
            raise ValueError("records must be a list of image observations.")
        return {
            "method": "image_fixture_channel_stats",
            "record_count": len(records),
            "monitored_fields": [
                "mean_brightness",
                "mean_red",
                "mean_green",
                "mean_blue",
                "confidence",
                "prediction_label",
            ],
            "prediction_distribution": dict(
                Counter(str(record["prediction_label"]) for record in records)
            ),
            "average_brightness": _average(records, "mean_brightness"),
            "average_confidence": _average(records, "confidence"),
            "drift_detected": False,
            "note": (
                "Fixture drift report tracks channel statistics only; it is not semantic drift."
            ),
        }

    def monitoring_metadata(self) -> dict[str, Any]:
        return {
            "monitoring_name": self.monitoring_name,
            "drift_method": "image_fixture_channel_stats",
        }


def _average(records: list[dict[str, Any]], field: str) -> float | None:
    values = [float(record[field]) for record in records if record.get(field) is not None]
    if not values:
        return None
    return sum(values) / len(values)
