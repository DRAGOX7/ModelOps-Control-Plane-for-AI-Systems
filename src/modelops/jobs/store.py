"""Thread-safe SQLite persistence for local background jobs."""

from __future__ import annotations

import builtins
import json
import sqlite3
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import RLock
from typing import Any

from modelops.jobs.contracts import JobCapabilities
from modelops.jobs.errors import InvalidJobTransitionError, JobNotFoundError
from modelops.jobs.models import (
    VALID_JOB_TRANSITIONS,
    Job,
    JobStatus,
    utc_now,
)
from modelops.persistence.errors import OwnershipConflictError, StateRevisionConflictError


class SQLiteJobStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._lock = RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        return connection

    def _initialize(self) -> None:
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    job_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    started_at TEXT,
                    completed_at TEXT,
                    progress REAL NOT NULL DEFAULT 0,
                    attempt_count INTEGER NOT NULL DEFAULT 0,
                    payload_metadata TEXT NOT NULL,
                    error_code TEXT,
                    error_message TEXT,
                    result_metadata TEXT NOT NULL,
                    artifact_path TEXT,
                    cancellation_requested INTEGER NOT NULL DEFAULT 0,
                    worker_instance_id TEXT,
                    lease_expires_at TEXT,
                    heartbeat_at TEXT,
                    state_revision INTEGER NOT NULL DEFAULT 0,
                    owner_principal_id TEXT
                )
                """
            )
            for column, definition in (
                ("worker_instance_id", "TEXT"),
                ("lease_expires_at", "TEXT"),
                ("heartbeat_at", "TEXT"),
                ("state_revision", "INTEGER NOT NULL DEFAULT 0"),
                ("owner_principal_id", "TEXT"),
            ):
                try:
                    connection.execute(f"ALTER TABLE jobs ADD COLUMN {column} {definition}")
                except sqlite3.OperationalError as exc:
                    if "duplicate column name" not in str(exc).lower():
                        raise

    def create(
        self,
        *,
        job_id: str,
        job_type: str,
        payload_metadata: dict[str, Any],
        owner_principal_id: str | None = None,
    ) -> Job:
        job = Job(
            job_id=job_id,
            job_type=job_type,
            status=JobStatus.QUEUED,
            created_at=utc_now(),
            payload_metadata=payload_metadata,
        )
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO jobs (
                    job_id, job_type, status, created_at, payload_metadata, result_metadata,
                    owner_principal_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job.job_id,
                    job.job_type,
                    job.status.value,
                    job.created_at,
                    json.dumps(payload_metadata, sort_keys=True),
                    "{}",
                    owner_principal_id,
                ),
            )
        return job

    def get(self, job_id: str) -> Job:
        with self._lock, self._connect() as connection:
            row = connection.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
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
        with self._lock, self._connect() as connection:
            if owner_principal_id is None:
                rows = connection.execute(
                    "SELECT * FROM jobs ORDER BY created_at DESC, job_id DESC LIMIT ? OFFSET ?",
                    (limit, offset),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT * FROM jobs WHERE owner_principal_id=? "
                    "ORDER BY created_at DESC, job_id DESC LIMIT ? OFFSET ?",
                    (owner_principal_id, limit, offset),
                ).fetchall()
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
        with self._lock, self._connect() as connection:
            row = connection.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
            if row is None:
                raise JobNotFoundError(f"Job not found: {job_id}")
            current = JobStatus(row["status"])
            if expected_revision is not None and int(row["state_revision"]) != expected_revision:
                raise StateRevisionConflictError(f"Job revision is stale: {job_id}")
            if worker_instance_id is not None and row["worker_instance_id"] not in {
                None,
                worker_instance_id,
            }:
                raise OwnershipConflictError(f"Job is owned by another worker: {job_id}")
            if to_status not in VALID_JOB_TRANSITIONS[current]:
                raise InvalidJobTransitionError(
                    f"Cannot transition {current.value} to {to_status.value}"
                )

            now = utc_now()
            started_at = now if to_status == JobStatus.RUNNING else row["started_at"]
            completed_at = (
                now
                if to_status
                in {
                    JobStatus.SUCCEEDED,
                    JobStatus.FAILED,
                    JobStatus.CANCELLED,
                }
                else row["completed_at"]
            )
            attempt_count = int(row["attempt_count"]) + (1 if to_status == JobStatus.RUNNING else 0)
            values = (
                to_status.value,
                started_at,
                completed_at,
                progress if progress is not None else row["progress"],
                attempt_count,
                error_code,
                error_message,
                json.dumps(result_metadata or json.loads(row["result_metadata"]), sort_keys=True),
                artifact_path if artifact_path is not None else row["artifact_path"],
                None
                if to_status in {JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLED}
                else row["worker_instance_id"],
                None
                if to_status in {JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLED}
                else row["lease_expires_at"],
                None
                if to_status in {JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLED}
                else row["heartbeat_at"],
                int(row["state_revision"]) + 1,
            )
            cursor = connection.execute(
                """
                UPDATE jobs SET status=?, started_at=?, completed_at=?, progress=?,
                    attempt_count=?, error_code=?, error_message=?, result_metadata=?,
                    artifact_path=?, worker_instance_id=?, lease_expires_at=?,
                    heartbeat_at=?, state_revision=?
                WHERE job_id=? AND status=? AND state_revision=?
                """,
                (
                    *values,
                    job_id,
                    current.value,
                    expected_revision
                    if expected_revision is not None
                    else int(row["state_revision"]),
                ),
            )
            if cursor.rowcount != 1:
                raise InvalidJobTransitionError(f"Job changed while transitioning: {job_id}")
        return self.get(job_id)

    def update_progress(
        self,
        job_id: str,
        progress: float,
        *,
        expected_revision: int | None = None,
        worker_instance_id: str | None = None,
    ) -> Job:
        if not 0 <= progress <= 1:
            raise ValueError("Job progress must be between 0 and 1.")
        with self._lock, self._connect() as connection:
            row = connection.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
            if row is None:
                raise JobNotFoundError(f"Job not found: {job_id}")
            if expected_revision is not None and int(row["state_revision"]) != expected_revision:
                raise StateRevisionConflictError(f"Job revision is stale: {job_id}")
            if worker_instance_id is not None and row["worker_instance_id"] not in {
                None,
                worker_instance_id,
            }:
                raise OwnershipConflictError(f"Job is owned by another worker: {job_id}")
            if progress < float(row["progress"]):
                raise StateRevisionConflictError(f"Job progress cannot move backward: {job_id}")
            cursor = connection.execute(
                "UPDATE jobs SET progress=?, state_revision=? WHERE job_id=? "
                "AND status IN (?, ?) AND state_revision=?",
                (
                    progress,
                    int(row["state_revision"]) + 1,
                    job_id,
                    JobStatus.RUNNING.value,
                    JobStatus.CANCEL_REQUESTED.value,
                    int(row["state_revision"]),
                ),
            )
            if cursor.rowcount != 1:
                self.get(job_id)
        return self.get(job_id)

    def request_cancel(self, job_id: str) -> Job:
        with self._lock, self._connect() as connection:
            row = connection.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
            if row is None:
                raise JobNotFoundError(f"Job not found: {job_id}")
            status = JobStatus(row["status"])
            if status == JobStatus.QUEUED:
                connection.execute(
                    "UPDATE jobs SET status=?, completed_at=?, "
                    "cancellation_requested=1 WHERE job_id=?",
                    (JobStatus.CANCELLED.value, utc_now(), job_id),
                )
            elif status == JobStatus.RUNNING:
                connection.execute(
                    "UPDATE jobs SET status=?, cancellation_requested=1 WHERE job_id=?",
                    (JobStatus.CANCEL_REQUESTED.value, job_id),
                )
            elif status == JobStatus.CANCEL_REQUESTED:
                pass
            else:
                raise InvalidJobTransitionError(f"Cannot cancel completed job: {job_id}")
        return self.get(job_id)

    def recover_interrupted(self) -> builtins.list[str]:
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT job_id FROM jobs WHERE status IN (?, ?)",
                (
                    JobStatus.RUNNING.value,
                    JobStatus.CANCEL_REQUESTED.value,
                ),
            ).fetchall()
            connection.execute(
                """
                UPDATE jobs SET status=?, completed_at=?, error_code=?,
                    error_message=? WHERE status IN (?, ?)
                """,
                (
                    JobStatus.FAILED.value,
                    utc_now(),
                    "WORKER_RESTART_INTERRUPTED",
                    "Job was interrupted by a worker process restart.",
                    JobStatus.RUNNING.value,
                    JobStatus.CANCEL_REQUESTED.value,
                ),
            )
            connection.execute(
                """
                UPDATE jobs SET status=?, completed_at=?, error_code=?,
                    error_message=? WHERE status=?
                """,
                (
                    JobStatus.FAILED.value,
                    utc_now(),
                    "WORKER_RESTART_PAYLOAD_UNAVAILABLE",
                    "Queued job was not resumed because its payload is not retained.",
                    JobStatus.QUEUED.value,
                ),
            )
        return [str(row["job_id"]) for row in rows]

    def queued_job_ids(self) -> builtins.list[str]:
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT job_id FROM jobs WHERE status=? ORDER BY created_at, job_id",
                (JobStatus.QUEUED.value,),
            ).fetchall()
        return [str(row["job_id"]) for row in rows]

    def claim_next(self, *, worker_instance_id: str, lease_seconds: int) -> Job | None:
        with self._lock, self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM jobs WHERE status=? AND cancellation_requested=0 "
                "ORDER BY created_at, job_id LIMIT 1",
                (JobStatus.QUEUED.value,),
            ).fetchone()
            if row is None:
                return None
            now = datetime.now(timezone.utc)
            expires = (now + timedelta(seconds=lease_seconds)).isoformat()
            connection.execute(
                "UPDATE jobs SET status=?, started_at=?, attempt_count=attempt_count+1, "
                "worker_instance_id=?, lease_expires_at=?, heartbeat_at=?, state_revision=? "
                "WHERE job_id=? AND status=?",
                (
                    JobStatus.RUNNING.value,
                    row["started_at"] or now.isoformat(),
                    worker_instance_id,
                    expires,
                    now.isoformat(),
                    int(row["state_revision"]) + 1,
                    row["job_id"],
                    JobStatus.QUEUED.value,
                ),
            )
        return self.get(str(row["job_id"]))

    def renew_lease(self, *, job_id: str, worker_instance_id: str, lease_seconds: int) -> Job:
        now = datetime.now(timezone.utc)
        expires = (now + timedelta(seconds=lease_seconds)).isoformat()
        with self._lock, self._connect() as connection:
            row = connection.execute(
                "SELECT state_revision FROM jobs WHERE job_id=?", (job_id,)
            ).fetchone()
            if row is None:
                raise JobNotFoundError(f"Job not found: {job_id}")
            cursor = connection.execute(
                "UPDATE jobs SET lease_expires_at=?, heartbeat_at=?, state_revision=? "
                "WHERE job_id=? AND worker_instance_id=? AND status IN (?, ?) ",
                (
                    expires,
                    now.isoformat(),
                    int(row["state_revision"]) + 1,
                    job_id,
                    worker_instance_id,
                    JobStatus.RUNNING.value,
                    JobStatus.CANCEL_REQUESTED.value,
                ),
            )
            if cursor.rowcount != 1:
                raise OwnershipConflictError(f"Job lease is not owned by worker: {job_id}")
        return self.get(job_id)

    def recover_expired_leases(
        self,
        *,
        capabilities: Mapping[str, JobCapabilities],
    ) -> builtins.list[str]:
        now = datetime.now(timezone.utc).isoformat()
        recovered: builtins.list[str] = []
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM jobs WHERE status IN (?, ?) AND lease_expires_at IS NOT NULL "
                "AND lease_expires_at < ?",
                (JobStatus.RUNNING.value, JobStatus.CANCEL_REQUESTED.value, now),
            ).fetchall()
            for row in rows:
                capability = capabilities.get(str(row["job_type"]), JobCapabilities())
                can_retry = capability.idempotent and capability.retry_on_worker_loss
                attempts = int(row["attempt_count"])
                cancellation_requested = str(row["status"]) == JobStatus.CANCEL_REQUESTED.value
                retry_available = can_retry and attempts < capability.max_attempts
                if cancellation_requested:
                    status = JobStatus.CANCELLED
                    error_code = "JOB_CANCELLED"
                elif retry_available:
                    status = JobStatus.QUEUED
                    error_code = "JOB_LEASE_EXPIRED"
                elif can_retry:
                    status = JobStatus.FAILED
                    error_code = "JOB_MAX_ATTEMPTS_EXCEEDED"
                else:
                    status = JobStatus.FAILED
                    error_code = "WORKER_RESTART_INTERRUPTED"
                connection.execute(
                    "UPDATE jobs SET status=?, completed_at=?, error_code=?, error_message=?, "
                    "cancellation_requested=?, worker_instance_id=NULL, lease_expires_at=NULL, "
                    "heartbeat_at=NULL, "
                    "state_revision=? WHERE job_id=? AND state_revision=?",
                    (
                        status.value,
                        None if status == JobStatus.QUEUED else now,
                        error_code,
                        "Worker lease expired; job was recovered safely.",
                        status == JobStatus.CANCELLED,
                        attempts + 1,
                        row["job_id"],
                        int(row["state_revision"]),
                    ),
                )
                recovered.append(str(row["job_id"]))
        return recovered

    def cleanup(self, *, before_created_at: str, artifact_root: Path) -> int:
        removed = 0
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT job_id, artifact_path FROM jobs "
                "WHERE created_at < ? AND status IN (?, ?, ?)",
                (
                    before_created_at,
                    JobStatus.SUCCEEDED.value,
                    JobStatus.FAILED.value,
                    JobStatus.CANCELLED.value,
                ),
            ).fetchall()
            for row in rows:
                artifact = row["artifact_path"]
                if artifact:
                    path = Path(artifact).resolve()
                    root = artifact_root.resolve()
                    if path != root and root not in path.parents:
                        continue
                    if path.is_file():
                        path.unlink()
                connection.execute("DELETE FROM jobs WHERE job_id=?", (row["job_id"],))
                removed += 1
        return removed

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Job:
        return Job(
            job_id=str(row["job_id"]),
            job_type=str(row["job_type"]),
            status=JobStatus(row["status"]),
            created_at=str(row["created_at"]),
            started_at=row["started_at"],
            completed_at=row["completed_at"],
            progress=float(row["progress"]),
            attempt_count=int(row["attempt_count"]),
            payload_metadata=json.loads(row["payload_metadata"]),
            error_code=row["error_code"],
            error_message=row["error_message"],
            result_metadata=json.loads(row["result_metadata"]),
            artifact_path=row["artifact_path"],
            cancellation_requested=bool(row["cancellation_requested"]),
            worker_instance_id=row["worker_instance_id"],
            lease_expires_at=row["lease_expires_at"],
            heartbeat_at=row["heartbeat_at"],
            state_revision=int(row["state_revision"]),
            owner_principal_id=row["owner_principal_id"],
        )
