from modelops.monitoring.summary import build_prediction_summary


def test_build_prediction_summary_returns_empty_summary_for_no_records() -> None:
    summary = build_prediction_summary([])

    assert summary["total_predictions"] == 0
    assert summary["average_latency_ms"] is None
    assert summary["prediction_distribution"] == {}
    assert summary["latest_timestamp_utc"] is None
    assert summary["model_uri"] is None


def test_build_prediction_summary_aggregates_prediction_logs() -> None:
    summary = build_prediction_summary(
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

    assert summary["total_predictions"] == 3
    assert summary["average_latency_ms"] == 20.0
    assert summary["prediction_distribution"] == {"1": 2, "0": 1}
    assert summary["latest_timestamp_utc"] == "2026-01-01T00:00:02+00:00"
    assert summary["model_uri"] == "models:/baseline-classifier@champion"
