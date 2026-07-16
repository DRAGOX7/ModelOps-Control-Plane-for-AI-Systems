"""Initial service-level objective definitions for the local prototype."""

from __future__ import annotations

from modelops.reliability.models import (
    ServiceLevelIndicator,
    ServiceLevelObjective,
    SLOTarget,
    SLOWindow,
)

API_AVAILABILITY = ServiceLevelIndicator(
    "api_availability",
    "API successful-request availability",
    "Eligible API requests completed with a successful response.",
    "All non-probe, non-metrics, non-documentation HTTP requests.",
    (
        "liveness/readiness probes",
        "metrics scraping",
        "documentation routes",
        "expected 4xx client validation and authorization responses",
        "429 rate-limit responses tracked separately",
    ),
)
PREDICTION_AVAILABILITY = ServiceLevelIndicator(
    "prediction_availability",
    "Prediction successful-request availability",
    "Eligible single and batch prediction requests completed successfully.",
    "Prediction endpoints excluding expected client validation and authorization errors.",
    ("429 rate-limit responses tracked separately",),
)
JOB_RELIABILITY = ServiceLevelIndicator(
    "job_success",
    "Background-job successful completion rate",
    "Jobs reaching succeeded divided by terminal jobs observed in the window.",
    "Submitted background jobs with a terminal outcome.",
    ("cancelled jobs requested by the caller",),
)
PROMOTION_RELIABILITY = ServiceLevelIndicator(
    "promotion_success",
    "Promotion execution success rate",
    "Promotion executions completed successfully divided by attempted executions.",
    "Promotion execution attempts.",
)
API_LATENCY = ServiceLevelIndicator(
    "api_latency_p95",
    "API p95 latency",
    "Eligible API request latency measured at the application boundary.",
    "Eligible API requests.",
)
PREDICTION_LATENCY = ServiceLevelIndicator(
    "prediction_latency_p95",
    "Prediction p95 latency",
    "Prediction request latency measured around model-backed inference.",
    "Single and batch prediction requests.",
)


def default_slos(
    *,
    minimum_events: int = 20,
    api_availability_target: float = 0.995,
    prediction_availability_target: float = 0.99,
    job_success_target: float = 0.99,
    promotion_success_target: float = 0.99,
    api_latency_seconds: float = 0.5,
    prediction_latency_seconds: float = 1.0,
) -> tuple[ServiceLevelObjective, ...]:
    return (
        ServiceLevelObjective(
            "api-availability",
            API_AVAILABILITY,
            SLOTarget(api_availability_target),
            SLOWindow.THIRTY_DAYS,
            minimum_events,
            "At least 99.5% of eligible API requests succeed.",
        ),
        ServiceLevelObjective(
            "prediction-availability",
            PREDICTION_AVAILABILITY,
            SLOTarget(prediction_availability_target),
            SLOWindow.THIRTY_DAYS,
            minimum_events,
            "At least 99.0% of eligible prediction requests succeed.",
        ),
        ServiceLevelObjective(
            "api-latency",
            API_LATENCY,
            SLOTarget(0.95),
            SLOWindow.THIRTY_DAYS,
            minimum_events,
            "At least 95% of eligible API requests complete below 500 ms.",
            metric_kind="latency",
            latency_threshold_seconds=api_latency_seconds,
        ),
        ServiceLevelObjective(
            "prediction-latency",
            PREDICTION_LATENCY,
            SLOTarget(0.95),
            SLOWindow.THIRTY_DAYS,
            minimum_events,
            "At least 95% of prediction requests complete below 1,000 ms.",
            metric_kind="latency",
            latency_threshold_seconds=prediction_latency_seconds,
        ),
        ServiceLevelObjective(
            "job-reliability",
            JOB_RELIABILITY,
            SLOTarget(job_success_target),
            SLOWindow.THIRTY_DAYS,
            minimum_events,
            "At least 99.0% of eligible background jobs succeed.",
        ),
        ServiceLevelObjective(
            "promotion-reliability",
            PROMOTION_RELIABILITY,
            SLOTarget(promotion_success_target),
            SLOWindow.THIRTY_DAYS,
            minimum_events,
            "At least 99.0% of promotion executions succeed.",
        ),
    )
