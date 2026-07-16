from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

HTTP_REQUESTS_TOTAL = Counter(
    "modelops_http_requests_total",
    "Eligible HTTP requests by bounded route group and status class.",
    ["route_group", "method", "status_class"],
)
HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "modelops_http_request_duration_seconds",
    "Eligible HTTP request duration in seconds.",
    ["route_group", "method"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30),
)
PREDICTION_REQUESTS_TOTAL = Counter(
    "modelops_prediction_requests_total",
    "Prediction request outcomes by bounded status.",
    ["status"],
)
REQUEST_TIMEOUTS_TOTAL = Counter(
    "modelops_request_timeouts_total",
    "Requests that exceeded the configured application timeout.",
    ["route_group"],
)
JOB_QUEUE_WAIT_SECONDS = Histogram(
    "modelops_job_queue_wait_seconds",
    "Time from job submission to worker execution.",
    ["job_type"],
    buckets=(0.01, 0.1, 0.5, 1, 2.5, 5, 10, 30, 60),
)
DEPENDENCY_READY = Gauge(
    "modelops_dependency_ready",
    "Dependency readiness state, one for ready and zero for unavailable.",
    ["dependency"],
)
FINAL_ADMIN_PROTECTION_TOTAL = Counter(
    "modelops_final_admin_protection_total",
    "Attempts blocked by final-administrator protection.",
)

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
JOB_CLAIMS_TOTAL = Counter(
    "modelops_job_claims_total",
    "Total database-backed job claims.",
    ["backend", "job_type", "result"],
)
JOB_LEASE_RENEWALS_TOTAL = Counter(
    "modelops_job_lease_renewals_total",
    "Total job lease renewal attempts.",
    ["backend", "result"],
)
JOB_LEASE_RECOVERIES_TOTAL = Counter(
    "modelops_job_lease_recoveries_total",
    "Total expired job lease recoveries.",
    ["backend", "result"],
)
JOB_OWNERSHIP_CONFLICTS_TOTAL = Counter(
    "modelops_job_ownership_conflicts_total",
    "Total rejected job ownership updates.",
    ["backend", "operation"],
)
STATE_REVISION_CONFLICTS_TOTAL = Counter(
    "modelops_state_revision_conflicts_total",
    "Total optimistic concurrency conflicts.",
    ["backend", "operation"],
)
ACTIVE_LEASED_JOBS = Gauge(
    "modelops_active_leased_jobs",
    "Current number of database-backed active job leases.",
    ["backend"],
)
COORDINATION_ERRORS_TOTAL = Counter(
    "modelops_coordination_errors_total",
    "Total coordination loop errors.",
    ["backend", "operation"],
)
PROMOTION_LOCKS_TOTAL = Counter(
    "modelops_promotion_lock_acquisitions_total",
    "Total distributed promotion lock attempts.",
    ["backend", "result"],
)
AUTHENTICATION_ATTEMPTS_TOTAL = Counter(
    "modelops_authentication_attempts_total",
    "Authentication attempts by bounded result and mode.",
    ["result", "auth_mode", "principal_type"],
)
AUTHORIZATION_DECISIONS_TOTAL = Counter(
    "modelops_authorization_decisions_total",
    "Authorization decisions for fixed permissions.",
    ["result", "permission"],
)
LEGACY_AUTH_USAGE_TOTAL = Counter(
    "modelops_legacy_auth_usage_total",
    "Legacy API-key requests accepted during migration.",
    ["key_type"],
)
IDENTITY_CREDENTIAL_EVENTS_TOTAL = Counter(
    "modelops_identity_credential_events_total",
    "Credential lifecycle events.",
    ["event"],
)
DEPLOYMENT_RELEASES_TOTAL = Counter(
    "modelops_deployment_releases_total",
    "Deployment release records by outcome.",
    ["result"],
)
ROLLBACK_PLANS_TOTAL = Counter(
    "modelops_rollback_plans_total",
    "Rollback plans by outcome.",
    ["result", "compatibility_status"],
)
ROLLBACK_EXECUTIONS_TOTAL = Counter(
    "modelops_rollback_executions_total",
    "Rollback executions by bounded outcome.",
    ["result"],
)
ROLLBACK_LOCK_CONFLICTS_TOTAL = Counter(
    "modelops_rollback_lock_conflicts_total",
    "Rollback lock conflicts.",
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


def record_job_claim(backend: str, job_type: str, result: str) -> None:
    JOB_CLAIMS_TOTAL.labels(backend=backend, job_type=job_type, result=result).inc()


def record_job_lease_renewal(backend: str, result: str) -> None:
    JOB_LEASE_RENEWALS_TOTAL.labels(backend=backend, result=result).inc()


def record_job_lease_recovery(backend: str, result: str) -> None:
    JOB_LEASE_RECOVERIES_TOTAL.labels(backend=backend, result=result).inc()


def record_ownership_conflict(backend: str, operation: str) -> None:
    JOB_OWNERSHIP_CONFLICTS_TOTAL.labels(backend=backend, operation=operation).inc()


def record_revision_conflict(backend: str, operation: str) -> None:
    STATE_REVISION_CONFLICTS_TOTAL.labels(backend=backend, operation=operation).inc()


def record_active_leases(backend: str, count: int) -> None:
    ACTIVE_LEASED_JOBS.labels(backend=backend).set(count)


def record_coordination_error(backend: str, operation: str) -> None:
    COORDINATION_ERRORS_TOTAL.labels(backend=backend, operation=operation).inc()


def record_promotion_lock(backend: str, result: str) -> None:
    PROMOTION_LOCKS_TOTAL.labels(backend=backend, result=result).inc()


def record_authentication_attempt(
    result: str,
    auth_mode: str,
    principal_type: str = "unknown",
) -> None:
    AUTHENTICATION_ATTEMPTS_TOTAL.labels(
        result=result,
        auth_mode=auth_mode,
        principal_type=principal_type,
    ).inc()


def record_authorization_decision(result: str, permission: str) -> None:
    AUTHORIZATION_DECISIONS_TOTAL.labels(result=result, permission=permission).inc()


def record_legacy_auth_usage(key_type: str) -> None:
    LEGACY_AUTH_USAGE_TOTAL.labels(key_type=key_type).inc()


def record_identity_credential_event(event: str) -> None:
    IDENTITY_CREDENTIAL_EVENTS_TOTAL.labels(event=event).inc()


def record_deployment_release(result: str) -> None:
    DEPLOYMENT_RELEASES_TOTAL.labels(result=result).inc()


def record_rollback_plan(result: str, compatibility_status: str = "unknown") -> None:
    ROLLBACK_PLANS_TOTAL.labels(result=result, compatibility_status=compatibility_status).inc()


def record_rollback_execution(result: str) -> None:
    ROLLBACK_EXECUTIONS_TOTAL.labels(result=result).inc()


def record_http_request(
    *,
    route_group: str,
    method: str,
    status_code: int,
    duration_seconds: float,
) -> None:
    HTTP_REQUESTS_TOTAL.labels(
        route_group=route_group,
        method=method,
        status_class=f"{status_code // 100}xx",
    ).inc()
    HTTP_REQUEST_DURATION_SECONDS.labels(route_group=route_group, method=method).observe(
        duration_seconds
    )


def record_prediction_request(status: str) -> None:
    PREDICTION_REQUESTS_TOTAL.labels(status=status).inc()


def record_request_timeout(route_group: str) -> None:
    REQUEST_TIMEOUTS_TOTAL.labels(route_group=route_group).inc()


def record_job_queue_wait(job_type: str, duration_seconds: float) -> None:
    JOB_QUEUE_WAIT_SECONDS.labels(job_type=job_type).observe(duration_seconds)


def record_dependency_ready(dependency: str, ready: bool) -> None:
    DEPENDENCY_READY.labels(dependency=dependency).set(1 if ready else 0)


def record_final_admin_protection() -> None:
    FINAL_ADMIN_PROTECTION_TOTAL.inc()
