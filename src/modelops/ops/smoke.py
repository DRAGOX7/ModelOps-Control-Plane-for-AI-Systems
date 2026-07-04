"""Helpers for operational smoke-check result rendering."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from modelops.backup.artifacts import BackupVerificationError, verify_backup_manifest


@dataclass(frozen=True)
class SmokeCheckResult:
    """Result for one operational smoke check."""

    name: str
    passed: bool
    message: str = ""


def build_check_plan(*, skip_prediction: bool, backup_path: Path | None) -> list[str]:
    """Return the ordered smoke checks expected for the selected options."""
    checks = [
        "Docker daemon",
        "Required Compose containers",
        "API container health",
        "API liveness",
        "API readiness",
        "MLflow reachability",
        "Registered model",
        "Champion alias",
    ]
    if not skip_prediction:
        checks.append("Authenticated prediction")
    checks.extend(
        [
            "Prometheus reachability",
            "Grafana reachability",
            "Audit endpoint",
        ]
    )
    if backup_path is not None:
        checks.append("Backup manifest")
    return checks


def build_summary(results: list[SmokeCheckResult]) -> dict[str, int | str]:
    """Build a compact summary for smoke-check results."""
    failed = sum(1 for result in results if not result.passed)
    passed = len(results) - failed
    return {
        "overall_status": "PASS" if failed == 0 else "FAIL",
        "passed": passed,
        "failed": failed,
        "total": len(results),
    }


def exit_code_for_results(results: list[SmokeCheckResult]) -> int:
    """Return process exit code for smoke-check results."""
    return 0 if all(result.passed for result in results) else 1


def redact_secrets(value: str, secret_values: list[str] | None = None) -> str:
    """Remove known secret values from human-readable output."""
    redacted = value
    for secret_value in secret_values or []:
        if secret_value:
            redacted = redacted.replace(secret_value, "[REDACTED]")
    return redacted


def render_text(
    results: list[SmokeCheckResult],
    *,
    secret_values: list[str] | None = None,
) -> str:
    """Render human-readable PASS/FAIL output."""
    lines: list[str] = []
    for result in results:
        status = "PASS" if result.passed else "FAIL"
        message = f" - {result.message}" if result.message else ""
        lines.append(redact_secrets(f"{status} {result.name}{message}", secret_values))

    summary = build_summary(results)
    lines.append(
        "SUMMARY "
        f"{summary['overall_status']} "
        f"passed={summary['passed']} "
        f"failed={summary['failed']} "
        f"total={summary['total']}"
    )
    return "\n".join(lines)


def render_json(
    results: list[SmokeCheckResult],
    *,
    secret_values: list[str] | None = None,
) -> str:
    """Render machine-readable smoke-check output."""
    sanitized_results = [
        SmokeCheckResult(
            name=result.name,
            passed=result.passed,
            message=redact_secrets(result.message, secret_values),
        )
        for result in results
    ]
    payload: dict[str, Any] = {
        "summary": build_summary(sanitized_results),
        "checks": [asdict(result) for result in sanitized_results],
    }
    return json.dumps(payload, indent=2)


def verify_optional_backup(backup_path: Path) -> SmokeCheckResult:
    """Verify an optional backup manifest and return a smoke-check result."""
    try:
        manifest = verify_backup_manifest(backup_path)
    except (BackupVerificationError, OSError, json.JSONDecodeError) as exc:
        return SmokeCheckResult(
            name="Backup manifest",
            passed=False,
            message=str(exc),
        )

    return SmokeCheckResult(
        name="Backup manifest",
        passed=True,
        message=f"Verified {len(manifest['files'])} artifact(s).",
    )
