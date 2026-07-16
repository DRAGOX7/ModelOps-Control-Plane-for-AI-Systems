"""Persistent and transport-independent job models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCEL_REQUESTED = "cancel_requested"
    CANCELLED = "cancelled"


VALID_JOB_TRANSITIONS: dict[JobStatus, frozenset[JobStatus]] = {
    JobStatus.QUEUED: frozenset({JobStatus.RUNNING, JobStatus.FAILED, JobStatus.CANCELLED}),
    JobStatus.RUNNING: frozenset(
        {JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCEL_REQUESTED}
    ),
    JobStatus.CANCEL_REQUESTED: frozenset(
        {JobStatus.CANCELLED, JobStatus.SUCCEEDED, JobStatus.FAILED}
    ),
    JobStatus.SUCCEEDED: frozenset(),
    JobStatus.FAILED: frozenset(),
    JobStatus.CANCELLED: frozenset(),
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class JobRequest:
    job_type: str
    payload: dict[str, Any]


@dataclass(frozen=True)
class JobResult:
    result_metadata: dict[str, Any] = field(default_factory=dict)
    artifact_path: str | None = None


@dataclass(frozen=True)
class Job:
    job_id: str
    job_type: str
    status: JobStatus
    created_at: str
    started_at: str | None = None
    completed_at: str | None = None
    progress: float = 0.0
    attempt_count: int = 0
    payload_metadata: dict[str, Any] = field(default_factory=dict)
    error_code: str | None = None
    error_message: str | None = None
    result_metadata: dict[str, Any] = field(default_factory=dict)
    artifact_path: str | None = None
    cancellation_requested: bool = False
    worker_instance_id: str | None = None
    lease_expires_at: str | None = None
    heartbeat_at: str | None = None
    state_revision: int = 0
    owner_principal_id: str | None = None
