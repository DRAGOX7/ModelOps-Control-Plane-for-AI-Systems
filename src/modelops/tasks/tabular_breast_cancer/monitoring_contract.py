from __future__ import annotations

from typing import Any, cast

import pandas as pd

from modelops.monitoring.contracts import (
    InvalidMonitoringObservationError,
    MonitoringCapability,
    TaskMonitoringContract,
)
from modelops.monitoring.drift import (
    DEFAULT_RELATIVE_MEAN_DIFF_THRESHOLD,
    DRIFT_REPORT_PATH,
    REFERENCE_DATA_PATH,
    DriftReport,
    build_inference_feature_frame,
    is_ks_available,
)
from modelops.monitoring.drift import (
    build_drift_report as build_tabular_drift_report,
)
from modelops.monitoring.summary import PredictionSummary, build_prediction_summary
from modelops.tasks.tabular_breast_cancer.adapter import TabularPredictionResult
from modelops.tasks.tabular_breast_cancer.contract import BREAST_CANCER_FEATURE_COLUMN_NAMES


class TabularBreastCancerMonitoringContract(
    TaskMonitoringContract[
        dict[str, Any],
        PredictionSummary,
        DriftReport,
        dict[str, Any],
    ]
):
    """Monitoring contract for the current tabular breast-cancer workload."""

    @property
    def monitoring_name(self) -> str:
        return "tabular_breast_cancer"

    @property
    def supported_capabilities(self) -> tuple[MonitoringCapability, ...]:
        return (
            MonitoringCapability.PREDICTION_OBSERVATION,
            MonitoringCapability.PREDICTION_SUMMARY,
            MonitoringCapability.DRIFT_REPORT,
        )

    def create_observation(self, **kwargs: Any) -> dict[str, Any]:
        self.require_capability(MonitoringCapability.PREDICTION_OBSERVATION)
        prediction_result = _prediction_result(kwargs["prediction_result"])
        features = _ordered_features(kwargs["features"])

        return self.validate_observation(
            {
                "request_id": kwargs["request_id"],
                "model_name": kwargs["model_name"],
                "model_alias": kwargs["model_alias"],
                "model_uri": kwargs["model_uri"],
                "features": features,
                "prediction": prediction_result.prediction,
                "prediction_label": prediction_result.prediction_label,
                "probability_class_0": prediction_result.probability_class_0,
                "probability_class_1": prediction_result.probability_class_1,
                "latency_ms": kwargs["latency_ms"],
            }
        )

    def validate_observation(self, observation: Any) -> dict[str, Any]:
        if not isinstance(observation, dict):
            raise InvalidMonitoringObservationError("Monitoring observation must be a mapping.")
        features = observation.get("features")
        if not isinstance(features, dict):
            raise InvalidMonitoringObservationError(
                "Tabular monitoring observation must contain feature values."
            )
        _ordered_features(features)
        return observation

    def summarize_predictions(self, records: list[dict[str, Any]]) -> PredictionSummary:
        self.require_capability(MonitoringCapability.PREDICTION_SUMMARY)
        return build_prediction_summary(cast(list[dict[str, object]], records))

    def build_drift_report(self, **kwargs: Any) -> DriftReport:
        self.require_capability(MonitoringCapability.DRIFT_REPORT)
        reference_data = kwargs.get("reference_data")
        current_data = kwargs.get("current_data")
        reference_data_path = kwargs.get("reference_data_path", REFERENCE_DATA_PATH)

        if reference_data is None:
            reference_data = pd.read_csv(reference_data_path)
        if current_data is None:
            records = kwargs.get("records", [])
            current_data = build_inference_feature_frame(records)

        return build_tabular_drift_report(
            reference_data=reference_data,
            current_data=current_data,
            reference_data_path=reference_data_path,
            relative_mean_diff_threshold=kwargs.get(
                "relative_mean_diff_threshold",
                DEFAULT_RELATIVE_MEAN_DIFF_THRESHOLD,
            ),
            psi_threshold_low=kwargs.get("psi_threshold_low", 0.1),
            psi_threshold_high=kwargs.get("psi_threshold_high", 0.25),
            ks_p_value_threshold=kwargs.get("ks_p_value_threshold", 0.05),
            min_records=kwargs.get("min_records", 20),
        )

    def monitoring_metadata(self) -> dict[str, Any]:
        return {
            "monitoring_name": self.monitoring_name,
            "feature_count": len(BREAST_CANCER_FEATURE_COLUMN_NAMES),
            "drift_report_path": str(DRIFT_REPORT_PATH),
            "ks_available": is_ks_available(),
        }


def _prediction_result(value: Any) -> TabularPredictionResult:
    if not isinstance(value, TabularPredictionResult):
        raise InvalidMonitoringObservationError(
            "prediction_result must be a TabularPredictionResult."
        )
    return value


def _ordered_features(features: Any) -> dict[str, float]:
    if not isinstance(features, dict):
        raise InvalidMonitoringObservationError("features must be a mapping.")
    missing_columns = [
        column for column in BREAST_CANCER_FEATURE_COLUMN_NAMES if column not in features
    ]
    if missing_columns:
        raise InvalidMonitoringObservationError(
            "Missing required breast cancer feature columns: " + ", ".join(missing_columns)
        )
    return {column: float(features[column]) for column in BREAST_CANCER_FEATURE_COLUMN_NAMES}
