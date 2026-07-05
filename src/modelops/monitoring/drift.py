from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, TypedDict

import numpy as np
import pandas as pd

from modelops.core.config import get_settings
from modelops.monitoring.prediction_logger import read_prediction_logs

try:
    from scipy.stats import ks_2samp as _ks_2samp
except ImportError:  # pragma: no cover - exercised with monkeypatch in unit tests.
    _ks_2samp = None

REFERENCE_DATA_PATH = Path("data/processed/train.csv")
DRIFT_REPORT_PATH = Path("reports/drift/latest_drift_report.json")

TARGET_COLUMN = "target"
DEFAULT_RELATIVE_MEAN_DIFF_THRESHOLD = 0.25
DEFAULT_PSI_BINS = 10
PSI_EPSILON = 1e-6
DriftSeverity = str


class FeatureDriftResult(TypedDict):
    feature: str
    reference_mean: float
    current_mean: float
    relative_mean_difference: float
    psi: float
    ks_statistic: float | None
    ks_p_value: float | None
    drift_severity: DriftSeverity
    drift_detected: bool


class DriftThresholds(TypedDict):
    psi_low: float
    psi_high: float
    ks_p_value: float
    min_records: int
    relative_mean_difference: float


class TopDriftedFeature(TypedDict):
    feature: str
    psi: float
    severity: DriftSeverity


class DriftReport(TypedDict):
    reference_data_path: str
    inference_record_count: int
    checked_feature_count: int
    drifted_feature_count: int
    drift_detected: bool
    drift_severity: DriftSeverity
    insufficient_data: bool
    method: str
    thresholds: DriftThresholds
    relative_mean_diff_threshold: float
    drifted_features: list[str]
    top_drifted_features: list[TopDriftedFeature]
    feature_results: list[FeatureDriftResult]


def _safe_relative_difference(reference_value: float, current_value: float) -> float:
    if reference_value == 0:
        return abs(current_value - reference_value)

    return abs(current_value - reference_value) / abs(reference_value)


def calculate_population_stability_index(
    reference_values: pd.Series,
    current_values: pd.Series,
    bins: int = DEFAULT_PSI_BINS,
) -> float:
    reference_numeric = pd.to_numeric(reference_values, errors="coerce").dropna()
    current_numeric = pd.to_numeric(current_values, errors="coerce").dropna()

    if reference_numeric.empty or current_numeric.empty:
        return 0.0

    combined_min = float(min(reference_numeric.min(), current_numeric.min()))
    combined_max = float(max(reference_numeric.max(), current_numeric.max()))

    if combined_min == combined_max:
        return 0.0

    bin_edges = np.linspace(combined_min, combined_max, bins + 1)
    reference_counts, _ = np.histogram(reference_numeric, bins=bin_edges)
    current_counts, _ = np.histogram(current_numeric, bins=bin_edges)

    reference_distribution = np.clip(
        reference_counts / len(reference_numeric),
        PSI_EPSILON,
        None,
    )
    current_distribution = np.clip(
        current_counts / len(current_numeric),
        PSI_EPSILON,
        None,
    )

    psi = sum(
        (current_percent - reference_percent) * math.log(current_percent / reference_percent)
        for reference_percent, current_percent in zip(
            reference_distribution,
            current_distribution,
            strict=True,
        )
    )

    return float(max(psi, 0.0))


def classify_drift_severity(
    psi: float,
    *,
    low_threshold: float,
    high_threshold: float,
    ks_p_value: float | None = None,
    ks_p_value_threshold: float = 0.05,
    relative_mean_difference: float | None = None,
    relative_mean_diff_threshold: float = DEFAULT_RELATIVE_MEAN_DIFF_THRESHOLD,
) -> DriftSeverity:
    if psi >= high_threshold:
        return "high"
    if psi >= low_threshold:
        return "medium"
    if ks_p_value is not None and ks_p_value < ks_p_value_threshold:
        return "low"
    if (
        relative_mean_difference is not None
        and relative_mean_difference > relative_mean_diff_threshold
    ):
        return "low"
    return "none"


def _calculate_ks_statistic(
    reference_values: pd.Series,
    current_values: pd.Series,
) -> tuple[float | None, float | None]:
    if _ks_2samp is None:
        return None, None

    reference_numeric = pd.to_numeric(reference_values, errors="coerce").dropna()
    current_numeric = pd.to_numeric(current_values, errors="coerce").dropna()
    if reference_numeric.empty or current_numeric.empty:
        return None, None

    result = _ks_2samp(reference_numeric, current_numeric)
    return float(result.statistic), float(result.pvalue)


def is_ks_available() -> bool:
    return _ks_2samp is not None


def _overall_drift_severity(feature_results: list[FeatureDriftResult]) -> DriftSeverity:
    severities = [result["drift_severity"] for result in feature_results]
    if "high" in severities:
        return "high"
    if "medium" in severities:
        return "medium"
    if "low" in severities:
        return "low"
    return "none"


def build_inference_feature_frame(
    records: list[dict[str, Any]],
) -> pd.DataFrame:
    feature_rows = [
        record["features"] for record in records if isinstance(record.get("features"), dict)
    ]

    if not feature_rows:
        return pd.DataFrame()

    return pd.DataFrame(feature_rows)


def build_drift_report(
    reference_data: pd.DataFrame,
    current_data: pd.DataFrame,
    reference_data_path: Path = REFERENCE_DATA_PATH,
    relative_mean_diff_threshold: float = DEFAULT_RELATIVE_MEAN_DIFF_THRESHOLD,
    psi_threshold_low: float = 0.1,
    psi_threshold_high: float = 0.25,
    ks_p_value_threshold: float = 0.05,
    min_records: int = 20,
) -> DriftReport:
    feature_columns = [
        column
        for column in reference_data.columns
        if column != TARGET_COLUMN and pd.api.types.is_numeric_dtype(reference_data[column])
    ]

    feature_results: list[FeatureDriftResult] = []

    for feature in feature_columns:
        if feature not in current_data.columns:
            continue

        reference_mean = float(reference_data[feature].mean())
        current_mean = float(pd.to_numeric(current_data[feature], errors="coerce").mean())

        if pd.isna(current_mean):
            continue

        relative_difference = _safe_relative_difference(reference_mean, current_mean)
        psi = calculate_population_stability_index(
            reference_values=reference_data[feature],
            current_values=current_data[feature],
        )
        ks_statistic, ks_p_value = _calculate_ks_statistic(
            reference_values=reference_data[feature],
            current_values=current_data[feature],
        )
        feature_severity = classify_drift_severity(
            psi,
            low_threshold=psi_threshold_low,
            high_threshold=psi_threshold_high,
            ks_p_value=ks_p_value,
            ks_p_value_threshold=ks_p_value_threshold,
            relative_mean_difference=relative_difference,
            relative_mean_diff_threshold=relative_mean_diff_threshold,
        )

        drift_detected = feature_severity != "none"

        feature_results.append(
            {
                "feature": feature,
                "reference_mean": reference_mean,
                "current_mean": current_mean,
                "relative_mean_difference": relative_difference,
                "psi": psi,
                "ks_statistic": ks_statistic,
                "ks_p_value": ks_p_value,
                "drift_severity": feature_severity,
                "drift_detected": drift_detected,
            }
        )

    insufficient_data = len(current_data) < min_records
    if insufficient_data:
        drifted_features: list[str] = []
        drifted_feature_count = 0
        drift_detected = False
        drift_severity: DriftSeverity = "none"
    else:
        drifted_features = [
            result["feature"] for result in feature_results if result["drift_detected"]
        ]
        drifted_feature_count = len(drifted_features)
        drift_detected = drifted_feature_count > 0
        drift_severity = _overall_drift_severity(feature_results)

    top_drifted_features: list[TopDriftedFeature] = []
    if not insufficient_data:
        for result in sorted(feature_results, key=lambda item: item["psi"], reverse=True):
            if not result["drift_detected"]:
                continue
            top_drifted_features.append(
                {
                    "feature": result["feature"],
                    "psi": result["psi"],
                    "severity": result["drift_severity"],
                }
            )
            if len(top_drifted_features) == 5:
                break

    return {
        "reference_data_path": str(reference_data_path),
        "inference_record_count": int(len(current_data)),
        "checked_feature_count": len(feature_results),
        "drifted_feature_count": drifted_feature_count,
        "drift_detected": drift_detected,
        "drift_severity": drift_severity,
        "insufficient_data": insufficient_data,
        "method": "psi+ks+relative_mean" if _ks_2samp is not None else "psi+relative_mean",
        "thresholds": {
            "psi_low": psi_threshold_low,
            "psi_high": psi_threshold_high,
            "ks_p_value": ks_p_value_threshold,
            "min_records": min_records,
            "relative_mean_difference": relative_mean_diff_threshold,
        },
        "relative_mean_diff_threshold": relative_mean_diff_threshold,
        "drifted_features": drifted_features,
        "top_drifted_features": top_drifted_features,
        "feature_results": feature_results,
    }


def write_drift_report(
    report: DriftReport,
    output_path: Path = DRIFT_REPORT_PATH,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return output_path


def generate_drift_report(
    reference_data_path: Path = REFERENCE_DATA_PATH,
    output_path: Path = DRIFT_REPORT_PATH,
) -> DriftReport:
    from modelops.serving.adapters import get_monitoring_contract

    settings = get_settings()
    reference_data = pd.read_csv(reference_data_path)
    records = read_prediction_logs()
    current_data = build_inference_feature_frame(records)

    report = get_monitoring_contract().build_drift_report(
        reference_data=reference_data,
        current_data=current_data,
        reference_data_path=reference_data_path,
        psi_threshold_low=settings.modelops_drift_psi_threshold_low,
        psi_threshold_high=settings.modelops_drift_psi_threshold_high,
        ks_p_value_threshold=settings.modelops_drift_ks_p_value_threshold,
        min_records=settings.modelops_drift_min_records,
    )
    write_drift_report(report, output_path=output_path)

    return report
