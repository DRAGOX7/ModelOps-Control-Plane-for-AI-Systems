import json
from pathlib import Path

import pytest

from modelops.backup.artifacts import (
    BackupVerificationError,
    assert_restore_allowed,
    create_backup_manifest,
    ensure_no_secret_values,
    verify_backup_manifest,
)


def test_create_backup_manifest_records_sizes_and_sha256(tmp_path: Path) -> None:
    backup_dir = tmp_path / "backup"
    backup_dir.mkdir()
    db_dump = backup_dir / "postgres" / "mlflow-postgres.dump"
    db_dump.parent.mkdir()
    db_dump.write_text("database backup", encoding="utf-8")

    manifest = create_backup_manifest(
        backup_dir=backup_dir,
        artifact_paths=[db_dump],
        timestamp_utc="2026-07-04T12:00:00Z",
    )

    assert manifest["timestamp_utc"] == "2026-07-04T12:00:00Z"
    assert manifest["files"][0]["path"] == "postgres/mlflow-postgres.dump"
    assert manifest["files"][0]["size_bytes"] == len("database backup")
    assert len(manifest["files"][0]["sha256"]) == 64


def test_verify_backup_manifest_accepts_valid_checksums(tmp_path: Path) -> None:
    backup_dir = tmp_path / "backup"
    backup_dir.mkdir()
    artifact = backup_dir / "reports" / "audit" / "audit-log.jsonl"
    artifact.parent.mkdir(parents=True)
    artifact.write_text('{"event_type":"MODEL_RELOAD_SUCCEEDED"}\n', encoding="utf-8")
    manifest = create_backup_manifest(
        backup_dir=backup_dir,
        artifact_paths=[artifact],
        timestamp_utc="2026-07-04T12:00:00Z",
    )
    (backup_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    verified = verify_backup_manifest(backup_dir)

    assert verified["files"][0]["path"] == "reports/audit/audit-log.jsonl"


def test_verify_backup_manifest_fails_on_checksum_mismatch(tmp_path: Path) -> None:
    backup_dir = tmp_path / "backup"
    backup_dir.mkdir()
    artifact = backup_dir / "minio" / "mlflow-artifacts.tar.gz"
    artifact.parent.mkdir()
    artifact.write_text("original", encoding="utf-8")
    manifest = create_backup_manifest(
        backup_dir=backup_dir,
        artifact_paths=[artifact],
        timestamp_utc="2026-07-04T12:00:00Z",
    )
    (backup_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    artifact.write_text("changed!", encoding="utf-8")

    with pytest.raises(BackupVerificationError, match="checksum mismatch"):
        verify_backup_manifest(backup_dir)


def test_restore_requires_confirmation_unless_dry_run() -> None:
    assert_restore_allowed(dry_run=True, confirm_restore=False)

    with pytest.raises(BackupVerificationError, match="ConfirmRestore"):
        assert_restore_allowed(dry_run=False, confirm_restore=False)


def test_manifest_does_not_include_secret_values(tmp_path: Path) -> None:
    backup_dir = tmp_path / "backup"
    backup_dir.mkdir()
    artifact = backup_dir / "postgres" / "mlflow-postgres.dump"
    artifact.parent.mkdir()
    artifact.write_text("dump bytes", encoding="utf-8")

    manifest = create_backup_manifest(
        backup_dir=backup_dir,
        artifact_paths=[artifact],
        timestamp_utc="2026-07-04T12:00:00Z",
    )

    ensure_no_secret_values(manifest, secret_values=["change-me-api-key", "modelops123"])


def test_secret_values_in_manifest_are_rejected(tmp_path: Path) -> None:
    manifest = {
        "timestamp_utc": "2026-07-04T12:00:00Z",
        "files": [
            {
                "path": "postgres/modelops123.dump",
                "size_bytes": 1,
                "sha256": "a" * 64,
            }
        ],
    }

    with pytest.raises(BackupVerificationError, match="secret-like value"):
        ensure_no_secret_values(manifest, secret_values=["modelops123"])
