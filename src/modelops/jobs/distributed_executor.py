"""Lease-based executor for PostgreSQL-backed multi-replica jobs."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from threading import Event, Lock, Thread
from time import perf_counter
from typing import Any

from modelops.audit.logger import write_audit_event
from modelops.core.correlation import correlation_scope
from modelops.jobs.contracts import JobExecutionContext
from modelops.jobs.errors import JobCancellationError, JobQueueFullError
from modelops.jobs.models import Job, JobStatus
from modelops.jobs.registry import JobRegistry
from modelops.persistence.contracts import DistributedJobRepository, JobArtifactStore
from modelops.persistence.errors import OwnershipConflictError, StateRevisionConflictError
from modelops.serving.metrics import (
    record_active_leases,
    record_coordination_error,
    record_job_claim,
    record_job_execution,
    record_job_lease_recovery,
    record_job_lease_renewal,
    record_job_queue_wait,
    record_job_state,
    record_ownership_conflict,
    record_revision_conflict,
)

logger = logging.getLogger(__name__)


class DistributedJobExecutor:
    def __init__(
        self,
        *,
        store: DistributedJobRepository,
        registry: JobRegistry,
        artifact_store: JobArtifactStore,
        artifact_root: Path,
        instance_id: str,
        max_workers: int,
        queue_capacity: int,
        lease_seconds: int,
        heartbeat_seconds: int,
        poll_interval_seconds: float,
    ) -> None:
        self.store = store
        self.registry = registry
        self.artifact_store = artifact_store
        self.artifact_root = artifact_root
        self.instance_id = instance_id
        self.max_workers = max_workers
        self.queue_capacity = queue_capacity
        self.lease_seconds = lease_seconds
        self.heartbeat_seconds = heartbeat_seconds
        self.poll_interval_seconds = poll_interval_seconds
        self._stopping = Event()
        self._started = False
        self._lock = Lock()
        self._active: dict[str, Job] = {}
        self._workers: list[Thread] = []
        self._coordinator: Thread | None = None

    @property
    def queue_depth(self) -> int:
        depth = getattr(self.store, "queue_depth", None)
        return int(depth()) if callable(depth) else len(self._active)

    def start(self) -> None:
        with self._lock:
            if self._started:
                return
            self._started = True
            self._stopping.clear()
            self._workers = [
                Thread(target=self._worker, name=f"modelops-db-worker-{index}", daemon=True)
                for index in range(self.max_workers)
            ]
            self._coordinator = Thread(
                target=self._coordination_loop,
                name="modelops-job-coordinator",
                daemon=True,
            )
            for worker in self._workers:
                worker.start()
            self._coordinator.start()

    def submit(self, _job_id: str, _payload: Mapping[str, Any]) -> None:
        if self._stopping.is_set() or not self._started:
            raise RuntimeError("Job executor is not accepting submissions.")
        if self.queue_depth >= self.queue_capacity:
            raise JobQueueFullError("Job queue capacity is full.")

    def shutdown(self, grace_seconds: int) -> None:
        self._stopping.set()
        deadline = perf_counter() + grace_seconds
        for worker in self._workers:
            worker.join(timeout=max(0.0, deadline - perf_counter()))
        if self._coordinator is not None:
            self._coordinator.join(timeout=max(0.0, deadline - perf_counter()))
        with self._lock:
            self._workers = []
            self._coordinator = None
            self._started = False
            record_active_leases("postgres", 0)

    def _worker(self) -> None:
        while not self._stopping.is_set():
            try:
                job = self.store.claim_next(
                    worker_instance_id=self.instance_id,
                    lease_seconds=self.lease_seconds,
                )
                if job is None:
                    self._stopping.wait(self.poll_interval_seconds)
                    continue
                with self._lock:
                    self._active[job.job_id] = job
                record_job_claim("postgres", job.job_type, "claimed")
                write_audit_event(
                    event_type="JOB_CLAIMED",
                    actor_type="system",
                    actor_key_label=self.instance_id,
                    status="running",
                    metadata={"job_type": job.job_type},
                )
                fields = {
                    key: job.payload_metadata.get(key)
                    for key in ("request_id", "correlation_id", "trace_id", "span_id")
                    if job.payload_metadata.get(key)
                }
                with correlation_scope(fields):
                    self._execute(job)
            except (OwnershipConflictError, StateRevisionConflictError) as exc:
                record_ownership_conflict("postgres", "claim")
                logger.warning("Distributed job ownership conflict: %s", exc)
            except Exception:
                logger.exception("Distributed job worker loop failed")
                self._stopping.wait(self.poll_interval_seconds)

    def _execute(self, job: Job) -> None:
        current = [job]
        try:
            created_at = datetime.fromisoformat(job.created_at).astimezone(timezone.utc)
            record_job_queue_wait(
                job.job_type,
                max(0.0, (datetime.now(timezone.utc) - created_at).total_seconds()),
            )
            payload = self.artifact_store.load_payload(job.job_id)
            handler = self.registry.get(job.job_type)
            context = JobExecutionContext(
                job_id=job.job_id,
                attempt_number=job.attempt_count,
                artifact_directory=self.artifact_root / job.job_id,
                _update_progress=lambda value: current.__setitem__(
                    0,
                    self.store.update_progress(
                        job.job_id,
                        value,
                        expected_revision=current[0].state_revision,
                        worker_instance_id=self.instance_id,
                    ),
                ),
                _is_cancel_requested=lambda: self.store.get(job.job_id).cancellation_requested,
                logger=logger,
            )
            context.artifact_directory.mkdir(parents=True, exist_ok=True)
            started = perf_counter()
            result = handler.execute(payload, context)
            checksum = self.artifact_store.put_file(job.job_id, Path(result.artifact_path or ""))
            metadata = {**result.result_metadata, "artifact_checksum": checksum}
            current[0] = self.store.transition(
                job.job_id,
                JobStatus.SUCCEEDED,
                progress=1.0,
                result_metadata=metadata,
                artifact_path=f"modelops-jobs/{job.job_id}/result.json",
                expected_revision=current[0].state_revision,
                worker_instance_id=self.instance_id,
            )
            record_job_state("succeeded")
            record_job_execution(job.job_type, perf_counter() - started)
            write_audit_event(
                event_type="JOB_SUCCEEDED",
                actor_type="system",
                actor_key_label=self.instance_id,
                status="succeeded",
                metadata={"job_type": job.job_type, **metadata},
            )
        except JobCancellationError as exc:
            self.store.transition(
                job.job_id,
                JobStatus.CANCELLED,
                error_code="JOB_CANCELLED",
                error_message=str(exc),
                expected_revision=current[0].state_revision,
                worker_instance_id=self.instance_id,
            )
            record_job_state("cancelled")
        except Exception as exc:
            logger.exception("Distributed background job failed: %s", job.job_id)
            try:
                self.store.transition(
                    job.job_id,
                    JobStatus.FAILED,
                    error_code="JOB_EXECUTION_FAILED",
                    error_message=str(exc)[:500],
                    expected_revision=current[0].state_revision,
                    worker_instance_id=self.instance_id,
                )
                record_job_state("failed")
            except (OwnershipConflictError, StateRevisionConflictError):
                record_revision_conflict("postgres", "failure")
        finally:
            with self._lock:
                self._active.pop(job.job_id, None)
                record_active_leases("postgres", len(self._active))

    def _coordination_loop(self) -> None:
        while not self._stopping.wait(self.heartbeat_seconds):
            with self._lock:
                active = tuple(self._active.values())
            for job in active:
                try:
                    updated = self.store.renew_lease(
                        job_id=job.job_id,
                        worker_instance_id=self.instance_id,
                        lease_seconds=self.lease_seconds,
                    )
                    with self._lock:
                        self._active[job.job_id] = updated
                    record_job_lease_renewal("postgres", "succeeded")
                except OwnershipConflictError:
                    record_job_lease_renewal("postgres", "ownership_lost")
                    logger.warning("Job lease ownership lost: %s", job.job_id)
                except Exception:
                    record_job_lease_renewal("postgres", "failed")
                    record_coordination_error("postgres", "heartbeat")
                    logger.exception("Job heartbeat failed")
            try:
                recovered = self.store.recover_expired_leases(
                    capabilities={
                        job_type: handler.capabilities
                        for job_type in self.registry.list_types()
                        for handler in [self.registry.get(job_type)]
                    }
                )
                if recovered:
                    record_job_lease_recovery("postgres", "recovered")
                    for job_id in recovered:
                        write_audit_event(
                            event_type="JOB_LEASE_EXPIRED",
                            actor_type="system",
                            actor_key_label=self.instance_id,
                            status="recovered",
                            metadata={"job_id": job_id},
                        )
            except Exception:
                record_coordination_error("postgres", "recovery")
                logger.exception("Expired job recovery failed")
