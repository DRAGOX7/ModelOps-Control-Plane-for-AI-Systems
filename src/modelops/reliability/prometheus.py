"""Allowlisted, bounded Prometheus query access for reliability reporting."""

from __future__ import annotations

import json
from dataclasses import dataclass
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class PrometheusQueryError(RuntimeError):
    """Raised when Prometheus cannot return a valid allowlisted result."""


ALLOWED_QUERIES: dict[str, str] = {
    "api_requests_total": "sum(increase(modelops_http_requests_total[30d]))",
    "api_requests_success": 'sum(increase(modelops_http_requests_total{status_class="2xx"}[30d]))',
    "prediction_requests_total": "sum(increase(modelops_prediction_requests_total[30d]))",
    "prediction_requests_success": (
        'sum(increase(modelops_prediction_requests_total{status="success"}[30d]))'
    ),
    "job_terminal_total": (
        'sum(increase(modelops_jobs_state_total{status=~"succeeded|failed"}[30d]))'
    ),
    "job_succeeded_total": 'sum(increase(modelops_jobs_state_total{status="succeeded"}[30d]))',
    "promotion_attempts_total": "sum(increase(modelops_promotion_executions_total[30d]))",
    "promotion_success_total": (
        'sum(increase(modelops_promotion_executions_total{execution_status="succeeded"}[30d]))'
    ),
    "api_latency_p95": (
        "histogram_quantile(0.95, sum by (le) "
        "(rate(modelops_http_request_duration_seconds_bucket[5m])))"
    ),
    "prediction_latency_p95": (
        "histogram_quantile(0.95, sum by (le) "
        "(rate(modelops_prediction_latency_seconds_bucket[5m])))"
    ),
}


@dataclass(frozen=True)
class PrometheusValue:
    value: float | None
    available: bool


class PrometheusQueryClient:
    def __init__(self, base_url: str, *, timeout_seconds: float = 5.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def query(self, query_name: str) -> PrometheusValue:
        query = ALLOWED_QUERIES.get(query_name)
        if query is None:
            raise PrometheusQueryError("Prometheus query is not allowlisted.")
        request = Request(
            f"{self.base_url}/api/v1/query?{urlencode({'query': query})}",
            headers={"Accept": "application/json"},
        )
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:  # nosec B310
                payload = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            raise PrometheusQueryError("Prometheus query was unavailable.") from exc
        if payload.get("status") != "success":
            raise PrometheusQueryError("Prometheus returned an unsuccessful query response.")
        result = payload.get("data", {}).get("result", [])
        if not result:
            return PrometheusValue(value=None, available=True)
        raw_value = result[0].get("value")
        if not isinstance(raw_value, list) or len(raw_value) < 2:
            raise PrometheusQueryError("Prometheus returned an invalid result shape.")
        try:
            return PrometheusValue(value=float(raw_value[1]), available=True)
        except (TypeError, ValueError) as exc:
            raise PrometheusQueryError("Prometheus returned a non-numeric result.") from exc
