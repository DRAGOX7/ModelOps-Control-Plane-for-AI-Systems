from __future__ import annotations

import pytest

from modelops.reliability.evaluator import (
    calculate_error_budget,
    evaluate_burn_rate,
    evaluate_latency,
    evaluate_ratio,
)
from modelops.reliability.models import ReliabilityStatus, SLOWindow
from modelops.reliability.prometheus import ALLOWED_QUERIES, PrometheusQueryClient
from modelops.reliability.sli import is_eligible_request, percentile
from modelops.reliability.slo import default_slos


def test_availability_exclusions_and_success_classification() -> None:
    assert not is_eligible_request("/v1/health/ready", 503)
    assert not is_eligible_request("/v1/predictions", 422)
    assert not is_eligible_request("/v1/predictions", 429)
    assert is_eligible_request("/v1/predictions", 500)


def test_ratio_evaluation_is_deterministic_and_reports_budget() -> None:
    objective = default_slos(minimum_events=10)[0]

    evaluation = evaluate_ratio(objective, numerator=99, denominator=100)

    assert evaluation.status == ReliabilityStatus.BREACHED
    assert evaluation.numerator == 99
    assert evaluation.denominator == 100
    assert evaluation.error_budget.observed_bad_events == 1
    assert evaluation.error_budget.allowed_bad_events == pytest.approx(0.5)


def test_insufficient_data_is_explicit() -> None:
    objective = default_slos(minimum_events=20)[0]

    evaluation = evaluate_ratio(objective, numerator=1, denominator=1)

    assert evaluation.status == ReliabilityStatus.INSUFFICIENT_DATA
    assert evaluation.ratio is None


def test_latency_evaluation_reports_percentiles() -> None:
    objective = default_slos(minimum_events=3)[2]

    evaluation = evaluate_latency(objective, latencies_seconds=[0.1, 0.2, 0.6])

    assert evaluation.status == ReliabilityStatus.BREACHED
    assert evaluation.p50_seconds == 0.2
    assert evaluation.p95_seconds is not None
    assert evaluation.details["threshold_seconds"] == 0.5


def test_error_budget_and_burn_rate_have_minimum_traffic_guard() -> None:
    budget = calculate_error_budget(observed_events=1, total_events=100, target=0.99)

    assert budget.allowed_bad_events == pytest.approx(1.0)
    assert (
        evaluate_burn_rate(
            bad_events=1,
            total_events=10,
            target=0.99,
            minimum_events=20,
            window=SLOWindow.ONE_HOUR,
        )
        is None
    )


def test_percentile_is_stable() -> None:
    assert percentile([3.0, 1.0, 2.0], 0.5) == 2.0
    assert percentile([], 0.95) is None


def test_prometheus_client_allows_only_named_queries() -> None:
    client = PrometheusQueryClient("http://prometheus:9090")

    assert "api_requests_total" in ALLOWED_QUERIES
    try:
        client.query("sum(up)")
    except RuntimeError as exc:
        assert "allowlisted" in str(exc)
    else:
        raise AssertionError("arbitrary PromQL was accepted")
