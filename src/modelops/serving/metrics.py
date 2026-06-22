from __future__ import annotations

from prometheus_client import Counter, Histogram

PREDICTIONS_TOTAL = Counter(
    "modelops_predictions_total",
    "Total number of single prediction requests.",
    ["model_name", "model_alias", "prediction_label"],
)

PREDICTION_LATENCY_SECONDS = Histogram(
    "modelops_prediction_latency_seconds",
    "Single prediction latency in seconds.",
    ["model_name", "model_alias"],
)

BATCH_PREDICTIONS_TOTAL = Counter(
    "modelops_batch_predictions_total",
    "Total number of batch prediction jobs.",
    ["model_name", "model_alias"],
)

BATCH_PREDICTION_ROWS_TOTAL = Counter(
    "modelops_batch_prediction_rows_total",
    "Total number of rows processed by batch prediction jobs.",
    ["model_name", "model_alias"],
)

BATCH_PREDICTION_LATENCY_SECONDS = Histogram(
    "modelops_batch_prediction_latency_seconds",
    "Batch prediction latency in seconds.",
    ["model_name", "model_alias"],
)

MODEL_RELOADS_TOTAL = Counter(
    "modelops_model_reloads_total",
    "Total number of successful model reloads.",
    ["model_name", "model_alias"],
)

API_ERRORS_TOTAL = Counter(
    "modelops_api_errors_total",
    "Total number of handled API errors.",
    ["error_code", "endpoint"],
)


def record_prediction_metrics(
    *,
    model_name: str,
    model_alias: str,
    prediction_label: str,
    latency_ms: float,
) -> None:
    PREDICTIONS_TOTAL.labels(
        model_name=model_name,
        model_alias=model_alias,
        prediction_label=prediction_label,
    ).inc()

    PREDICTION_LATENCY_SECONDS.labels(
        model_name=model_name,
        model_alias=model_alias,
    ).observe(latency_ms / 1000)


def record_batch_prediction_metrics(
    *,
    model_name: str,
    model_alias: str,
    row_count: int,
    latency_ms: float,
) -> None:
    BATCH_PREDICTIONS_TOTAL.labels(
        model_name=model_name,
        model_alias=model_alias,
    ).inc()

    BATCH_PREDICTION_ROWS_TOTAL.labels(
        model_name=model_name,
        model_alias=model_alias,
    ).inc(row_count)

    BATCH_PREDICTION_LATENCY_SECONDS.labels(
        model_name=model_name,
        model_alias=model_alias,
    ).observe(latency_ms / 1000)


def record_model_reload_metrics(
    *,
    model_name: str,
    model_alias: str,
) -> None:
    MODEL_RELOADS_TOTAL.labels(
        model_name=model_name,
        model_alias=model_alias,
    ).inc()


def record_api_error_metrics(
    *,
    error_code: str,
    endpoint: str,
) -> None:
    API_ERRORS_TOTAL.labels(
        error_code=error_code,
        endpoint=endpoint,
    ).inc()
