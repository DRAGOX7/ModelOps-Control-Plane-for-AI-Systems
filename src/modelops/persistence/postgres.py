"""PostgreSQL state repositories for small multi-replica deployments."""

from __future__ import annotations

import builtins
import json
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import datetime, timezone
from queue import Empty, Queue
from threading import Lock
from typing import Any

from modelops.jobs.contracts import JobCapabilities
from modelops.jobs.errors import InvalidJobTransitionError, JobNotFoundError
from modelops.jobs.models import VALID_JOB_TRANSITIONS, Job, JobStatus
from modelops.persistence.errors import (
    OwnershipConflictError,
    PostgresUnavailableError,
    StateRevisionConflictError,
)
from modelops.promotion.models import ManualApproval, PromotionDecision, PromotionExecutionStatus


class PostgresConnectionPool:
    """Small bounded connection pool without per-request pool creation."""

    def __init__(self, url: str, *, min_size: int, max_size: int, acquire_timeout: float) -> None:
        self.url = url
        self.min_size = min_size
        self.max_size = max_size
        self.acquire_timeout = acquire_timeout
        self._connections: Queue[Any] = Queue(maxsize=max_size)
        self._created = 0
        self._lock = Lock()
        for _ in range(min_size):
            self._connections.put(self._new_connection())

    @staticmethod
    def _driver() -> Any:
        try:
            import psycopg
        except ImportError as exc:  # pragma: no cover - minimal installs only
            raise PostgresUnavailableError(
                "psycopg is required when MODELOPS_STATE_BACKEND=postgres."
            ) from exc
        return psycopg

    def _new_connection(self) -> Any:
        connection = self._driver().connect(self.url, autocommit=False)
        with self._lock:
            self._created += 1
        return connection

    @contextmanager
    def connection(self) -> Iterator[Any]:
        try:
            connection = self._connections.get_nowait()
        except Empty:
            with self._lock:
                can_create = self._created < self.max_size
            connection = (
                self._new_connection()
                if can_create
                else self._connections.get(timeout=self.acquire_timeout)
            )
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            self._connections.put(connection)

    def close(self) -> None:
        while True:
            try:
                connection = self._connections.get_nowait()
            except Empty:
                return
            connection.close()


def initialize_schema(pool: PostgresConnectionPool) -> None:
    """Create the shared schema idempotently under a transaction-scoped lock."""

    with pool.connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("modelops-schema",)
            )
            cursor.execute(
                """
                CREATE SCHEMA IF NOT EXISTS modelops_state;
                CREATE TABLE IF NOT EXISTS modelops_state.schema_version (
                    version INTEGER PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
                );
                CREATE TABLE IF NOT EXISTS modelops_state.jobs (
                    job_id TEXT PRIMARY KEY,
                    job_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL,
                    started_at TIMESTAMPTZ,
                    completed_at TIMESTAMPTZ,
                    progress DOUBLE PRECISION NOT NULL DEFAULT 0,
                    attempt_count INTEGER NOT NULL DEFAULT 0,
                    payload_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
                    error_code TEXT,
                    error_message TEXT,
                    result_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
                    artifact_path TEXT,
                    cancellation_requested BOOLEAN NOT NULL DEFAULT false,
                    worker_instance_id TEXT,
                    lease_expires_at TIMESTAMPTZ,
                    heartbeat_at TIMESTAMPTZ,
                    state_revision BIGINT NOT NULL DEFAULT 0,
                    owner_principal_id TEXT
                );
                ALTER TABLE modelops_state.jobs ADD COLUMN IF NOT EXISTS owner_principal_id TEXT;
                CREATE TABLE IF NOT EXISTS modelops_state.job_events (
                    event_id BIGSERIAL PRIMARY KEY,
                    job_id TEXT NOT NULL REFERENCES modelops_state.jobs(job_id) ON DELETE CASCADE,
                    event_type TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    metadata JSONB NOT NULL DEFAULT '{}'::jsonb
                );
                CREATE TABLE IF NOT EXISTS modelops_state.promotion_decisions (
                    decision_id TEXT PRIMARY KEY,
                    created_at TIMESTAMPTZ NOT NULL,
                    decision_json JSONB NOT NULL,
                    execution_json JSONB,
                    state_revision BIGINT NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS modelops_state.coordination_locks (
                    lock_key TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL,
                    lease_expires_at TIMESTAMPTZ NOT NULL,
                    acquired_at TIMESTAMPTZ NOT NULL DEFAULT now()
                );
                CREATE INDEX IF NOT EXISTS jobs_status_created_idx
                    ON modelops_state.jobs(status, created_at, job_id);
                CREATE INDEX IF NOT EXISTS jobs_lease_expiry_idx
                    ON modelops_state.jobs(lease_expires_at);
                CREATE INDEX IF NOT EXISTS promotion_decisions_created_idx
                    ON modelops_state.promotion_decisions(created_at, decision_id);
                INSERT INTO modelops_state.schema_version(version) VALUES (1)
                    ON CONFLICT DO NOTHING;
                """
            )


_SELECT_JOB_BY_ID = (
    "SELECT job_id, job_type, status, created_at, started_at, completed_at, progress, "
    "attempt_count, payload_metadata, error_code, error_message, result_metadata, "
    "artifact_path, cancellation_requested, worker_instance_id, lease_expires_at, "
    "heartbeat_at, state_revision, owner_principal_id FROM modelops_state.jobs WHERE job_id=%s"
)
_SELECT_JOBS = (
    "SELECT job_id, job_type, status, created_at, started_at, completed_at, progress, "
    "attempt_count, payload_metadata, error_code, error_message, result_metadata, "
    "artifact_path, cancellation_requested, worker_instance_id, lease_expires_at, "
    "heartbeat_at, state_revision, owner_principal_id FROM modelops_state.jobs "
    "ORDER BY created_at DESC, job_id DESC "
    "LIMIT %s OFFSET %s"
)
_CLAIM_NEXT_JOB = (
    "WITH candidate AS (SELECT job_id FROM modelops_state.jobs WHERE status=%s "
    "AND cancellation_requested=false ORDER BY created_at, job_id "
    "FOR UPDATE SKIP LOCKED LIMIT 1) "
    "UPDATE modelops_state.jobs AS job SET status=%s, started_at=COALESCE(started_at,now()), "
    "attempt_count=attempt_count+1, worker_instance_id=%s, "
    "lease_expires_at=now() + (%s * interval '1 second'), heartbeat_at=now(), "
    "state_revision=state_revision+1 FROM candidate "
    "WHERE job.job_id=candidate.job_id "
    "RETURNING job.job_id, job.job_type, job.status, job.created_at, job.started_at, "
    "job.completed_at, job.progress, job.attempt_count, job.payload_metadata, "
    "job.error_code, job.error_message, job.result_metadata, job.artifact_path, "
    "job.cancellation_requested, job.worker_instance_id, job.lease_expires_at, "
    "job.heartbeat_at, job.state_revision, job.owner_principal_id"
)
_SELECT_EXPIRED_JOBS = (
    "SELECT job_id, job_type, status, created_at, started_at, completed_at, progress, "
    "attempt_count, payload_metadata, error_code, error_message, result_metadata, "
    "artifact_path, cancellation_requested, worker_instance_id, lease_expires_at, "
    "heartbeat_at, state_revision, owner_principal_id FROM modelops_state.jobs "
    "WHERE status IN (%s,%s) "
    "AND lease_expires_at IS NOT NULL AND lease_expires_at < now() "
    "FOR UPDATE SKIP LOCKED"
)


class PostgresJobRepository:
    def __init__(self, pool: PostgresConnectionPool) -> None:
        self.pool = pool

    def create(
        self,
        *,
        job_id: str,
        job_type: str,
        payload_metadata: dict[str, Any],
        owner_principal_id: str | None = None,
    ) -> Job:
        created_at = datetime.now(timezone.utc)
        with self.pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO modelops_state.jobs("
                    "job_id, job_type, status, created_at, payload_metadata, owner_principal_id) "
                    "VALUES (%s, %s, %s, %s, %s::jsonb, %s)",
                    (
                        job_id,
                        job_type,
                        JobStatus.QUEUED.value,
                        created_at,
                        json.dumps(payload_metadata),
                        owner_principal_id,
                    ),
                )
        return self.get(job_id)

    def get(self, job_id: str) -> Job:
        with self.pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(_SELECT_JOB_BY_ID, (job_id,))
                row = cursor.fetchone()
        if row is None:
            raise JobNotFoundError(f"Job not found: {job_id}")
        return self._from_row(row)

    def list(
        self,
        *,
        offset: int = 0,
        limit: int = 50,
        owner_principal_id: str | None = None,
    ) -> builtins.list[Job]:
        with self.pool.connection() as connection:
            with connection.cursor() as cursor:
                if owner_principal_id is None:
                    cursor.execute(_SELECT_JOBS, (limit, offset))
                else:
                    query = _SELECT_JOBS.replace(
                        "ORDER BY created_at DESC, job_id DESC",
                        "WHERE owner_principal_id=%s ORDER BY created_at DESC, job_id DESC",
                    )
                    cursor.execute(query, (owner_principal_id, limit, offset))
                rows = cursor.fetchall()
        return [self._from_row(row) for row in rows]

    def transition(
        self,
        job_id: str,
        to_status: JobStatus,
        *,
        error_code: str | None = None,
        error_message: str | None = None,
        result_metadata: dict[str, Any] | None = None,
        artifact_path: str | None = None,
        progress: float | None = None,
        expected_revision: int | None = None,
        worker_instance_id: str | None = None,
    ) -> Job:
        current = self.get(job_id)
        if to_status not in VALID_JOB_TRANSITIONS[current.status]:
            raise InvalidJobTransitionError(
                f"Cannot transition {current.status.value} to {to_status.value}"
            )
        if expected_revision is not None and current.state_revision != expected_revision:
            raise StateRevisionConflictError(f"Job revision is stale: {job_id}")
        if worker_instance_id is not None and current.worker_instance_id not in {
            None,
            worker_instance_id,
        }:
            raise OwnershipConflictError(f"Job is owned by another worker: {job_id}")
        terminal = to_status in {JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLED}
        now = datetime.now(timezone.utc)
        with self.pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE modelops_state.jobs SET status=%s, started_at=COALESCE(started_at,%s), "
                    "completed_at=%s, progress=GREATEST(progress,%s), error_code=%s, "
                    "error_message=%s, result_metadata=COALESCE(%s::jsonb,result_metadata), "
                    "artifact_path=COALESCE(%s,artifact_path), worker_instance_id=%s, "
                    "lease_expires_at=%s, heartbeat_at=%s, state_revision=state_revision+1 "
                    "WHERE job_id=%s AND status=%s AND state_revision=%s "
                    "AND (%s::text IS NULL OR worker_instance_id IS NULL OR worker_instance_id=%s)",
                    (
                        to_status.value,
                        now if to_status == JobStatus.RUNNING else current.started_at,
                        now if terminal else current.completed_at,
                        progress if progress is not None else current.progress,
                        error_code,
                        error_message,
                        json.dumps(result_metadata) if result_metadata is not None else None,
                        artifact_path,
                        None if terminal else (worker_instance_id or current.worker_instance_id),
                        None if terminal else current.lease_expires_at,
                        None if terminal else current.heartbeat_at,
                        job_id,
                        current.status.value,
                        expected_revision
                        if expected_revision is not None
                        else current.state_revision,
                        worker_instance_id,
                        worker_instance_id,
                    ),
                )
                if cursor.rowcount != 1:
                    raise StateRevisionConflictError(f"Job changed while transitioning: {job_id}")
        return self.get(job_id)

    def update_progress(
        self,
        job_id: str,
        progress: float,
        *,
        expected_revision: int | None = None,
        worker_instance_id: str | None = None,
    ) -> Job:
        current = self.get(job_id)
        if progress < current.progress:
            raise StateRevisionConflictError(f"Job progress cannot move backward: {job_id}")
        with self.pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE modelops_state.jobs SET progress=%s, state_revision=state_revision+1 "
                    "WHERE job_id=%s AND status IN (%s,%s) AND state_revision=%s "
                    "AND (%s::text IS NULL OR worker_instance_id IS NULL OR worker_instance_id=%s)",
                    (
                        progress,
                        job_id,
                        JobStatus.RUNNING.value,
                        JobStatus.CANCEL_REQUESTED.value,
                        expected_revision
                        if expected_revision is not None
                        else current.state_revision,
                        worker_instance_id,
                        worker_instance_id,
                    ),
                )
                if cursor.rowcount != 1:
                    raise StateRevisionConflictError(
                        f"Job progress update lost ownership: {job_id}"
                    )
        return self.get(job_id)

    def request_cancel(self, job_id: str) -> Job:
        current = self.get(job_id)
        if current.status == JobStatus.QUEUED:
            return self.transition(job_id, JobStatus.CANCELLED)
        if current.status == JobStatus.RUNNING:
            with self.pool.connection() as connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "UPDATE modelops_state.jobs SET status=%s, cancellation_requested=true, "
                        "state_revision=state_revision+1 WHERE job_id=%s AND status=%s "
                        "AND state_revision=%s",
                        (
                            JobStatus.CANCEL_REQUESTED.value,
                            job_id,
                            JobStatus.RUNNING.value,
                            current.state_revision,
                        ),
                    )
            return self.get(job_id)
        if current.status == JobStatus.CANCEL_REQUESTED:
            return current
        raise InvalidJobTransitionError(f"Cannot cancel completed job: {job_id}")

    def claim_next(self, *, worker_instance_id: str, lease_seconds: int) -> Job | None:
        with self.pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    _CLAIM_NEXT_JOB,
                    (
                        JobStatus.QUEUED.value,
                        JobStatus.RUNNING.value,
                        worker_instance_id,
                        lease_seconds,
                    ),
                )
                row = cursor.fetchone()
        return self._from_row(row) if row is not None else None

    def renew_lease(self, *, job_id: str, worker_instance_id: str, lease_seconds: int) -> Job:
        with self.pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE modelops_state.jobs SET lease_expires_at=now() + "
                    "(%s * interval '1 second'), "
                    "heartbeat_at=now(), state_revision=state_revision+1 "
                    "WHERE job_id=%s AND worker_instance_id=%s AND status IN (%s,%s) "
                    "AND lease_expires_at > now() RETURNING job_id",
                    (
                        lease_seconds,
                        job_id,
                        worker_instance_id,
                        JobStatus.RUNNING.value,
                        JobStatus.CANCEL_REQUESTED.value,
                    ),
                )
                if cursor.fetchone() is None:
                    raise OwnershipConflictError(f"Job lease is not owned by worker: {job_id}")
        return self.get(job_id)

    def recover_expired_leases(
        self,
        *,
        capabilities: Mapping[str, JobCapabilities],
    ) -> builtins.list[str]:
        recovered: builtins.list[str] = []
        with self.pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    _SELECT_EXPIRED_JOBS,
                    (JobStatus.RUNNING.value, JobStatus.CANCEL_REQUESTED.value),
                )
                rows = cursor.fetchall()
                for row in rows:
                    capability = capabilities.get(str(row[1]), JobCapabilities())
                    retry = (
                        capability.idempotent
                        and capability.retry_on_worker_loss
                        and int(row[7]) < capability.max_attempts
                    )
                    cancellation_requested = row[2] == JobStatus.CANCEL_REQUESTED.value
                    if cancellation_requested:
                        status = JobStatus.CANCELLED.value
                        code = "JOB_CANCELLED"
                    elif retry:
                        status = JobStatus.QUEUED.value
                        code = "JOB_LEASE_EXPIRED"
                    elif capability.idempotent and capability.retry_on_worker_loss:
                        status = JobStatus.FAILED.value
                        code = "JOB_MAX_ATTEMPTS_EXCEEDED"
                    else:
                        status = JobStatus.FAILED.value
                        code = "WORKER_RESTART_INTERRUPTED"
                    cursor.execute(
                        "UPDATE modelops_state.jobs SET status=%s, completed_at=%s, error_code=%s, "
                        "error_message=%s, cancellation_requested=%s, worker_instance_id=NULL, "
                        "lease_expires_at=NULL, heartbeat_at=NULL, state_revision=state_revision+1 "
                        "WHERE job_id=%s",
                        (
                            status,
                            None if retry else datetime.now(timezone.utc),
                            code,
                            "Worker lease expired; job was recovered safely.",
                            status == JobStatus.CANCELLED.value,
                            row[0],
                        ),
                    )
                    recovered.append(str(row[0]))
        return recovered

    def recover_interrupted(self) -> builtins.list[str]:
        return self.recover_expired_leases(capabilities={})

    def cleanup(self, *, before_created_at: str, artifact_root: Any) -> int:
        with self.pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "DELETE FROM modelops_state.jobs WHERE created_at < %s "
                    "AND status IN (%s,%s,%s)",
                    (
                        before_created_at,
                        JobStatus.SUCCEEDED.value,
                        JobStatus.FAILED.value,
                        JobStatus.CANCELLED.value,
                    ),
                )
                return int(cursor.rowcount)

    @staticmethod
    def _from_row(row: tuple[Any, ...]) -> Job:
        return Job(
            job_id=str(row[0]),
            job_type=str(row[1]),
            status=JobStatus(row[2]),
            created_at=str(row[3]),
            started_at=str(row[4]) if row[4] else None,
            completed_at=str(row[5]) if row[5] else None,
            progress=float(row[6]),
            attempt_count=int(row[7]),
            payload_metadata=dict(row[8] or {}),
            error_code=row[9],
            error_message=row[10],
            result_metadata=dict(row[11] or {}),
            artifact_path=row[12],
            cancellation_requested=bool(row[13]),
            worker_instance_id=row[14],
            lease_expires_at=str(row[15]) if row[15] else None,
            heartbeat_at=str(row[16]) if row[16] else None,
            state_revision=int(row[17]),
            owner_principal_id=row[18],
        )


class PostgresCoordinationRepository:
    def __init__(self, pool: PostgresConnectionPool) -> None:
        self.pool = pool

    def acquire(self, *, lock_key: str, owner_id: str, lease_seconds: int) -> bool:
        with self.pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO modelops_state.coordination_locks("
                    "lock_key, owner_id, lease_expires_at) "
                    "VALUES (%s,%s,now() + (%s * interval '1 second')) "
                    "ON CONFLICT(lock_key) DO UPDATE SET owner_id=excluded.owner_id, "
                    "lease_expires_at=excluded.lease_expires_at, acquired_at=now() "
                    "WHERE coordination_locks.lease_expires_at < now() "
                    "OR coordination_locks.owner_id=excluded.owner_id RETURNING lock_key",
                    (lock_key, owner_id, lease_seconds),
                )
                return cursor.fetchone() is not None

    def release(self, *, lock_key: str, owner_id: str) -> None:
        with self.pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "DELETE FROM modelops_state.coordination_locks "
                    "WHERE lock_key=%s AND owner_id=%s",
                    (lock_key, owner_id),
                )

    def healthcheck(self) -> bool:
        with self.pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        return True


class PostgresPromotionDecisionRepository:
    def __init__(self, pool: PostgresConnectionPool) -> None:
        self.pool = pool

    def create(self, decision: PromotionDecision) -> PromotionDecision:
        from modelops.promotion.store import _decision_to_dict

        with self.pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO modelops_state.promotion_decisions("
                    "decision_id, created_at, decision_json) "
                    "VALUES (%s,%s,%s::jsonb)",
                    (
                        decision.decision_id,
                        decision.evaluated_at,
                        json.dumps(_decision_to_dict(decision)),
                    ),
                )
        return decision

    def get(self, decision_id: str) -> PromotionDecision:
        from modelops.promotion.errors import PromotionDecisionNotFoundError
        from modelops.promotion.store import _decision_from_dict

        with self.pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT decision_json, execution_json "
                    "FROM modelops_state.promotion_decisions "
                    "WHERE decision_id=%s",
                    (decision_id,),
                )
                row = cursor.fetchone()
        if row is None:
            raise PromotionDecisionNotFoundError(f"Promotion decision was not found: {decision_id}")
        return _decision_from_dict(dict(row[0]), dict(row[1]) if row[1] else None)

    def list(self, *, offset: int = 0, limit: int = 50) -> builtins.list[PromotionDecision]:
        from modelops.promotion.store import _decision_from_dict

        with self.pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT decision_json, execution_json "
                    "FROM modelops_state.promotion_decisions "
                    "ORDER BY created_at DESC, decision_id DESC LIMIT %s OFFSET %s",
                    (limit, offset),
                )
                rows = cursor.fetchall()
        return [_decision_from_dict(dict(row[0]), dict(row[1]) if row[1] else None) for row in rows]

    def record_execution(
        self,
        decision_id: str,
        *,
        execution_status: PromotionExecutionStatus,
        manual_approval: ManualApproval | None = None,
    ) -> PromotionDecision:
        from dataclasses import asdict

        approval = asdict(manual_approval) if manual_approval else None
        with self.pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE modelops_state.promotion_decisions SET execution_json=%s::jsonb, "
                    "state_revision=state_revision+1 WHERE decision_id=%s",
                    (
                        json.dumps(
                            {
                                "execution_status": execution_status.value,
                                "manual_approval": approval,
                            }
                        ),
                        decision_id,
                    ),
                )
        return self.get(decision_id)
