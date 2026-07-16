"""Run bounded local k6 scenarios and write redacted performance evidence."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from modelops.performance.config import PerformanceSettings, load_scenario
from modelops.performance.models import PerformanceScenario
from modelops.performance.reports import build_summary, write_report

ROOT = Path(__file__).resolve().parents[1]
SCENARIO_FILES = {
    PerformanceScenario.SMOKE: "smoke.js",
    PerformanceScenario.BASELINE: "baseline.js",
    PerformanceScenario.LOAD: "load.js",
    PerformanceScenario.STRESS: "stress.js",
    PerformanceScenario.SPIKE: "spike.js",
    PerformanceScenario.SOAK: "soak.js",
    PerformanceScenario.RECOVERY: "recovery.js",
    PerformanceScenario.MULTI_REPLICA: "multi-replica-load.js",
    PerformanceScenario.JOBS: "jobs-load.js",
    PerformanceScenario.AUTH: "auth-load.js",
    PerformanceScenario.MIXED_API: "mixed-api-load.js",
}


def _request_json(
    base_url: str,
    path: str,
    *,
    method: str = "GET",
    api_key: str | None = None,
    body: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any]]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}{path}", data=data, method=method, headers=headers
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            payload = json.loads(exc.read().decode("utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            payload = {}
        return exc.code, payload
    except OSError:
        return 0, {}


def wait_ready(base_url: str, *, timeout_seconds: int = 90) -> None:
    """Wait for the model-serving readiness path without printing credentials."""

    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        status, _ = _request_json(base_url, "/v1/health/ready")
        if status == 200:
            return
        time.sleep(2)
    raise RuntimeError(f"Readiness did not succeed for {base_url} within {timeout_seconds} seconds")


def provision_identity(base_url: str, admin_key: str) -> tuple[str, str, str]:
    """Create an opt-in temporary operator identity and return safe cleanup IDs."""

    suffix = uuid4().hex[:12]
    status, principal = _request_json(
        base_url,
        "/v1/admin/principals",
        method="POST",
        api_key=admin_key,
        body={
            "display_name": f"performance-{suffix}",
            "principal_type": "human",
            "role_id": "operator",
        },
    )
    if status not in {200, 201}:
        raise RuntimeError(f"temporary performance identity creation failed with HTTP {status}")
    principal_id = str(principal["principal_id"])
    status, credential = _request_json(
        base_url,
        f"/v1/admin/principals/{principal_id}/credentials",
        method="POST",
        api_key=admin_key,
        body={"description": "temporary bounded performance credential"},
    )
    if status not in {200, 201}:
        raise RuntimeError(f"temporary performance credential creation failed with HTTP {status}")
    return principal_id, str(credential["credential_id"]), str(credential["plaintext_key"])


def revoke_identity(base_url: str, admin_key: str, principal_id: str, credential_id: str) -> None:
    """Disable the temporary principal and revoke its credential."""

    _request_json(
        base_url,
        f"/v1/admin/credentials/{credential_id}/revoke",
        method="POST",
        api_key=admin_key,
    )
    _request_json(
        base_url,
        f"/v1/admin/principals/{principal_id}",
        method="PATCH",
        api_key=admin_key,
        body={"enabled": False},
    )


def compose_args(topology: str, *, project_name: str | None = None) -> list[str]:
    if topology == "multi-replica":
        return [
            "docker",
            "compose",
            "-p",
            project_name or "modelops-multi-replica",
            "-f",
            "docker-compose.yml",
            "-f",
            "docker-compose.multi-replica.yml",
        ]
    return ["docker", "compose"]


def run_command(
    command: list[str], *, env: dict[str, str] | None = None, quiet: bool = False
) -> int:
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        check=False,
        stdout=subprocess.DEVNULL if quiet else None,
        stderr=subprocess.DEVNULL if quiet else None,
    )
    return result.returncode


def container_stats(compose: list[str]) -> list[dict[str, Any]]:
    result = subprocess.run(
        [*compose, "ps", "-q"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    ids = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if not ids:
        return []
    stats = subprocess.run(
        ["docker", "stats", "--no-stream", "--format", "{{json .}}", *ids],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    output: list[dict[str, Any]] = []
    for line in stats.stdout.splitlines():
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            output.append(value)
    return output


def prometheus_snapshot(base_url: str = "http://localhost:9090") -> dict[str, Any]:
    """Collect a small fixed set of capacity signals, never arbitrary PromQL."""

    queries = {
        "api_up": 'up{job="modelops-api"}',
        "queue_depth": "modelops_jobs_queue_depth",
        "prediction_p95": "modelops:sli_prediction_latency_p95:seconds",
    }
    result: dict[str, Any] = {}
    for name, query in queries.items():
        url = f"{base_url.rstrip('/')}/api/v1/query?query={urllib.parse.quote(query)}"
        try:
            with urllib.request.urlopen(url, timeout=5) as response:
                result[name] = json.loads(response.read().decode("utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            result[name] = None
    return result


def run_k6(profile: Any, settings: PerformanceSettings, report_dir: Path) -> int:
    raw_summary = report_dir / "k6-summary.raw.json"
    env = os.environ.copy()
    env.update(
        {
            "BASE_URL": settings.base_url,
            "SECONDARY_URL": settings.secondary_url,
            "API_KEY": settings.api_key,
            "ADMIN_API_KEY": settings.admin_api_key,
            "DURATION": profile.duration,
            "RATE": str(profile.rate),
            "MAX_VUS": str(profile.max_vus),
            "STRESS_RATE": str(profile.rate),
            "SPIKE_RATE": str(profile.rate),
            "STAGE_DURATION": os.getenv("MODELOPS_LOAD_STAGE_DURATION", "10s"),
        }
    )
    scenario_path = ROOT / "performance" / "scenarios" / SCENARIO_FILES[profile.scenario]
    host_k6 = shutil.which("k6")
    if host_k6:
        command = [host_k6, "run", "--summary-export", str(raw_summary), str(scenario_path)]
    else:
        relative_summary = raw_summary.relative_to(ROOT).as_posix()
        container_base = settings.base_url.replace("localhost", "host.docker.internal")
        container_secondary = settings.secondary_url.replace("localhost", "host.docker.internal")
        command = [
            "docker",
            "run",
            "--rm",
            "--add-host",
            "host.docker.internal:host-gateway",
            "-v",
            f"{ROOT.resolve()}:/work",
            "-e",
            f"BASE_URL={container_base}",
            "-e",
            f"SECONDARY_URL={container_secondary}",
            "-e",
            f"API_KEY={settings.api_key}",
            "-e",
            f"ADMIN_API_KEY={settings.admin_api_key}",
            "-e",
            f"DURATION={profile.duration}",
            "-e",
            f"RATE={profile.rate}",
            "-e",
            f"MAX_VUS={profile.max_vus}",
            "-e",
            f"STRESS_RATE={profile.rate}",
            "-e",
            f"SPIKE_RATE={profile.rate}",
            "-e",
            f"STAGE_DURATION={os.getenv('MODELOPS_LOAD_STAGE_DURATION', '10s')}",
            "grafana/k6:latest",
            "run",
            "--summary-export",
            f"/work/{relative_summary}",
            f"/work/performance/scenarios/{SCENARIO_FILES[profile.scenario]}",
        ]
    return run_command(command, env=env)


def run_one(
    scenario: str,
    *,
    duration: str | None,
    rate: int | None,
    max_vus: int | None,
    keep_stack: bool,
    provision_identities: bool,
) -> tuple[int, Path]:
    profile = load_scenario(scenario, duration=duration, rate=rate, max_vus=max_vus)
    selected = PerformanceScenario(scenario)
    api_key = os.getenv("MODELOPS_LOAD_API_KEY", os.getenv("MODELOPS_API_KEY", "change-me-api-key"))
    admin_key = os.getenv(
        "MODELOPS_LOAD_ADMIN_API_KEY", os.getenv("MODELOPS_ADMIN_API_KEY", "change-me-admin-key")
    )
    settings = PerformanceSettings(
        base_url=os.getenv("MODELOPS_LOAD_BASE_URL", "http://localhost:8000"),
        secondary_url=os.getenv("MODELOPS_LOAD_SECONDARY_URL", "http://localhost:8001"),
        duration=profile.duration,
        rate=profile.rate,
        max_vus=profile.max_vus,
        api_key=api_key,
        admin_api_key=admin_key,
        report_dir=Path(os.getenv("MODELOPS_LOAD_REPORT_DIR", str(ROOT / "reports/performance"))),
        scenario=selected,
    )
    settings.validate()
    report_dir = settings.report_dir / (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + f"-{selected.value}"
    )
    report_dir.mkdir(parents=True, exist_ok=True)
    project_name = (
        f"modelops-performance-{uuid4().hex[:8]}" if profile.topology == "multi-replica" else None
    )
    compose = compose_args(profile.topology, project_name=project_name)
    compose_env = os.environ.copy()
    compose_env["MODELOPS_RATE_LIMIT_ENABLED"] = "true"
    request_multiplier = 600 if selected == PerformanceScenario.JOBS else 120
    compose_env["MODELOPS_RATE_LIMIT_REQUESTS"] = str(max(60, profile.rate * request_multiplier))
    compose_env["MODELOPS_RATE_LIMIT_WINDOW_SECONDS"] = "60"
    if project_name is not None:
        compose_env["MODELOPS_MULTI_CONTAINER_PREFIX"] = project_name
        compose_env["MODELOPS_MULTI_VOLUME_PREFIX"] = project_name.replace("-", "_")
        compose_env["MODELOPS_MULTI_NETWORK_NAME"] = f"{project_name}_default"
    temporary_identity: tuple[str, str, str] | None = None
    k6_exit = 1
    k6_summary: dict[str, Any] = {}
    cleanup_result = "Compose resources retained (--keep-stack)."
    try:
        if run_command([*compose, "config"], env=compose_env, quiet=True) != 0:
            raise RuntimeError("Docker Compose configuration is invalid")
        if profile.topology == "multi-replica":
            if (
                run_command([*compose, "up", "-d", "postgres", "minio", "mlflow"], env=compose_env)
                != 0
            ):
                raise RuntimeError("multi-replica dependencies failed to start")
            if run_command([*compose, "run", "--rm", "trainer"], env=compose_env) != 0:
                raise RuntimeError("isolated multi-replica model bootstrap failed")
            targets = ["api-a", "api-b"]
        else:
            targets = ["api", "prometheus", "grafana"]
        if run_command([*compose, "up", "-d", *targets], env=compose_env) != 0:
            raise RuntimeError("selected Docker topology failed to start")
        wait_ready(settings.base_url)
        if profile.topology == "multi-replica":
            wait_ready(settings.secondary_url)
        if provision_identities:
            temporary_identity = provision_identity(settings.base_url, settings.admin_api_key)
            settings = PerformanceSettings(
                **{**settings.__dict__, "api_key": temporary_identity[2]}
            )
        k6_exit = run_k6(profile, settings, report_dir)
        raw_summary = report_dir / "k6-summary.raw.json"
        if raw_summary.exists():
            k6_summary = json.loads(raw_summary.read_text(encoding="utf-8"))
    finally:
        if temporary_identity is not None:
            revoke_identity(
                settings.base_url,
                settings.admin_api_key,
                temporary_identity[0],
                temporary_identity[1],
            )
        stats = container_stats(compose)
        snapshot = prometheus_snapshot()
        if not keep_stack:
            down_args = ["down", "--remove-orphans"]
            if profile.topology == "multi-replica":
                down_args.insert(1, "--volumes")
            down_exit = run_command([*compose, *down_args], env=compose_env)
            cleanup_result = (
                "Isolated Compose resources stopped and temporary volumes deleted."
                if profile.topology == "multi-replica"
                else "Compose resources stopped without deleting volumes."
            )
            if down_exit != 0:
                cleanup_result += " Compose cleanup returned a non-zero status."
        report = build_summary(
            metadata={
                "environment": os.getenv("MODELOPS_ENVIRONMENT", "local"),
                "git_commit": _git_commit(),
                "scenario": selected.value,
                "topology": profile.topology,
                "duration": profile.duration,
                "traffic_profile": profile.traffic_profile,
                "endpoints": list(profile.endpoints),
                "dataset": profile.dataset,
            },
            k6_summary=k6_summary,
            thresholds=profile.thresholds.__dict__,
            container_stats=stats,
            prometheus_snapshot=snapshot,
            cleanup_result=cleanup_result,
            secret_values=(settings.api_key, settings.admin_api_key),
        )
        report["pass"] = bool(report["pass"]) and k6_exit == 0
        write_report(report_dir, report, k6_summary=k6_summary)
    return (0 if k6_exit == 0 and report["pass"] else 1), report_dir


def _git_commit() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    return result.stdout.strip() if result.returncode == 0 else "working-tree"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scenario", choices=[item.value for item in PerformanceScenario], default="smoke"
    )
    parser.add_argument(
        "--all-safe",
        action="store_true",
        help="run bounded smoke, baseline, load, spike, and multi-replica scenarios",
    )
    parser.add_argument("--duration")
    parser.add_argument("--rate", type=int)
    parser.add_argument("--max-vus", type=int)
    parser.add_argument("--keep-stack", action="store_true")
    parser.add_argument("--provision-identities", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    scenarios = (
        ["smoke", "baseline", "load", "spike", "multi-replica"]
        if args.all_safe
        else [args.scenario]
    )
    exits: list[int] = []
    for scenario in scenarios:
        print(f"Running bounded performance scenario: {scenario}")
        exit_code, report_dir = run_one(
            scenario,
            duration=args.duration,
            rate=args.rate,
            max_vus=args.max_vus,
            keep_stack=args.keep_stack,
            provision_identities=args.provision_identities,
        )
        print(f"Performance report written to {report_dir}")
        exits.append(exit_code)
    return 0 if all(code == 0 for code in exits) else 1


if __name__ == "__main__":
    raise SystemExit(main())
