"""Pure, deterministic SLO and error-budget calculations."""

from __future__ import annotations

from collections.abc import Sequence

from modelops.reliability.models import (
    ErrorBudget,
    ReliabilityStatus,
    ServiceLevelObjective,
    SLOEvaluation,
    SLOWindow,
)
from modelops.reliability.sli import percentile


def calculate_error_budget(
    *,
    observed_events: float,
    total_events: float,
    target: float,
) -> ErrorBudget:
    allowed = max(0.0, total_events * (1.0 - target))
    remaining = max(0.0, allowed - observed_events)
    consumed = 0.0 if allowed == 0 else min(100.0, observed_events / allowed * 100.0)
    burn_rate = 0.0
    if total_events > 0 and target < 1:
        burn_rate = (observed_events / total_events) / (1.0 - target)
    return ErrorBudget(
        allowed_bad_events=allowed,
        observed_bad_events=observed_events,
        remaining_bad_events=remaining,
        consumed_percentage=consumed,
        burn_rate=burn_rate,
    )


def _status(*, ratio: float, target: float, budget: ErrorBudget) -> ReliabilityStatus:
    if ratio < target:
        return ReliabilityStatus.BREACHED
    if budget.consumed_percentage >= 80.0:
        return ReliabilityStatus.AT_RISK
    return ReliabilityStatus.HEALTHY


def evaluate_ratio(
    objective: ServiceLevelObjective,
    *,
    numerator: float,
    denominator: float,
) -> SLOEvaluation:
    budget = calculate_error_budget(
        observed_events=max(0.0, denominator - numerator),
        total_events=denominator,
        target=objective.target.value,
    )
    if denominator < objective.minimum_events:
        status = ReliabilityStatus.INSUFFICIENT_DATA
        ratio = None
    else:
        ratio = 0.0 if denominator == 0 else numerator / denominator
        status = _status(ratio=ratio, target=objective.target.value, budget=budget)
    return SLOEvaluation(
        slo_id=objective.slo_id,
        sli_id=objective.sli.indicator_id,
        target=objective.target.value,
        window=objective.window,
        numerator=numerator,
        denominator=denominator,
        observed_bad_events=budget.observed_bad_events,
        ratio=ratio,
        status=status,
        error_budget=budget,
    )


def evaluate_latency(
    objective: ServiceLevelObjective,
    *,
    latencies_seconds: Sequence[float],
) -> SLOEvaluation:
    values = [value for value in latencies_seconds if value >= 0]
    threshold = objective.latency_threshold_seconds
    if threshold is None:
        raise ValueError("Latency objectives require a latency threshold.")
    numerator = sum(1 for value in values if value <= threshold)
    denominator = len(values)
    evaluation = evaluate_ratio(objective, numerator=numerator, denominator=denominator)
    return SLOEvaluation(
        slo_id=evaluation.slo_id,
        sli_id=evaluation.sli_id,
        target=evaluation.target,
        window=evaluation.window,
        numerator=evaluation.numerator,
        denominator=evaluation.denominator,
        observed_bad_events=evaluation.observed_bad_events,
        ratio=evaluation.ratio,
        status=evaluation.status,
        error_budget=evaluation.error_budget,
        p50_seconds=percentile(values, 0.50),
        p95_seconds=percentile(values, 0.95),
        p99_seconds=percentile(values, 0.99),
        details={"threshold_seconds": threshold},
    )


def evaluate_burn_rate(
    *,
    bad_events: float,
    total_events: float,
    target: float,
    minimum_events: int,
    window: SLOWindow,
) -> float | None:
    del window
    if total_events < minimum_events:
        return None
    if total_events <= 0 or target >= 1:
        return 0.0
    return (bad_events / total_events) / (1 - target)
