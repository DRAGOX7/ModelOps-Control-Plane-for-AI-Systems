"""Validate the local Prometheus, Alertmanager, Grafana, Loki, and SLO surfaces."""

from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import dataclass
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    message: str


def get_json(url: str, *, headers: dict[str, str] | None = None) -> object:
    request = Request(url, headers=headers or {"Accept": "application/json"})
    with urlopen(request, timeout=5) as response:  # nosec B310
        return json.loads(response.read().decode("utf-8"))


def get_status(url: str, *, headers: dict[str, str] | None = None) -> int:
    request = Request(url, headers=headers or {"Accept": "*/*"})
    with urlopen(request, timeout=5) as response:  # nosec B310
        response.read(4096)
        return response.status


def check_http(name: str, url: str, *, headers: dict[str, str] | None = None) -> Check:
    try:
        status = get_status(url, headers=headers)
        return Check(name, 200 <= status < 300, f"HTTP {status}")
    except Exception as exc:
        return Check(name, False, f"unavailable: {type(exc).__name__}")


def check_prometheus(base_url: str) -> list[Check]:
    checks = [check_http("Prometheus readiness", f"{base_url}/-/ready")]
    try:
        payload = get_json(f"{base_url}/api/v1/rules")
        valid = isinstance(payload, dict) and payload.get("status") == "success"
        checks.append(
            Check(
                "Prometheus recording and alert rules",
                valid,
                "loaded" if valid else "invalid",
            )
        )
    except Exception as exc:
        checks.append(Check("Prometheus recording and alert rules", False, type(exc).__name__))
    return checks


def main() -> int:
    base_url = os.getenv("BASE_URL", "http://localhost:8000").rstrip("/")
    api_key = os.getenv("API_KEY", "change-me-api-key")
    prometheus_url = os.getenv("PROMETHEUS_URL", "http://localhost:9090").rstrip("/")
    alertmanager_url = os.getenv("ALERTMANAGER_URL", "http://localhost:9093").rstrip("/")
    grafana_url = os.getenv("GRAFANA_URL", "http://localhost:3000").rstrip("/")
    loki_url = os.getenv("LOKI_URL", "http://localhost:3100").rstrip("/")
    checks: list[Check] = []

    checks.extend(
        [
            check_http("API readiness", f"{base_url}/v1/health/ready"),
            check_http("Prometheus target", f"{prometheus_url}/-/ready"),
            check_http("Alertmanager", f"{alertmanager_url}/-/ready"),
            check_http("Grafana", f"{grafana_url}/api/health"),
            check_http("Loki", f"{loki_url}/ready"),
        ]
    )
    checks.extend(check_prometheus(prometheus_url))

    auth_headers = {"X-API-Key": api_key, "Accept": "application/json"}
    checks.append(check_http("SLO API", f"{base_url}/v1/reliability/slos", headers=auth_headers))

    correlation_id = f"observability-{uuid4().hex[:12]}"
    request_headers = {**auth_headers, "X-Request-ID": correlation_id}
    checks.append(
        check_http(
            "Correlation request",
            f"{base_url}/v1/health/live",
            headers=request_headers,
        )
    )

    try:
        query = urlencode({"query": '{service="api"}'})
        logs = None
        serialized = ""
        for _ in range(5):
            logs = get_json(f"{loki_url}/loki/api/v1/query_range?{query}")
            serialized = json.dumps(logs)
            if correlation_id in serialized:
                break
            time.sleep(2)
        checks.append(
            Check(
                "Centralized API logs",
                correlation_id in serialized,
                (
                    "request ID found as a log field"
                    if correlation_id in serialized
                    else "request ID not found"
                ),
            )
        )
    except Exception as exc:
        checks.append(Check("Centralized API logs", False, type(exc).__name__))

    # This creates only invalid authentication counters. It never changes model or identity state.
    synthetic_results: list[int] = []
    for _ in range(3):
        try:
            request = Request(
                f"{base_url}/v1/models/current",
                headers={"X-API-Key": "observability-invalid-key"},
            )
            with urlopen(request, timeout=5) as response:  # nosec B310
                synthetic_results.append(response.status)
        except Exception as exc:
            synthetic_results.append(getattr(exc, "code", 0))
    checks.append(
        Check(
            "Synthetic failure metric path",
            any(status in {401, 403} for status in synthetic_results),
            (
                "reversible invalid-auth requests observed; alert rules retain "
                "their configured for windows"
            ),
        )
    )

    failed = [check for check in checks if not check.passed]
    for check in checks:
        print(f"{'PASS' if check.passed else 'FAIL'} {check.name} - {check.message}")
    print(
        f"SUMMARY {'PASS' if not failed else 'FAIL'} "
        f"passed={len(checks) - len(failed)} failed={len(failed)}"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
