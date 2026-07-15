from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import pytest

from modelops.core.config import Settings
from modelops.jobs.contracts import JobCapabilities
from modelops.jobs.models import JobStatus
from modelops.jobs.store import SQLiteJobStore
from modelops.persistence.artifacts import LocalJobArtifactStore
from modelops.persistence.errors import OwnershipConflictError, StateRevisionConflictError
from modelops.persistence.sqlite import SQLiteCoordinationRepository


def build_settings(**overrides: Any) -> Settings:
    settings_factory = cast(Any, Settings)
    return cast(Settings, settings_factory(_env_file=None, **overrides))


def test_postgres_backend_requires_a_database_url() -> None:
    with pytest.raises(ValueError, match="MODELOPS_STATE_DATABASE_URL"):
        build_settings(modelops_state_backend="postgres")


def test_state_backend_and_lease_settings_are_validated() -> None:
    with pytest.raises(ValueError, match="MODELOPS_STATE_BACKEND"):
        build_settings(modelops_state_backend="memory")
    with pytest.raises(ValueError, match="MODELOPS_JOB_LEASE_SECONDS"):
        build_settings(modelops_job_lease_seconds=15, modelops_job_heartbeat_seconds=15)


def test_sqlite_claims_are_deterministic_and_owner_bound(tmp_path: Path) -> None:
    path = tmp_path / "state.sqlite3"
    store = SQLiteJobStore(path)
    store.create(job_id="job-a", job_type="reference", payload_metadata={})
    store.create(job_id="job-b", job_type="reference", payload_metadata={})

    first = store.claim_next(worker_instance_id="worker-a", lease_seconds=60)
    assert first is not None
    assert first.job_id == "job-a"
    assert first.status is JobStatus.RUNNING

    with pytest.raises(OwnershipConflictError):
        store.renew_lease(
            job_id=first.job_id,
            worker_instance_id="worker-b",
            lease_seconds=60,
        )

    renewed = store.renew_lease(
        job_id=first.job_id,
        worker_instance_id="worker-a",
        lease_seconds=60,
    )
    assert renewed.worker_instance_id == "worker-a"
    assert renewed.state_revision > first.state_revision

    second = store.claim_next(worker_instance_id="worker-b", lease_seconds=60)
    assert second is not None
    assert second.job_id == "job-b"


def test_cancelled_queued_jobs_are_not_claimed(tmp_path: Path) -> None:
    store = SQLiteJobStore(tmp_path / "state.sqlite3")
    store.create(job_id="cancelled", job_type="reference", payload_metadata={})
    cancelled = store.request_cancel("cancelled")
    assert cancelled.status is JobStatus.CANCELLED
    assert store.claim_next(worker_instance_id="worker-a", lease_seconds=60) is None


def test_expired_leases_recover_without_requeueing_cancelled_jobs(tmp_path: Path) -> None:
    store = SQLiteJobStore(tmp_path / "state.sqlite3")
    store.create(job_id="cancelled", job_type="reference", payload_metadata={})
    claimed = store.claim_next(worker_instance_id="worker-a", lease_seconds=60)
    assert claimed is not None
    store.request_cancel("cancelled")
    with store._connect() as connection:
        connection.execute(
            "UPDATE jobs SET lease_expires_at=? WHERE job_id=?",
            ("2000-01-01T00:00:00+00:00", "cancelled"),
        )

    recovered = store.recover_expired_leases(
        capabilities={
            "reference": JobCapabilities(
                idempotent=True,
                retry_on_worker_loss=True,
                max_attempts=3,
            )
        }
    )
    assert recovered == ["cancelled"]
    assert store.get("cancelled").status is JobStatus.CANCELLED


def test_expired_idempotent_lease_reports_attempt_exhaustion(tmp_path: Path) -> None:
    store = SQLiteJobStore(tmp_path / "state.sqlite3")
    store.create(job_id="job-1", job_type="reference", payload_metadata={})
    claimed = store.claim_next(worker_instance_id="worker-a", lease_seconds=60)
    assert claimed is not None
    with store._connect() as connection:
        connection.execute(
            "UPDATE jobs SET lease_expires_at=? WHERE job_id=?",
            ("2000-01-01T00:00:00+00:00", "job-1"),
        )

    store.recover_expired_leases(
        capabilities={
            "reference": JobCapabilities(
                idempotent=True,
                retry_on_worker_loss=True,
                max_attempts=1,
            )
        }
    )
    job = store.get("job-1")
    assert job.status is JobStatus.FAILED
    assert job.error_code == "JOB_MAX_ATTEMPTS_EXCEEDED"


def test_progress_is_monotonic_and_revision_conflicts_are_explicit(tmp_path: Path) -> None:
    store = SQLiteJobStore(tmp_path / "state.sqlite3")
    created = store.create(job_id="job-1", job_type="reference", payload_metadata={})
    running = store.transition("job-1", JobStatus.RUNNING)
    progressed = store.update_progress(
        "job-1",
        0.5,
        expected_revision=running.state_revision,
    )
    assert progressed.progress == 0.5

    with pytest.raises(StateRevisionConflictError):
        store.update_progress(
            "job-1",
            0.25,
            expected_revision=progressed.state_revision,
        )
    with pytest.raises(StateRevisionConflictError):
        store.update_progress(
            "job-1",
            0.75,
            expected_revision=created.state_revision,
        )


def test_scoped_coordination_lock_supports_owner_recovery(tmp_path: Path) -> None:
    locks = SQLiteCoordinationRepository(tmp_path / "state.sqlite3")
    assert locks.acquire(lock_key="promotion:model-a:staging", owner_id="a", lease_seconds=60)
    assert not locks.acquire(
        lock_key="promotion:model-a:staging",
        owner_id="b",
        lease_seconds=60,
    )
    assert locks.acquire(lock_key="promotion:model-a:champion", owner_id="b", lease_seconds=60)
    locks.release(lock_key="promotion:model-a:staging", owner_id="a")
    assert locks.acquire(lock_key="promotion:model-a:staging", owner_id="b", lease_seconds=60)


def test_local_artifacts_use_safe_job_keys_and_checksums(tmp_path: Path) -> None:
    store = LocalJobArtifactStore(tmp_path / "artifacts")
    store.put_payload("job-1", {"records": [{"value": 1}]})
    assert store.load_payload("job-1") == {"records": [{"value": 1}]}

    result = tmp_path / "result.json"
    result.write_text(json.dumps({"result_count": 1}), encoding="utf-8")
    checksum = store.put_file("job-1", result)
    loaded = store.read_json("job-1")
    assert loaded == {"result_count": 1}
    assert len(checksum) == 64

    with pytest.raises(ValueError):
        store.put_payload("../escape", {})


def test_postgres_schema_and_claim_contract_are_declared() -> None:
    source = Path("src/modelops/persistence/postgres.py").read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS modelops_state.jobs" in source
    assert "CREATE TABLE IF NOT EXISTS modelops_state.job_events" in source
    assert "CREATE TABLE IF NOT EXISTS modelops_state.promotion_decisions" in source
    assert "CREATE TABLE IF NOT EXISTS modelops_state.coordination_locks" in source
    assert "FOR UPDATE SKIP LOCKED" in source
    assert "RETURNING job.job_id, job.job_type" in source
    assert "%s::text IS NULL" in source
    assert "state_revision" in source
    assert (
        JobCapabilities(idempotent=True, retry_on_worker_loss=True, max_attempts=3).max_attempts
        == 3
    )


def test_multi_replica_rehearsal_uses_shared_image_and_isolated_model_bootstrap() -> None:
    compose = Path("docker-compose.multi-replica.yml").read_text(encoding="utf-8")
    script = Path("scripts/validate-multi-replica.ps1").read_text(encoding="utf-8")
    assert "image: ${MODELOPS_API_IMAGE:-modelops-api:latest}" in compose
    assert "./tmp/multi-replica-reports:/app/reports" in compose
    assert "run --rm --build trainer" in script
    assert "down --volumes --remove-orphans" in script
