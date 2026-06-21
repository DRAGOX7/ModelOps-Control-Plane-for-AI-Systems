import pandas as pd

from modelops.monitoring.drift import (
    build_drift_report,
    build_inference_feature_frame,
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
    )

    assert report["drift_detected"] is False
    assert report["drifted_feature_count"] == 0
    assert report["drifted_features"] == []
