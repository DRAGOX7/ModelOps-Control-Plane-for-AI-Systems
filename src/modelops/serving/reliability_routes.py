"""Read-only SLO and error-budget API routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel

from modelops.reliability.models import ServiceLevelObjective
from modelops.security.permissions import Permission
from modelops.serving.auth import require_permission
from modelops.serving.errors import reliability_slo_not_found_error
from modelops.serving.reliability_composition import get_reliability_service

router = APIRouter(prefix="/v1/reliability")
ReliabilityReadDependency = Depends(require_permission(Permission.RELIABILITY_READ))


class ReliabilityEvaluationResponse(BaseModel):
    numerator: float
    denominator: float
    observed_bad_events: float
    ratio: float | None
    status: str
    allowed_bad_events: float
    remaining_bad_events: float
    consumed_percentage: float
    burn_rate: float
    p50_seconds: float | None = None
    p95_seconds: float | None = None
    p99_seconds: float | None = None
    details: dict[str, Any] = {}


class ReliabilitySLOResponse(BaseModel):
    slo_id: str
    sli_id: str
    name: str
    description: str
    target: float
    window: str
    minimum_events: int
    event_population: str
    exclusions: list[str]
    metric_kind: str
    latency_threshold_seconds: float | None
    evaluation: ReliabilityEvaluationResponse


class ReliabilitySLOListResponse(BaseModel):
    slos: list[ReliabilitySLOResponse]


class ReliabilityErrorBudgetResponse(BaseModel):
    slo_id: str
    window: str
    target: float
    status: str
    allowed_bad_events: float
    observed_bad_events: float
    remaining_bad_events: float
    consumed_percentage: float
    burn_rate: float
    insufficient_data: bool


class ReliabilityErrorBudgetListResponse(BaseModel):
    budgets: list[ReliabilityErrorBudgetResponse]


def _response(objective: ServiceLevelObjective) -> ReliabilitySLOResponse:
    evaluation = get_reliability_service().evaluate(objective)
    return ReliabilitySLOResponse(
        slo_id=objective.slo_id,
        sli_id=objective.sli.indicator_id,
        name=objective.sli.name,
        description=objective.description,
        target=objective.target.value,
        window=objective.window.value,
        minimum_events=objective.minimum_events,
        event_population=objective.sli.event_population,
        exclusions=list(objective.sli.exclusions),
        metric_kind=objective.metric_kind,
        latency_threshold_seconds=objective.latency_threshold_seconds,
        evaluation=ReliabilityEvaluationResponse(
            numerator=evaluation.numerator,
            denominator=evaluation.denominator,
            observed_bad_events=evaluation.observed_bad_events,
            ratio=evaluation.ratio,
            status=evaluation.status.value,
            allowed_bad_events=evaluation.error_budget.allowed_bad_events,
            remaining_bad_events=evaluation.error_budget.remaining_bad_events,
            consumed_percentage=evaluation.error_budget.consumed_percentage,
            burn_rate=evaluation.error_budget.burn_rate,
            p50_seconds=evaluation.p50_seconds,
            p95_seconds=evaluation.p95_seconds,
            p99_seconds=evaluation.p99_seconds,
            details=evaluation.details,
        ),
    )


@router.get(
    "/slos",
    response_model=ReliabilitySLOListResponse,
    dependencies=[ReliabilityReadDependency],
)
def list_slos() -> ReliabilitySLOListResponse:
    service = get_reliability_service()
    return ReliabilitySLOListResponse(slos=[_response(item) for item in service.list_objectives()])


@router.get(
    "/slos/{slo_id}",
    response_model=ReliabilitySLOResponse,
    dependencies=[ReliabilityReadDependency],
)
def get_slo(slo_id: str = Path(min_length=1, max_length=100)) -> ReliabilitySLOResponse:
    try:
        objective = get_reliability_service().get_objective(slo_id)
    except KeyError as exc:
        raise reliability_slo_not_found_error(slo_id) from exc
    return _response(objective)


@router.get(
    "/error-budgets",
    response_model=ReliabilityErrorBudgetListResponse,
    dependencies=[ReliabilityReadDependency],
)
def list_error_budgets() -> ReliabilityErrorBudgetListResponse:
    service = get_reliability_service()
    budgets = []
    for objective in service.list_objectives():
        evaluation = service.evaluate(objective)
        budgets.append(
            ReliabilityErrorBudgetResponse(
                slo_id=objective.slo_id,
                window=objective.window.value,
                target=objective.target.value,
                status=evaluation.status.value,
                allowed_bad_events=evaluation.error_budget.allowed_bad_events,
                observed_bad_events=evaluation.error_budget.observed_bad_events,
                remaining_bad_events=evaluation.error_budget.remaining_bad_events,
                consumed_percentage=evaluation.error_budget.consumed_percentage,
                burn_rate=evaluation.error_budget.burn_rate,
                insufficient_data=evaluation.status.value == "insufficient_data",
            )
        )
    return ReliabilityErrorBudgetListResponse(budgets=budgets)
