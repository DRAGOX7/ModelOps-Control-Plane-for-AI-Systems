from __future__ import annotations

import json
from pathlib import Path
from typing import Any, TypedDict

import pandas as pd

from modelops.monitoring.prediction_logger import read_prediction_logs

REFERENCE_DATA_PATH = Path("data/processed/train.csv")
DRIFT_REPORT_PATH = Path("reports/drift/latest_drift_report.json")

TARGET_COLUMN = "target"
DEFAULT_RELATIVE_MEAN_DIFF_THRESHOLD = 0.25


class FeatureDriftResult(TypedDict):
    feature: str
    reference_mean: float
    current_mean: float
    relative_mean_difference: float
    drift_detected: bool


class DriftReport(TypedDict):
    reference_data_path: str
    inference_record_count: int
    checked_feature_count: int
    drifted_feature_count: int
    drift_detected: bool
    relative_mean_diff_threshold: float
    drifted_features: list[str]
    feature_results: list[FeatureDriftResult]


def _safe_relative_difference(reference_value: float, current_value: float) -> float:
    if reference_value == 0:
        return abs(current_value - reference_value)

    return abs(current_value - reference_value) / abs(reference_value)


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

        drift_detected = relative_difference > relative_mean_diff_threshold

        feature_results.append(
            {
                "feature": feature,
                "reference_mean": reference_mean,
                "current_mean": current_mean,
                "relative_mean_difference": relative_difference,
                "drift_detected": drift_detected,
            }
        )

    drifted_features = [result["feature"] for result in feature_results if result["drift_detected"]]

    return {
        "reference_data_path": str(reference_data_path),
        "inference_record_count": int(len(current_data)),
        "checked_feature_count": len(feature_results),
        "drifted_feature_count": len(drifted_features),
        "drift_detected": len(drifted_features) > 0,
        "relative_mean_diff_threshold": relative_mean_diff_threshold,
        "drifted_features": drifted_features,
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
    reference_data = pd.read_csv(reference_data_path)
    records = read_prediction_logs()
    current_data = build_inference_feature_frame(records)

    report = build_drift_report(
        reference_data=reference_data,
        current_data=current_data,
        reference_data_path=reference_data_path,
    )
    write_drift_report(report, output_path=output_path)

    return report
