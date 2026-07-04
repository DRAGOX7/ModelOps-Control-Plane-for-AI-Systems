import json
from pathlib import Path

from modelops.backup.artifacts import create_backup_manifest
from modelops.ops.smoke import (
    SmokeCheckResult,
    build_check_plan,
    build_summary,
    exit_code_for_results,
    render_json,
    render_text,
    verify_optional_backup,
)


def test_success_summary_returns_zero_exit_code() -> None:
    results = [
        SmokeCheckResult(name="Docker daemon", passed=True),
        SmokeCheckResult(name="API readiness", passed=True),
    ]

    summary = build_summary(results)

    assert summary["overall_status"] == "PASS"
    assert summary["passed"] == 2
    assert summary["failed"] == 0
    assert exit_code_for_results(results) == 0
    assert "PASS Docker daemon" in render_text(results)


def test_failed_check_returns_nonzero_exit_code() -> None:
    results = [
        SmokeCheckResult(name="Docker daemon", passed=True),
        SmokeCheckResult(name="API readiness", passed=False, message="not ready"),
    ]

    summary = build_summary(results)

    assert summary["overall_status"] == "FAIL"
    assert summary["failed"] == 1
    assert exit_code_for_results(results) == 1
    assert "FAIL API readiness - not ready" in render_text(results)


def test_smoke_output_redacts_secrets() -> None:
    results = [
        SmokeCheckResult(
            name="Prediction",
            passed=False,
            message="request failed for change-me-api-key and change-me-admin-key",
        )
    ]

    rendered = render_text(
        results,
        secret_values=["change-me-api-key", "change-me-admin-key"],
    )

    assert "change-me-api-key" not in rendered
    assert "change-me-admin-key" not in rendered
    assert "[REDACTED]" in rendered


def test_optional_backup_verification_passes_for_valid_manifest(tmp_path: Path) -> None:
    backup_dir = tmp_path / "backup"
    backup_dir.mkdir()
    artifact = backup_dir / "postgres" / "mlflow-postgres.dump"
    artifact.parent.mkdir()
    artifact.write_text("dump", encoding="utf-8")
    manifest = create_backup_manifest(
        backup_dir=backup_dir,
        artifact_paths=[artifact],
        timestamp_utc="2026-07-04T12:00:00Z",
    )
    (backup_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    result = verify_optional_backup(backup_dir)

    assert result.passed is True
    assert "1 artifact" in result.message


def test_skip_prediction_removes_prediction_check_from_plan() -> None:
    names = build_check_plan(skip_prediction=True, backup_path=None)

    assert "Authenticated prediction" not in names
    assert "API readiness" in names


def test_json_output_is_valid() -> None:
    results = [SmokeCheckResult(name="Docker daemon", passed=True)]

    payload = json.loads(render_json(results))

    assert payload["summary"]["overall_status"] == "PASS"
    assert payload["checks"][0]["name"] == "Docker daemon"
