from modelops.evaluation.gates import evaluate_metric_gates


def test_evaluate_metric_gates_passes_when_metrics_meet_thresholds() -> None:
    metrics = {
        "accuracy": 0.95,
        "precision": 0.94,
        "recall": 0.93,
        "f1": 0.92,
    }

    result = evaluate_metric_gates(metrics)

    assert result.passed is True
    assert result.failures == []


def test_evaluate_metric_gates_fails_when_metric_below_threshold() -> None:
    metrics = {
        "accuracy": 0.95,
        "precision": 0.94,
        "recall": 0.80,
        "f1": 0.88,
    }

    result = evaluate_metric_gates(metrics)

    assert result.passed is False
    assert len(result.failures) == 2


def test_evaluate_metric_gates_fails_when_metric_is_missing() -> None:
    metrics = {
        "accuracy": 0.95,
        "precision": 0.94,
        "recall": 0.93,
    }

    result = evaluate_metric_gates(metrics)

    assert result.passed is False
    assert result.failures == ["Missing required metric: f1"]
