from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from modelops.monitoring.contracts import MonitoringCapability
from modelops.tasks.tabular_breast_cancer.adapter import TabularPredictionResult
from modelops.tasks.tabular_breast_cancer.contract import BREAST_CANCER_FEATURE_COLUMN_NAMES
from modelops.tasks.tabular_breast_cancer.monitoring_contract import (
    TabularBreastCancerMonitoringContract,
)

VALID_FEATURES: dict[str, float] = {
    "mean radius": 17.99,
    "mean texture": 10.38,
    "mean perimeter": 122.8,
    "mean area": 1001.0,
    "mean smoothness": 0.1184,
    "mean compactness": 0.2776,
    "mean concavity": 0.3001,
    "mean concave points": 0.1471,
    "mean symmetry": 0.2419,
    "mean fractal dimension": 0.07871,
    "radius error": 1.095,
    "texture error": 0.9053,
    "perimeter error": 8.589,
    "area error": 153.4,
    "smoothness error": 0.006399,
    "compactness error": 0.04904,
    "concavity error": 0.05373,
    "concave points error": 0.01587,
    "symmetry error": 0.03003,
    "fractal dimension error": 0.006193,
    "worst radius": 25.38,
    "worst texture": 17.33,
    "worst perimeter": 184.6,
    "worst area": 2019.0,
    "worst smoothness": 0.1622,
    "worst compactness": 0.6656,
    "worst concavity": 0.7119,
    "worst concave points": 0.2654,
    "worst symmetry": 0.4601,
    "worst fractal dimension": 0.1189,
}


def test_tabular_monitoring_capabilities_are_deterministic() -> None:
    contract = TabularBreastCancerMonitoringContract()

    assert contract.monitoring_name == "tabular_breast_cancer"
    assert contract.supported_capabilities == (
        MonitoringCapability.PREDICTION_OBSERVATION,
        MonitoringCapability.PREDICTION_SUMMARY,
        MonitoringCapability.DRIFT_REPORT,
    )


def test_tabular_observation_preserves_feature_order_label_and_probabilities() -> None:
    contract = TabularBreastCancerMonitoringContract()

    observation = contract.create_observation(
        request_id="request-1",
        model_name="baseline-classifier",
        model_alias="champion",
        model_uri="models:/baseline-classifier@champion",
        features=VALID_FEATURES,
        prediction_result=TabularPredictionResult(
            prediction=0,
            prediction_label="malignant",
            probability_class_0=0.9843,
            probability_class_1=0.0157,
        ),
        latency_ms=12.5,
    )

    assert list(observation["features"]) == list(BREAST_CANCER_FEATURE_COLUMN_NAMES)
    assert observation["prediction"] == 0
    assert observation["prediction_label"] == "malignant"
    assert observation["probability_class_0"] == 0.9843
    assert observation["probability_class_1"] == 0.0157


def test_tabular_prediction_summary_matches_existing_shape() -> None:
    contract = TabularBreastCancerMonitoringContract()

    summary = contract.summarize_predictions(
        [
            {
                "timestamp_utc": "2026-01-01T00:00:00+00:00",
                "prediction": 1,
                "latency_ms": 10.0,
                "model_uri": "models:/baseline-classifier@champion",
            },
            {
                "timestamp_utc": "2026-01-01T00:00:01+00:00",
                "prediction": 0,
                "latency_ms": 20.0,
                "model_uri": "models:/baseline-classifier@champion",
            },
            {
                "timestamp_utc": "2026-01-01T00:00:02+00:00",
                "prediction": 1,
                "latency_ms": 30.0,
                "model_uri": "models:/baseline-classifier@champion",
            },
        ]
    )

    assert summary == {
        "total_predictions": 3,
        "average_latency_ms": 20.0,
        "prediction_distribution": {"1": 2, "0": 1},
        "latest_timestamp_utc": "2026-01-01T00:00:02+00:00",
        "model_uri": "models:/baseline-classifier@champion",
    }


def test_tabular_drift_report_preserves_psi_ks_and_top_feature_order() -> None:
    contract = TabularBreastCancerMonitoringContract()
    reference_data = pd.DataFrame(
        {
            "mean radius": [10.0, 10.5, 11.0, 11.5, 12.0, 12.5],
            "mean texture": [20.0, 20.0, 20.0, 20.0, 20.0, 20.0],
            "target": [0, 1, 1, 0, 1, 0],
        }
    )
    current_data = pd.DataFrame(
        {
            "mean radius": [20.0, 20.5, 21.0, 21.5, 22.0, 22.5],
            "mean texture": [20.0, 20.0, 20.0, 20.0, 20.0, 20.0],
        }
    )

    report = contract.build_drift_report(
        reference_data=reference_data,
        current_data=current_data,
        reference_data_path=Path("data/processed/train.csv"),
        min_records=3,
    )

    assert report["method"] in {"psi+ks+relative_mean", "psi+relative_mean"}
    assert report["drifted_feature_count"] == 1
    assert report["top_drifted_features"][0]["feature"] == "mean radius"
    assert report["feature_results"][0]["feature"] == "mean radius"
    assert report["feature_results"][0]["psi"] > 0.25
    assert "ks_statistic" in report["feature_results"][0]
    assert "ks_p_value" in report["feature_results"][0]


def test_tabular_drift_report_preserves_insufficient_data_behavior() -> None:
    contract = TabularBreastCancerMonitoringContract()
    reference_data = pd.DataFrame({"mean radius": [10.0, 11.0, 12.0], "target": [0, 1, 0]})
    current_data = pd.DataFrame({"mean radius": [10.0, 11.0]})

    report = contract.build_drift_report(
        reference_data=reference_data,
        current_data=current_data,
        min_records=3,
    )

    assert report["insufficient_data"] is True
    assert report["drift_detected"] is False
    assert report["drift_severity"] == "none"
    assert report["top_drifted_features"] == []


def test_tabular_drift_report_falls_back_when_ks_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("modelops.monitoring.drift._ks_2samp", None)
    reference_data = pd.DataFrame({"mean radius": [1.0, 2.0, 3.0], "target": [0, 1, 0]})
    current_data = pd.DataFrame({"mean radius": [2.0, 3.0, 4.0]})

    report = TabularBreastCancerMonitoringContract().build_drift_report(
        reference_data=reference_data,
        current_data=current_data,
        min_records=3,
    )

    assert report["method"] == "psi+relative_mean"
    assert report["feature_results"][0]["ks_statistic"] is None
    assert report["feature_results"][0]["ks_p_value"] is None
