"""Typed repository interfaces shared by jobs and promotion services."""

from __future__ import annotations

import builtins
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Protocol

from modelops.jobs.contracts import JobCapabilities
from modelops.jobs.models import Job, JobStatus
from modelops.promotion.models import (
    ManualApproval,
    PromotionDecision,
    PromotionExecutionStatus,
)


class JobRepository(Protocol):
    def create(
        self,
        *,
        job_id: str,
        job_type: str,
        payload_metadata: dict[str, Any],
        owner_principal_id: str | None = None,
    ) -> Job: ...

    def get(self, job_id: str) -> Job: ...

    def list(
        self,
        *,
        offset: int = 0,
        limit: int = 50,
        owner_principal_id: str | None = None,
    ) -> builtins.list[Job]: ...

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
    ) -> Job: ...

    def update_progress(
        self,
        job_id: str,
        progress: float,
        *,
        expected_revision: int | None = None,
        worker_instance_id: str | None = None,
    ) -> Job: ...

    def request_cancel(self, job_id: str) -> Job: ...

    def cleanup(self, *, before_created_at: str, artifact_root: Path) -> int: ...

    def recover_interrupted(self) -> builtins.list[str]: ...


class DistributedJobRepository(JobRepository, Protocol):
    def claim_next(self, *, worker_instance_id: str, lease_seconds: int) -> Job | None: ...

    def renew_lease(self, *, job_id: str, worker_instance_id: str, lease_seconds: int) -> Job: ...

    def recover_expired_leases(
        self,
        *,
        capabilities: Mapping[str, JobCapabilities],
    ) -> builtins.list[str]: ...


class PromotionDecisionRepository(Protocol):
    def create(self, decision: PromotionDecision) -> PromotionDecision: ...

    def get(self, decision_id: str) -> PromotionDecision: ...

    def list(self, *, offset: int = 0, limit: int = 50) -> builtins.list[PromotionDecision]: ...

    def record_execution(
        self,
        decision_id: str,
        *,
        execution_status: PromotionExecutionStatus,
        manual_approval: ManualApproval | None = None,
    ) -> PromotionDecision: ...


class CoordinationRepository(Protocol):
    def acquire(
        self,
        *,
        lock_key: str,
        owner_id: str,
        lease_seconds: int,
    ) -> bool: ...

    def release(self, *, lock_key: str, owner_id: str) -> None: ...

    def healthcheck(self) -> bool: ...


class JobArtifactStore(Protocol):
    def put_payload(self, job_id: str, payload: Mapping[str, Any]) -> None: ...

    def load_payload(self, job_id: str) -> dict[str, Any]: ...

    def put_file(self, job_id: str, path: Path) -> str: ...

    def read_json(self, job_id: str) -> dict[str, Any] | None: ...

    def delete(self, job_id: str) -> None: ...

    def healthcheck(self) -> bool: ...
