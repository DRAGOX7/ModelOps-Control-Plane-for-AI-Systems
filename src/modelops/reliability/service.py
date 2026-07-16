"""Application service for read-only reliability and error-budget reporting."""

from __future__ import annotations

from modelops.core.config import Settings
from modelops.reliability.evaluator import evaluate_ratio
from modelops.reliability.models import (
    ErrorBudget,
    ReliabilityStatus,
    ServiceLevelObjective,
    SLOEvaluation,
)
from modelops.reliability.prometheus import PrometheusQueryClient, PrometheusQueryError
from modelops.reliability.slo import default_slos


class ReliabilityService:
    def __init__(
        self,
        settings: Settings,
        *,
        query_client: PrometheusQueryClient | None = None,
    ) -> None:
        self.settings = settings
        self.objectives = default_slos(
            minimum_events=settings.modelops_slo_min_requests,
            api_availability_target=settings.modelops_slo_api_availability_target,
            prediction_availability_target=settings.modelops_slo_prediction_availability_target,
            job_success_target=settings.modelops_slo_job_success_target,
            promotion_success_target=settings.modelops_slo_promotion_success_target,
            api_latency_seconds=settings.modelops_slo_api_latency_p95_seconds,
            prediction_latency_seconds=settings.modelops_slo_prediction_latency_p95_seconds,
        )
        self.query_client = query_client or PrometheusQueryClient(
            settings.modelops_prometheus_url,
            timeout_seconds=settings.modelops_reliability_query_timeout_seconds,
        )

    def list_objectives(self) -> tuple[ServiceLevelObjective, ...]:
        return tuple(sorted(self.objectives, key=lambda item: item.slo_id))

    def get_objective(self, slo_id: str) -> ServiceLevelObjective:
        for objective in self.objectives:
            if objective.slo_id == slo_id:
                return objective
        raise KeyError(slo_id)

    def evaluate(self, objective: ServiceLevelObjective) -> SLOEvaluation:
        try:
            if objective.metric_kind == "latency":
                query_name = (
                    "api_latency_p95"
                    if objective.slo_id == "api-latency"
                    else "prediction_latency_p95"
                )
                result = self.query_client.query(query_name)
                threshold = objective.latency_threshold_seconds
                if result.value is None or threshold is None:
                    return self._insufficient(objective, "No latency samples available.")
                good = objective.target.value if result.value <= threshold else 0.0
                return evaluate_ratio(objective, numerator=good, denominator=1.0)

            query_names = {
                "api-availability": ("api_requests_success", "api_requests_total"),
                "prediction-availability": (
                    "prediction_requests_success",
                    "prediction_requests_total",
                ),
                "job-reliability": ("job_succeeded_total", "job_terminal_total"),
                "promotion-reliability": (
                    "promotion_success_total",
                    "promotion_attempts_total",
                ),
            }
            numerator_name, denominator_name = query_names[objective.slo_id]
            numerator = self.query_client.query(numerator_name).value
            denominator = self.query_client.query(denominator_name).value
            if numerator is None or denominator is None:
                return self._insufficient(objective, "No complete numerator and denominator data.")
            return evaluate_ratio(objective, numerator=numerator, denominator=denominator)
        except (KeyError, PrometheusQueryError) as exc:
            return self._insufficient(objective, str(exc))

    def evaluations(self) -> list[SLOEvaluation]:
        return [self.evaluate(objective) for objective in self.list_objectives()]

    @staticmethod
    def _insufficient(objective: ServiceLevelObjective, reason: str) -> SLOEvaluation:
        return SLOEvaluation(
            slo_id=objective.slo_id,
            sli_id=objective.sli.indicator_id,
            target=objective.target.value,
            window=objective.window,
            numerator=0.0,
            denominator=0.0,
            observed_bad_events=0.0,
            ratio=None,
            status=ReliabilityStatus.INSUFFICIENT_DATA,
            error_budget=ErrorBudget(0.0, 0.0, 0.0, 0.0, 0.0),
            details={"reason": reason},
        )
