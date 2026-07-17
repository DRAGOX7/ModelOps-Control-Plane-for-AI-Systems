import re
from pathlib import Path

SMOKE_CHECK_PATH = Path(__file__).parents[2] / "scripts" / "smoke-check.ps1"


def test_smoke_check_keeps_the_twelve_required_checks() -> None:
    script = SMOKE_CHECK_PATH.read_text(encoding="utf-8")
    checks = re.findall(r'Invoke-SmokeCheck\s+"([^"]+)"', script)

    assert checks[:12] == [
        "Docker daemon",
        "Required Compose containers",
        "API container health",
        "API liveness",
        "API readiness",
        "MLflow reachability",
        "Registered model",
        "Champion alias",
        "Authenticated prediction",
        "Prometheus reachability",
        "Grafana reachability",
        "Audit endpoint",
    ]


def test_smoke_check_uses_bounded_transient_http_retries() -> None:
    script = SMOKE_CHECK_PATH.read_text(encoding="utf-8")

    assert "function Invoke-ModelOpsRequest" in script
    assert "function Wait-ForStartupBarrier" in script
    assert "$HttpAttemptTimeoutSeconds = 15" in script
    assert "$HttpMaxAttempts = 4" in script
    assert "$ReadinessMaxWaitSeconds = 150" in script
    assert "$ReadinessPollSeconds = 5" in script
    assert "$TransientHttpStatuses = @(502, 503, 504)" in script
    assert "Invoke-RestMethod" not in script
    assert "Start-Sleep -Seconds" in script
    assert "if ($failed -gt 0) {\n    exit 1\n}" in script


def test_smoke_check_does_not_retry_auth_or_use_destructive_cleanup() -> None:
    script = SMOKE_CHECK_PATH.read_text(encoding="utf-8")

    transient_statuses = re.search(r"\$TransientHttpStatuses\s*=\s*@\(([^)]*)\)", script)
    assert transient_statuses is not None
    assert not re.search(r"\b401\b|\b403\b|\b404\b", transient_statuses.group(1))
    assert "continue-on-error" not in script.lower()
    assert "docker compose down -v" not in script.lower()
    assert "docker volume rm" not in script.lower()
    assert "Redact-Secrets" in script
    assert not re.search(r"Write-Host\s+\$ApiKey|Write-Host\s+\$AdminApiKey", script)
