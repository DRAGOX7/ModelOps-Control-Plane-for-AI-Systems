from prometheus_client import REGISTRY

from modelops.serving.metrics import (
    record_api_error_metrics,
    record_batch_prediction_metrics,
    record_model_reload_metrics,
    record_prediction_metrics,
)


def test_record_prediction_metrics_registers_counter_sample() -> None:
    record_prediction_metrics(
        model_name="test-model",
        model_alias="champion",
        prediction_label="benign",
        latency_ms=25.0,
    )

    sample_names = {sample.name for metric in REGISTRY.collect() for sample in metric.samples}

    assert "modelops_predictions_total" in sample_names
    assert "modelops_prediction_latency_seconds_count" in sample_names


def test_record_batch_prediction_metrics_registers_counter_sample() -> None:
    record_batch_prediction_metrics(
        model_name="test-model",
        model_alias="champion",
        row_count=2,
        latency_ms=50.0,
    )

    sample_names = {sample.name for metric in REGISTRY.collect() for sample in metric.samples}

    assert "modelops_batch_predictions_total" in sample_names
    assert "modelops_batch_prediction_rows_total" in sample_names
    assert "modelops_batch_prediction_latency_seconds_count" in sample_names


def test_record_model_reload_metrics_registers_counter_sample() -> None:
    record_model_reload_metrics(
        model_name="test-model",
        model_alias="champion",
    )

    sample_names = {sample.name for metric in REGISTRY.collect() for sample in metric.samples}

    assert "modelops_model_reloads_total" in sample_names


def test_record_api_error_metrics_registers_counter_sample() -> None:
    record_api_error_metrics(
        error_code="TEST_ERROR",
        endpoint="/test",
    )

    sample_names = {sample.name for metric in REGISTRY.collect() for sample in metric.samples}

    assert "modelops_api_errors_total" in sample_names
