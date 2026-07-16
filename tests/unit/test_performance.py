import json
from pathlib import Path

import pytest

from modelops.performance.config import duration_seconds, load_scenario, validate_load_values
from modelops.performance.orchestration import balanced_urls, cleanup_paths
from modelops.performance.reports import (
    build_summary,
    classify_first_bottleneck,
    extract_k6_metrics,
    redact_text,
)


def test_scenario_validation_and_safe_maximums() -> None:
    profile = load_scenario("baseline", duration="10s", rate=3, max_vus=20)

    assert profile.duration == "10s"
    assert duration_seconds("2m") == 120

    with pytest.raises(ValueError, match="no more than 100"):
        validate_load_values(rate=101, max_vus=20, duration="10s")
    with pytest.raises(ValueError, match="duration"):
        load_scenario("baseline", duration="0s", rate=3, max_vus=20)


def test_invalid_scenario_is_rejected() -> None:
    with pytest.raises(ValueError, match="unsupported performance scenario"):
        load_scenario("unbounded")


def test_k6_metrics_extract_percentiles_and_rates() -> None:
    metrics = extract_k6_metrics(
        {
            "metrics": {
                "http_req_duration": {"values": {"med": 0.02, "p(95)": 0.08, "p(99)": 0.12}},
                "http_reqs": {"values": {"rate": 10, "count": 100}},
                "http_req_failed": {"values": {"rate": 0.01}},
                "checks": {"values": {"rate": 0.99}},
            }
        }
    )

    assert metrics["requests_per_second"] == 10
    assert metrics["successful_requests_per_second"] == pytest.approx(9.9)
    assert metrics["p95_latency_ms"] == 0.08
    assert metrics["request_count"] == 100


def test_k6_metrics_extracts_current_direct_export_shape() -> None:
    metrics = extract_k6_metrics(
        {
            "metrics": {
                "http_req_duration": {"med": 25.0, "p(95)": 36.0, "p(99)": 50.0},
                "http_reqs": {"rate": 5.0, "count": 150},
                "http_req_failed": {"value": 0.0},
                "checks": {"value": 1.0},
            }
        }
    )

    assert metrics["p95_latency_ms"] == 36.0
    assert metrics["error_rate"] == 0.0
    assert metrics["check_rate"] == 1.0
    assert metrics["request_count"] == 150


def test_report_redacts_credentials_and_classifies_first_bottleneck(tmp_path: Path) -> None:
    redaction_value = "temporary-performance-value"
    assert redaction_value not in redact_text(f"API_KEY={redaction_value}", [redaction_value])
    assert "[REDACTED]" in redact_text(f"API_KEY={redaction_value}", [redaction_value])
    assert classify_first_bottleneck({"timeout_rate": 0.1}) == "request timeouts"
    assert classify_first_bottleneck({"error_rate": 0.1}) == "HTTP/application errors"
    assert classify_first_bottleneck({"queue_depth": 2}) == "background-job queue"

    report = build_summary(
        metadata={"scenario": "smoke", "git_commit": "abc123"},
        k6_summary={
            "metrics": {
                "http_req_duration": {"values": {"med": 0.02, "p(95)": 0.04}},
                "http_reqs": {"values": {"rate": 2, "count": 2}},
                "http_req_failed": {"values": {"rate": 0}},
            }
        },
        thresholds={"general_p95_ms": 500, "error_rate": 0.01},
        container_stats=[],
        prometheus_snapshot={"queue_depth": 0},
        cleanup_result="clean",
        secret_values=[redaction_value],
    )

    assert report["pass"] is True
    assert redaction_value not in json.dumps(report)


def test_multi_replica_balancing_is_explicit_and_deterministic() -> None:
    assert balanced_urls("http://a", "http://b", 5) == [
        "http://a",
        "http://b",
        "http://a",
        "http://b",
        "http://a",
    ]
    with pytest.raises(ValueError, match="both replica"):
        balanced_urls("http://a", "", 2)


def test_cleanup_is_scoped_and_keep_environment_is_safe(tmp_path: Path) -> None:
    temporary = tmp_path / "temporary"
    temporary.mkdir()
    marker = temporary / "marker.txt"
    marker.write_text("temporary", encoding="utf-8")

    assert cleanup_paths([marker], allowed_root=tmp_path, keep_environment=True) == []
    assert marker.exists()
    removed = cleanup_paths([marker], allowed_root=tmp_path, keep_environment=False)
    assert removed == [marker.resolve()]
    assert not marker.exists()

    with pytest.raises(ValueError, match="outside"):
        cleanup_paths([Path("C:/unrelated")], allowed_root=tmp_path, keep_environment=False)


def test_performance_fixtures_are_local_and_non_sensitive() -> None:
    for path in Path("performance/data").glob("*.json"):
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload is not None
        assert "password" not in path.read_text(encoding="utf-8").lower()
        assert "secret" not in path.read_text(encoding="utf-8").lower()


def test_performance_workflow_is_manual_bounded_and_cleans_up() -> None:
    workflow = Path(".github/workflows/performance.yml").read_text(encoding="utf-8")

    assert "workflow_dispatch:" in workflow
    assert "timeout-minutes: 45" in workflow
    assert "upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02" in workflow
    assert "docker compose down --remove-orphans" in workflow
    assert "docker compose down -v" not in workflow
