"""Thread-safe SQLite persistence for local background jobs."""

from __future__ import annotations

import builtins
import json
import sqlite3
from pathlib import Path
from threading import RLock
from typing import Any

from modelops.jobs.errors import InvalidJobTransitionError, JobNotFoundError
from modelops.jobs.models import (
    VALID_JOB_TRANSITIONS,
    Job,
    JobStatus,
    utc_now,
)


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
                    cancellation_requested INTEGER NOT NULL DEFAULT 0
                )
                """
            )

    def create(
        self,
        *,
        job_id: str,
        job_type: str,
        payload_metadata: dict[str, Any],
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
                    job_id, job_type, status, created_at, payload_metadata, result_metadata
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    job.job_id,
                    job.job_type,
                    job.status.value,
                    job.created_at,
                    json.dumps(payload_metadata, sort_keys=True),
                    "{}",
                ),
            )
        return job

    def get(self, job_id: str) -> Job:
        with self._lock, self._connect() as connection:
            row = connection.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
        if row is None:
            raise JobNotFoundError(f"Job not found: {job_id}")
        return self._from_row(row)

    def list(self, *, offset: int = 0, limit: int = 50) -> builtins.list[Job]:
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM jobs ORDER BY created_at DESC, job_id DESC LIMIT ? OFFSET ?",
                (limit, offset),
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
    ) -> Job:
        with self._lock, self._connect() as connection:
            row = connection.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
            if row is None:
                raise JobNotFoundError(f"Job not found: {job_id}")
            current = JobStatus(row["status"])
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
                job_id,
                current.value,
            )
            cursor = connection.execute(
                """
                UPDATE jobs SET status=?, started_at=?, completed_at=?, progress=?,
                    attempt_count=?, error_code=?, error_message=?, result_metadata=?,
                    artifact_path=?
                WHERE job_id=? AND status=?
                """,
                values,
            )
            if cursor.rowcount != 1:
                raise InvalidJobTransitionError(f"Job changed while transitioning: {job_id}")
        return self.get(job_id)

    def update_progress(self, job_id: str, progress: float) -> Job:
        if not 0 <= progress <= 1:
            raise ValueError("Job progress must be between 0 and 1.")
        with self._lock, self._connect() as connection:
            cursor = connection.execute(
                "UPDATE jobs SET progress=? WHERE job_id=? AND status IN (?, ?)",
                (progress, job_id, JobStatus.RUNNING.value, JobStatus.CANCEL_REQUESTED.value),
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
        )
