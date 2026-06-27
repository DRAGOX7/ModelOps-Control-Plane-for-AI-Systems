import pandas as pd
import pytest

from modelops.monitoring.drift import (
    build_drift_report,
    build_inference_feature_frame,
    calculate_population_stability_index,
    classify_drift_severity,
)


def test_build_inference_feature_frame_extracts_features_from_logs() -> None:
    records = [
        {
            "request_id": "request-1",
            "features": {
                "mean radius": 10.0,
                "mean texture": 20.0,
            },
        },
        {
            "request_id": "request-2",
            "features": {
                "mean radius": 12.0,
                "mean texture": 22.0,
            },
        },
    ]

    dataframe = build_inference_feature_frame(records)

    assert len(dataframe) == 2
    assert list(dataframe.columns) == ["mean radius", "mean texture"]
    assert dataframe["mean radius"].mean() == 11.0


def test_build_drift_report_flags_large_mean_shift() -> None:
    reference_data = pd.DataFrame(
        {
            "mean radius": [10.0, 10.0, 10.0],
            "mean texture": [20.0, 20.0, 20.0],
            "target": [0, 1, 1],
        }
    )
    current_data = pd.DataFrame(
        {
            "mean radius": [20.0, 20.0, 20.0],
            "mean texture": [21.0, 21.0, 21.0],
        }
    )

    report = build_drift_report(
        reference_data=reference_data,
        current_data=current_data,
        relative_mean_diff_threshold=0.25,
        psi_threshold_low=100.0,
        psi_threshold_high=200.0,
        ks_p_value_threshold=0.0,
        min_records=1,
    )

    assert report["drift_detected"] is True
    assert report["drifted_feature_count"] == 1
    assert report["drifted_features"] == ["mean radius"]


def test_build_drift_report_returns_no_drift_for_small_shift() -> None:
    reference_data = pd.DataFrame(
        {
            "mean radius": [10.0, 10.0, 10.0],
            "target": [0, 1, 1],
        }
    )
    current_data = pd.DataFrame(
        {
            "mean radius": [11.0, 11.0, 11.0],
        }
    )

    report = build_drift_report(
        reference_data=reference_data,
        current_data=current_data,
        relative_mean_diff_threshold=0.25,
        psi_threshold_low=100.0,
        psi_threshold_high=200.0,
        ks_p_value_threshold=0.0,
        min_records=1,
    )

    assert report["drift_detected"] is False
    assert report["drifted_feature_count"] == 0
    assert report["drifted_features"] == []


def test_calculate_population_stability_index_returns_zero_for_same_distribution() -> None:
    psi = calculate_population_stability_index(
        reference_values=pd.Series([1.0, 2.0, 3.0, 4.0]),
        current_values=pd.Series([1.0, 2.0, 3.0, 4.0]),
        bins=4,
    )

    assert psi == 0.0


def test_calculate_population_stability_index_handles_zero_bins_safely() -> None:
    psi = calculate_population_stability_index(
        reference_values=pd.Series([0.0, 0.0, 0.0, 0.0]),
        current_values=pd.Series([1.0, 1.0, 1.0, 1.0]),
        bins=4,
    )

    assert psi > 0


def test_classify_drift_severity_uses_psi_thresholds() -> None:
    assert classify_drift_severity(0.01, low_threshold=0.1, high_threshold=0.25) == "none"
    assert classify_drift_severity(0.15, low_threshold=0.1, high_threshold=0.25) == "medium"
    assert classify_drift_severity(0.30, low_threshold=0.1, high_threshold=0.25) == "high"


def test_build_drift_report_returns_insufficient_data_below_min_records() -> None:
    reference_data = pd.DataFrame(
        {
            "mean radius": [10.0, 11.0, 12.0, 13.0],
            "target": [0, 1, 1, 0],
        }
    )
    current_data = pd.DataFrame({"mean radius": [10.0, 11.0]})

    report = build_drift_report(
        reference_data=reference_data,
        current_data=current_data,
        min_records=3,
    )

    assert report["insufficient_data"] is True
    assert report["drift_severity"] == "none"
    assert report["thresholds"]["min_records"] == 3
    assert report["top_drifted_features"] == []


def test_build_drift_report_includes_statistical_fields() -> None:
    reference_data = pd.DataFrame(
        {
            "mean radius": [10.0, 10.5, 11.0, 11.5, 12.0, 12.5],
            "target": [0, 1, 1, 0, 1, 0],
        }
    )
    current_data = pd.DataFrame(
        {
            "mean radius": [20.0, 20.5, 21.0, 21.5, 22.0, 22.5],
        }
    )

    report = build_drift_report(
        reference_data=reference_data,
        current_data=current_data,
        min_records=3,
    )

    assert report["method"] == "psi+ks+relative_mean"
    assert report["drift_severity"] in {"medium", "high"}
    assert report["drifted_feature_count"] == 1
    assert report["top_drifted_features"][0]["feature"] == "mean radius"
    feature_result = report["feature_results"][0]
    assert feature_result["psi"] > 0.25
    assert "ks_statistic" in feature_result
    assert "ks_p_value" in feature_result


def test_build_drift_report_falls_back_when_ks_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("modelops.monitoring.drift._ks_2samp", None)
    reference_data = pd.DataFrame({"mean radius": [1.0, 2.0, 3.0], "target": [0, 1, 0]})
    current_data = pd.DataFrame({"mean radius": [2.0, 3.0, 4.0]})

    report = build_drift_report(
        reference_data=reference_data,
        current_data=current_data,
        min_records=3,
    )

    assert report["method"] == "psi+relative_mean"
    assert report["feature_results"][0]["ks_statistic"] is None
    assert report["feature_results"][0]["ks_p_value"] is None
