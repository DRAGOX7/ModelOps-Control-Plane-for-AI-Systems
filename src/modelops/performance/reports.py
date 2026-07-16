"""Deterministic, redacted report helpers for k6 results."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, cast

_SECRET_PATTERN = re.compile(r"(?i)(api[_-]?key|password|secret|token)=([^\s,]+)")


def redact_text(value: str, secret_values: Iterable[str] = ()) -> str:
    """Redact supplied secrets and common key/value secret fields."""

    rendered = value
    for secret in secret_values:
        if secret:
            rendered = rendered.replace(secret, "[REDACTED]")
    return _SECRET_PATTERN.sub(r"\1=[REDACTED]", rendered)


def percentile(values: Iterable[float], quantile: float) -> float | None:
    """Return a deterministic nearest-rank percentile for unit-testable data."""

    ordered = sorted(float(value) for value in values)
    if not ordered:
        return None
    if not 0 <= quantile <= 1:
        raise ValueError("quantile must be between zero and one")
    index = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * quantile))))
    return ordered[index]


def extract_k6_metrics(summary: Mapping[str, Any]) -> dict[str, float | int | None]:
    """Extract stable capacity fields from a k6 summary-export document."""

    metrics = summary.get("metrics", {})

    def values(name: str) -> Mapping[str, Any]:
        metric = metrics.get(name, {})
        if not isinstance(metric, Mapping):
            return {}
        nested = metric.get("values")
        if isinstance(nested, Mapping):
            return nested
        return metric

    duration = values("http_req_duration")
    request_metrics = values("http_reqs")
    failed = values("http_req_failed")
    checks = values("checks")
    request_rate = float(request_metrics.get("rate", 0.0) or 0.0)
    error_rate = _number(failed.get("rate"))
    if error_rate is None and "value" in failed:
        error_rate = _number(failed.get("value"))
    if error_rate is None:
        error_rate = 0.0
    check_rate = _number(checks.get("rate"))
    if check_rate is None and "value" in checks:
        check_rate = _number(checks.get("value"))
    return {
        "requests_per_second": request_rate,
        "successful_requests_per_second": request_rate * (1.0 - error_rate),
        "p50_latency_ms": _milliseconds(duration.get("med")),
        "p95_latency_ms": _milliseconds(duration.get("p(95)")),
        "p99_latency_ms": _milliseconds(duration.get("p(99)")),
        "error_rate": error_rate,
        "timeout_rate": None,
        "check_rate": check_rate,
        "request_count": int(request_metrics.get("count", 0) or 0),
    }


def _milliseconds(value: Any) -> float | None:
    return _number(value)


def _number(value: Any) -> float | None:
    if isinstance(value, (int, float, str)):
        return float(value)
    return None


def _prometheus_value(payload: Any) -> float | None:
    if isinstance(payload, (int, float, str)):
        return float(payload)
    if not isinstance(payload, Mapping):
        return None
    data = payload.get("data")
    if not isinstance(data, Mapping):
        return None
    results = data.get("result")
    if not isinstance(results, list) or not results:
        return None
    first = results[0]
    if not isinstance(first, Mapping):
        return None
    value = first.get("value")
    if not isinstance(value, list) or len(value) < 2:
        return None
    return _number(value[1])


def classify_first_bottleneck(
    metrics: Mapping[str, Any], *, container_stats: Iterable[Mapping[str, Any]] = ()
) -> str:
    """Use conservative evidence-based heuristics for the first visible limit."""

    if float(metrics.get("timeout_rate", 0.0) or 0.0) > 0:
        return "request timeouts"
    if float(metrics.get("error_rate", 0.0) or 0.0) >= 0.01:
        return "HTTP/application errors"
    if float(metrics.get("queue_depth", 0.0) or 0.0) > 0:
        return "background-job queue"
    for sample in container_stats:
        cpu = str(sample.get("CPUPerc", "0")).rstrip("%").strip()
        try:
            if float(cpu) >= 90:
                return "container CPU"
        except ValueError:
            continue
    return "no bottleneck identified by automatic heuristic"


def build_summary(
    *,
    metadata: Mapping[str, Any],
    k6_summary: Mapping[str, Any],
    thresholds: Mapping[str, Any],
    container_stats: list[Mapping[str, Any]],
    prometheus_snapshot: Mapping[str, Any],
    cleanup_result: str,
    secret_values: Iterable[str] = (),
) -> dict[str, Any]:
    """Build the machine-readable report envelope."""

    metrics = extract_k6_metrics(k6_summary)
    metrics = dict(metrics)
    metrics["queue_depth"] = _prometheus_value(prometheus_snapshot.get("queue_depth"))
    p95 = metrics.get("p95_latency_ms")
    threshold_p95 = float(thresholds.get("general_p95_ms", 500.0))
    passed = float(metrics.get("error_rate", 0.0) or 0.0) < float(
        thresholds.get("error_rate", 0.01)
    ) and (p95 is None or float(p95) < threshold_p95)
    report = {
        "environment": redact_text(str(metadata.get("environment", "local")), secret_values),
        "git_commit": redact_text(str(metadata.get("git_commit", "unknown")), secret_values),
        "scenario": metadata.get("scenario"),
        "topology": metadata.get("topology", "single"),
        "duration": metadata.get("duration"),
        "traffic_profile": metadata.get("traffic_profile"),
        "endpoints": metadata.get("endpoints", []),
        "dataset": metadata.get("dataset"),
        "thresholds": dict(thresholds),
        "pass": passed,
        "metrics": metrics,
        "first_bottleneck": classify_first_bottleneck(metrics, container_stats=container_stats),
        "container_stats": container_stats,
        "prometheus_snapshot": prometheus_snapshot,
        "cleanup_result": cleanup_result,
        "limitations": [
            "This is a local benchmark on the tested Docker Desktop host.",
            "It is not a production capacity or SLA guarantee.",
            "Process-local rate limiting and local observability retention affect interpretation.",
        ],
    }
    return cast(dict[str, Any], json.loads(redact_text(json.dumps(report), secret_values)))


def write_report(
    report_dir: Path, report: Mapping[str, Any], *, k6_summary: Mapping[str, Any]
) -> None:
    """Write stable JSON and Markdown artifacts."""

    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "summary.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (report_dir / "k6-summary.json").write_text(
        json.dumps(k6_summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (report_dir / "container-stats.json").write_text(
        json.dumps(report.get("container_stats", []), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (report_dir / "prometheus-snapshot.json").write_text(
        json.dumps(report.get("prometheus_snapshot", {}), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (report_dir / "report.md").write_text(render_markdown(report), encoding="utf-8")


def render_markdown(report: Mapping[str, Any]) -> str:
    """Render a concise human-readable performance report."""

    metrics = report.get("metrics", {})
    status = "PASS" if report.get("pass") else "FAIL"
    return "\n".join(
        [
            f"# ModelOps Performance Report: {report.get('scenario')}",
            "",
            f"- Result: **{status}**",
            f"- Environment: `{report.get('environment')}`",
            f"- Git commit: `{report.get('git_commit')}`",
            f"- Topology: `{report.get('topology')}`",
            f"- Duration: `{report.get('duration')}`",
            f"- Traffic: {report.get('traffic_profile')}",
            "",
            "## Capacity",
            "",
            f"- Requests/s: `{metrics.get('requests_per_second')}`",
            f"- Successful requests/s: `{metrics.get('successful_requests_per_second')}`",
            f"- p50 latency (ms): `{metrics.get('p50_latency_ms')}`",
            f"- p95 latency (ms): `{metrics.get('p95_latency_ms')}`",
            f"- p99 latency (ms): `{metrics.get('p99_latency_ms')}`",
            f"- Error rate: `{metrics.get('error_rate')}`",
            f"- First visible bottleneck: `{report.get('first_bottleneck')}`",
            "",
            "## Interpretation",
            "",
            "This result describes only the tested local Docker environment. "
            "It is not a production performance guarantee.",
            "",
            f"Cleanup: {report.get('cleanup_result')}",
            "",
        ]
    )
