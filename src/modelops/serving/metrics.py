from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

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

JOBS_SUBMITTED_TOTAL = Counter(
    "modelops_jobs_submitted_total",
    "Total number of submitted background jobs.",
    ["job_type"],
)
JOBS_STATE_TOTAL = Counter(
    "modelops_jobs_state_total",
    "Total number of background jobs entering a terminal or running state.",
    ["status"],
)
JOBS_RUNNING = Gauge(
    "modelops_jobs_running",
    "Current number of running background jobs.",
)
JOBS_QUEUE_DEPTH = Gauge(
    "modelops_jobs_queue_depth",
    "Current local background-job queue depth.",
)
JOB_EXECUTION_SECONDS = Histogram(
    "modelops_job_execution_seconds",
    "Background-job execution duration in seconds.",
    ["job_type"],
)
PROMOTION_EVALUATIONS_TOTAL = Counter(
    "modelops_promotion_evaluations_total",
    "Total number of promotion policy evaluations.",
    ["policy_id", "target_alias", "decision_status"],
)
PROMOTION_EXECUTIONS_TOTAL = Counter(
    "modelops_promotion_executions_total",
    "Total number of promotion executions.",
    ["policy_id", "target_alias", "execution_status"],
)
PROMOTION_EVALUATION_SECONDS = Histogram(
    "modelops_promotion_evaluation_seconds",
    "Promotion policy evaluation duration in seconds.",
    ["policy_id", "target_alias"],
)
PROMOTION_EXECUTION_SECONDS = Histogram(
    "modelops_promotion_execution_seconds",
    "Promotion execution duration in seconds.",
    ["policy_id", "target_alias"],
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


def record_job_submitted(job_type: str) -> None:
    JOBS_SUBMITTED_TOTAL.labels(job_type=job_type).inc()


def record_job_state(status: str) -> None:
    JOBS_STATE_TOTAL.labels(status=status).inc()
    if status == "running":
        JOBS_RUNNING.inc()
    elif status in {"succeeded", "failed", "cancelled"}:
        JOBS_RUNNING.dec()


def record_job_execution(job_type: str, duration_seconds: float) -> None:
    JOB_EXECUTION_SECONDS.labels(job_type=job_type).observe(duration_seconds)


def record_job_queue_depth(depth: int) -> None:
    JOBS_QUEUE_DEPTH.set(depth)


def record_promotion_evaluation(
    policy_id: str,
    target_alias: str,
    decision_status: str,
    duration_seconds: float | None = None,
) -> None:
    PROMOTION_EVALUATIONS_TOTAL.labels(
        policy_id=policy_id,
        target_alias=target_alias,
        decision_status=decision_status,
    ).inc()
    if duration_seconds is not None:
        PROMOTION_EVALUATION_SECONDS.labels(
            policy_id=policy_id,
            target_alias=target_alias,
        ).observe(duration_seconds)


def record_promotion_execution(
    policy_id: str,
    target_alias: str,
    execution_status: str,
    duration_seconds: float | None = None,
) -> None:
    PROMOTION_EXECUTIONS_TOTAL.labels(
        policy_id=policy_id,
        target_alias=target_alias,
        execution_status=execution_status,
    ).inc()
    if duration_seconds is not None:
        PROMOTION_EXECUTION_SECONDS.labels(
            policy_id=policy_id,
            target_alias=target_alias,
        ).observe(duration_seconds)
