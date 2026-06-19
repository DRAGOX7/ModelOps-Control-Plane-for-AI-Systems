import pandas as pd

from modelops.evaluation.metrics import compute_binary_classification_metrics


def test_compute_binary_classification_metrics_returns_expected_values() -> None:
    y_true = pd.Series([0, 1, 1, 0])
    y_pred = pd.Series([0, 1, 0, 0])

    metrics = compute_binary_classification_metrics(y_true, y_pred)

    assert metrics.accuracy == 0.75
    assert metrics.precision == 1.0
    assert metrics.recall == 0.5
    assert metrics.f1 == 2 / 3
