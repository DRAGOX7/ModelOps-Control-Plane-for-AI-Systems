"""Application-facing orchestration for the local job system."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock
from typing import Any, cast
from uuid import uuid4

from modelops.audit.logger import write_audit_event
from modelops.core.config import Settings
from modelops.core.correlation import correlation_fields
from modelops.jobs.contracts import JobHandler
from modelops.jobs.distributed_executor import DistributedJobExecutor
from modelops.jobs.errors import JobQueueFullError
from modelops.jobs.executor import BoundedJobExecutor
from modelops.jobs.models import Job, JobRequest, JobStatus
from modelops.jobs.registry import JobRegistry
from modelops.jobs.store import SQLiteJobStore
from modelops.persistence.artifacts import LocalJobArtifactStore
from modelops.persistence.contracts import (
    DistributedJobRepository,
    JobArtifactStore,
    JobRepository,
)
from modelops.serving.metrics import record_job_submitted

logger = logging.getLogger(__name__)


class JobService:
    def __init__(
        self,
        settings: Settings,
        handlers: list[JobHandler],
        *,
        repository: JobRepository | None = None,
        artifact_store: JobArtifactStore | None = None,
        distributed: bool = False,
    ) -> None:
        self.settings = settings
        self.store: JobRepository = repository or SQLiteJobStore(settings.modelops_job_store_path)
        self.registry = JobRegistry(handlers)
        self.artifact_root = Path(settings.modelops_job_store_path).parent / "artifacts"
        self.artifact_store = artifact_store or LocalJobArtifactStore(self.artifact_root)
        self.distributed = distributed
        if distributed:
            self.executor: BoundedJobExecutor | DistributedJobExecutor = DistributedJobExecutor(
                store=cast(DistributedJobRepository, self.store),
                registry=self.registry,
                artifact_store=self.artifact_store,
                artifact_root=self.artifact_root,
                instance_id=settings.modelops_instance_id,
                max_workers=settings.modelops_job_max_workers,
                queue_capacity=settings.modelops_job_queue_capacity,
                lease_seconds=settings.modelops_job_lease_seconds,
                heartbeat_seconds=settings.modelops_job_heartbeat_seconds,
                poll_interval_seconds=settings.modelops_job_poll_interval_seconds,
            )
        else:
            self.executor = BoundedJobExecutor(
                store=self.store,
                registry=self.registry,
                artifact_root=self.artifact_root,
                max_workers=settings.modelops_job_max_workers,
                queue_capacity=settings.modelops_job_queue_capacity,
            )
        self._lock = Lock()
        self._started = False

    def start(self) -> None:
        with self._lock:
            if self._started:
                return
            if self.distributed:
                interrupted = cast(DistributedJobRepository, self.store).recover_expired_leases(
                    capabilities=self.registry.capabilities(),
                )
            else:
                interrupted = self.store.recover_interrupted()
            if interrupted:
                logger.warning("Recovered interrupted or expired jobs: %s", interrupted)
            self.executor.start()
            self._started = True

    def shutdown(self) -> None:
        with self._lock:
            if not self._started:
                return
            self.executor.shutdown(self.settings.modelops_job_shutdown_grace_seconds)
            self._started = False

    def submit(
        self,
        request: JobRequest,
        *,
        actor_key: str | None = None,
        actor_principal_id: str | None = None,
    ) -> Job:
        handler = self.registry.get(request.job_type)
        normalized = dict(handler.validate_payload(request.payload))
        job_id = str(uuid4())
        metadata = self._payload_metadata(normalized)
        metadata.update(correlation_fields())
        job = self.store.create(
            job_id=job_id,
            job_type=request.job_type,
            payload_metadata=metadata,
            owner_principal_id=actor_principal_id,
        )
        if self.distributed:
            try:
                self.artifact_store.put_payload(job_id, normalized)
            except Exception as exc:
                self.store.transition(
                    job_id,
                    JobStatus.FAILED,
                    error_code="JOB_PAYLOAD_PERSISTENCE_FAILED",
                    error_message="Job payload could not be persisted to shared storage.",
                )
                raise JobQueueFullError("Job payload could not be persisted.") from exc
        try:
            self.executor.submit(job_id, normalized)
        except JobQueueFullError:
            self.store.transition(
                job_id,
                to_status=JobStatus.FAILED,
                error_code="JOB_QUEUE_FULL",
                error_message="Job queue capacity is full.",
            )
            write_audit_event(
                event_type="JOB_QUEUE_FULL",
                actor_type="system",
                actor_key=actor_key,
                actor_key_label="job-service",
                status="failed",
                metadata={"job_type": request.job_type},
            )
            raise
        record_job_submitted(request.job_type)
        write_audit_event(
            event_type="JOB_SUBMITTED",
            actor_type="principal" if actor_principal_id else "api_key",
            actor_key=actor_key,
            actor_key_label=(f"principal:{actor_principal_id}" if actor_principal_id else None),
            status="queued",
            metadata={"job_type": request.job_type, **metadata},
        )
        return job

    def get(self, job_id: str) -> Job:
        return self.store.get(job_id)

    def list(
        self,
        *,
        offset: int,
        limit: int,
        owner_principal_id: str | None = None,
    ) -> list[Job]:
        return self.store.list(
            offset=offset,
            limit=limit,
            owner_principal_id=owner_principal_id,
        )

    def cancel(
        self,
        job_id: str,
        *,
        actor_key: str | None = None,
        actor_principal_id: str | None = None,
    ) -> Job:
        job = self.store.request_cancel(job_id)
        write_audit_event(
            event_type="JOB_CANCELLATION_REQUESTED",
            actor_type="principal" if actor_principal_id else "api_key",
            actor_key=actor_key,
            actor_key_label=(f"principal:{actor_principal_id}" if actor_principal_id else None),
            status=job.status.value,
            metadata={"job_type": job.job_type},
        )
        return job

    def cleanup(self) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(
            days=self.settings.modelops_job_retention_days
        )
        removed = self.store.cleanup(
            before_created_at=cutoff.isoformat(),
            artifact_root=self.artifact_root,
        )
        if removed:
            write_audit_event(
                event_type="JOB_CLEANUP",
                actor_type="system",
                actor_key_label="job-service",
                status="succeeded",
                metadata={"removed_count": removed},
            )
        return removed

    def read_result(self, job_id: str) -> dict[str, Any] | None:
        if self.distributed:
            return self.artifact_store.read_json(job_id)
        path = self.artifact_root / job_id / "result.json"
        if not path.is_file():
            return None
        import json

        loaded = json.loads(path.read_text(encoding="utf-8"))
        return loaded if isinstance(loaded, dict) else None

    @staticmethod
    def _payload_metadata(payload: dict[str, Any]) -> dict[str, Any]:
        records = payload.get("records")
        if isinstance(records, list):
            return {"record_count": len(records), "payload_keys": sorted(payload)}
        return {"payload_keys": sorted(payload)}


def create_job_service(
    settings: Settings,
    handlers: list[JobHandler],
    *,
    repository: JobRepository | None = None,
    artifact_store: JobArtifactStore | None = None,
    distributed: bool = False,
) -> JobService:
    return JobService(
        settings,
        handlers,
        repository=repository,
        artifact_store=artifact_store,
        distributed=distributed,
    )
