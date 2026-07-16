"""Bounded worker executor with cooperative cancellation."""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from queue import Empty, Full, Queue
from threading import Event, Lock, Thread
from time import perf_counter
from typing import Any

from modelops.audit.logger import write_audit_event
from modelops.core.correlation import correlation_scope
from modelops.jobs.contracts import JobExecutionContext
from modelops.jobs.errors import JobCancellationError, JobQueueFullError
from modelops.jobs.models import JobStatus
from modelops.jobs.registry import JobRegistry
from modelops.persistence.contracts import JobRepository
from modelops.serving.metrics import (
    record_job_execution,
    record_job_queue_depth,
    record_job_queue_wait,
    record_job_state,
)

logger = logging.getLogger(__name__)


class BoundedJobExecutor:
    def __init__(
        self,
        *,
        store: JobRepository,
        registry: JobRegistry,
        artifact_root: Path,
        max_workers: int,
        queue_capacity: int,
    ) -> None:
        self.store = store
        self.registry = registry
        self.artifact_root = artifact_root
        self._queue: Queue[tuple[str, Mapping[str, Any]]] = Queue(maxsize=queue_capacity)
        self._max_workers = max_workers
        self._workers: list[Thread] = []
        self._stopping = Event()
        self._started = False
        self._lock = Lock()

    @property
    def queue_depth(self) -> int:
        return self._queue.qsize()

    def start(self, queued_job_ids: list[str] | None = None) -> None:
        with self._lock:
            if self._started:
                return
            self._started = True
            self._stopping.clear()
            self._workers = [
                Thread(target=self._worker, name=f"modelops-job-worker-{index}")
                for index in range(self._max_workers)
            ]
            for worker in self._workers:
                worker.start()
        for job_id in queued_job_ids or []:
            try:
                self._queue.put_nowait((job_id, {}))
            except Full:
                logger.error("Recovered job queue capacity was exceeded for %s", job_id)
                break

    def submit(self, job_id: str, payload: Mapping[str, Any]) -> None:
        if self._stopping.is_set() or not self._started:
            raise RuntimeError("Job executor is not accepting submissions.")
        try:
            self._queue.put_nowait((job_id, payload))
            record_job_queue_depth(self._queue.qsize())
        except Full as exc:
            raise JobQueueFullError("Job queue capacity is full.") from exc

    def shutdown(self, grace_seconds: int) -> None:
        self._stopping.set()
        deadline = perf_counter() + grace_seconds
        for worker in self._workers:
            remaining = max(0.0, deadline - perf_counter())
            worker.join(timeout=remaining)
        alive = [worker.name for worker in self._workers if worker.is_alive()]
        if alive:
            logger.warning("Job workers exceeded shutdown grace period: %s", alive)
        self._fail_queued_jobs()
        with self._lock:
            self._started = False
            self._workers = []

    def _fail_queued_jobs(self) -> None:
        while True:
            try:
                job_id, _payload = self._queue.get_nowait()
            except Empty:
                return
            try:
                self.store.transition(
                    job_id,
                    JobStatus.FAILED,
                    error_code="WORKER_SHUTDOWN_NOT_EXECUTED",
                    error_message="Job was queued when the worker executor shut down.",
                )
                record_job_state("failed")
                write_audit_event(
                    event_type="JOB_FAILED",
                    actor_type="system",
                    actor_key_label="job-worker",
                    status="failed",
                    reason="Job was not executed before worker shutdown.",
                )
            except Exception:
                logger.exception("Failed to persist queued job shutdown failure: %s", job_id)
            finally:
                record_job_queue_depth(self._queue.qsize())
                self._queue.task_done()

    def _worker(self) -> None:
        while not self._stopping.is_set():
            try:
                job_id, payload = self._queue.get(timeout=0.1)
            except Empty:
                continue
            try:
                job = self.store.get(job_id)
                fields = {
                    key: job.payload_metadata.get(key)
                    for key in ("request_id", "correlation_id", "trace_id", "span_id")
                    if job.payload_metadata.get(key)
                }
                with correlation_scope(fields):
                    self._execute(job_id, payload)
            finally:
                record_job_queue_depth(self._queue.qsize())
                self._queue.task_done()

    def _execute(self, job_id: str, payload: Mapping[str, Any]) -> None:
        try:
            job = self.store.get(job_id)
            if job.status != JobStatus.QUEUED:
                return
            job = self.store.transition(job_id, JobStatus.RUNNING)
            created_at = datetime.fromisoformat(job.created_at).astimezone(timezone.utc)
            record_job_queue_wait(
                job.job_type,
                max(0.0, (datetime.now(timezone.utc) - created_at).total_seconds()),
            )
            record_job_state("running")
            write_audit_event(
                event_type="JOB_STARTED",
                actor_type="system",
                actor_key_label="job-worker",
                status="running",
                metadata={"job_type": job.job_type},
            )
            handler = self.registry.get(job.job_type)
            context = JobExecutionContext(
                job_id=job.job_id,
                attempt_number=job.attempt_count,
                artifact_directory=self.artifact_root / job.job_id,
                _update_progress=lambda value: self.store.update_progress(job_id, value),
                _is_cancel_requested=lambda: self.store.get(job_id).cancellation_requested,
                logger=logger,
            )
            context.artifact_directory.mkdir(parents=True, exist_ok=True)
            started = perf_counter()
            result = handler.execute(payload, context)
            self.store.transition(
                job_id,
                JobStatus.SUCCEEDED,
                progress=1.0,
                result_metadata=result.result_metadata,
                artifact_path=result.artifact_path,
            )
            record_job_state("succeeded")
            record_job_execution(job.job_type, perf_counter() - started)
            write_audit_event(
                event_type="JOB_SUCCEEDED",
                actor_type="system",
                actor_key_label="job-worker",
                status="succeeded",
                metadata={"job_type": job.job_type, **result.result_metadata},
            )
        except JobCancellationError as exc:
            self.store.transition(
                job_id,
                JobStatus.CANCELLED,
                error_code="JOB_CANCELLED",
                error_message=str(exc),
            )
            record_job_state("cancelled")
            write_audit_event(
                event_type="JOB_CANCELLED",
                actor_type="system",
                actor_key_label="job-worker",
                status="cancelled",
            )
        except Exception as exc:
            logger.exception("Background job failed: %s", job_id)
            try:
                self.store.transition(
                    job_id,
                    JobStatus.FAILED,
                    error_code="JOB_EXECUTION_FAILED",
                    error_message=str(exc)[:500],
                )
                record_job_state("failed")
                write_audit_event(
                    event_type="JOB_FAILED",
                    actor_type="system",
                    actor_key_label="job-worker",
                    status="failed",
                    reason="Background job execution failed.",
                )
            except Exception:
                logger.exception("Failed to persist background job failure: %s", job_id)


def write_json_artifact(path: Path, payload: Mapping[str, Any]) -> str:
    """Write a deterministic JSON artifact and return its SHA-256 checksum."""
    path.parent.mkdir(parents=True, exist_ok=True)
    content = (json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    path.write_bytes(content)
    return hashlib.sha256(content).hexdigest()
