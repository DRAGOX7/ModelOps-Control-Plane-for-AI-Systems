from __future__ import annotations

import ast
import time
from collections.abc import Mapping
from pathlib import Path
from threading import Event
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from modelops.core.config import Settings
from modelops.jobs.contracts import JobExecutionContext, JobHandler
from modelops.jobs.errors import InvalidJobTransitionError, UnknownJobTypeError
from modelops.jobs.models import JobRequest, JobResult, JobStatus
from modelops.jobs.reference import DeterministicBatchInferenceHandler
from modelops.jobs.registry import JobRegistry
from modelops.jobs.service import JobService
from modelops.jobs.store import SQLiteJobStore
from modelops.serving.app import app


def _settings(tmp_path: Path, **overrides: Any) -> Settings:
    settings_factory = cast(Any, Settings)
    return cast(
        Settings,
        settings_factory(
            _env_file=None,
            modelops_api_key="test-api-key",
            modelops_admin_api_key="test-admin-key",
            modelops_job_store_path=str(tmp_path / "jobs.sqlite3"),
            **overrides,
        ),
    )


def _wait_for_status(service: JobService, job_id: str, expected: JobStatus) -> Any:
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        job = service.get(job_id)
        if job.status == expected:
            return job
        time.sleep(0.01)
    raise AssertionError(f"Job did not reach {expected}: {service.get(job_id)}")


def test_registry_rejects_duplicates_and_unknown_types() -> None:
    handler = DeterministicBatchInferenceHandler()
    registry = JobRegistry([handler])
    assert registry.list_types() == ("deterministic_batch_inference",)
    with pytest.raises(Exception, match="already registered"):
        registry.register(handler)
    with pytest.raises(UnknownJobTypeError):
        registry.get("missing")


def test_transition_graph_rejects_terminal_transition(tmp_path: Path) -> None:
    store = SQLiteJobStore(tmp_path / "jobs.sqlite3")
    store.create(job_id="job-1", job_type="reference", payload_metadata={})
    store.transition("job-1", JobStatus.RUNNING)
    store.transition("job-1", JobStatus.SUCCEEDED)
    with pytest.raises(InvalidJobTransitionError):
        store.transition("job-1", JobStatus.RUNNING)


def test_store_persists_and_redacts_payload_metadata(tmp_path: Path) -> None:
    store = SQLiteJobStore(tmp_path / "nested" / "jobs.sqlite3")
    created = store.create(
        job_id="job-1",
        job_type="deterministic_batch_inference",
        payload_metadata={"record_count": 2, "payload_keys": ["records"]},
    )
    reopened = SQLiteJobStore(tmp_path / "nested" / "jobs.sqlite3")
    loaded = reopened.get(created.job_id)
    assert loaded.payload_metadata == {"record_count": 2, "payload_keys": ["records"]}
    assert "secret" not in str(loaded)


def test_reference_job_writes_deterministic_artifact_and_progress(tmp_path: Path) -> None:
    service = JobService(_settings(tmp_path), [DeterministicBatchInferenceHandler()])
    service.start()
    try:
        job = service.submit(
            JobRequest(
                job_type="deterministic_batch_inference",
                payload={"records": [{"x": 1}, {"x": -1}]},
            )
        )
        completed = _wait_for_status(service, job.job_id, JobStatus.SUCCEEDED)
        assert completed.progress == 1
        assert completed.result_metadata["result_count"] == 2
        assert Path(completed.artifact_path or "").is_file()
    finally:
        service.shutdown()


def test_reference_job_accepts_numeric_array_rows(tmp_path: Path) -> None:
    service = JobService(_settings(tmp_path), [DeterministicBatchInferenceHandler()])
    service.start()
    try:
        job = service.submit(
            JobRequest(
                job_type="deterministic_batch_inference",
                payload={"records": [[1, 2, 3], [4, 5, 6], [7, 8, 9]]},
            )
        )
        completed = _wait_for_status(service, job.job_id, JobStatus.SUCCEEDED)
        assert completed.result_metadata["result_count"] == 3
        assert completed.result_metadata["artifact_checksum"]
    finally:
        service.shutdown()


class BlockingHandler(JobHandler):
    job_type = "blocking"

    def __init__(self) -> None:
        self.started = Event()
        self.release = Event()
        self.finished = Event()

    def validate_payload(self, payload: Mapping[str, Any]) -> Mapping[str, Any]:
        return dict(payload)

    def execute(self, payload: Mapping[str, Any], context: JobExecutionContext) -> JobResult:
        self.started.set()
        while not self.release.is_set():
            context.raise_if_cancelled()
            time.sleep(0.01)
        self.finished.set()
        return JobResult(result_metadata={})


def test_shutdown_marks_queued_jobs_as_failed(tmp_path: Path) -> None:
    handler = BlockingHandler()
    settings = _settings(
        tmp_path,
        modelops_job_max_workers=1,
        modelops_job_queue_capacity=1,
        modelops_job_shutdown_grace_seconds=1,
    )
    service = JobService(settings, [handler])
    service.start()
    first = service.submit(JobRequest(job_type="blocking", payload={}))
    assert handler.started.wait(timeout=1)
    queued = service.submit(JobRequest(job_type="blocking", payload={}))

    worker = service.executor._workers[0]
    try:
        service.shutdown()
        assert service.get(queued.job_id).status == JobStatus.FAILED
        assert service.get(queued.job_id).error_code == "WORKER_SHUTDOWN_NOT_EXECUTED"
        assert service.get(first.job_id).status == JobStatus.RUNNING
    finally:
        handler.release.set()
        assert handler.finished.wait(timeout=1)
        worker.join(timeout=1)


def test_running_job_supports_cooperative_cancellation(tmp_path: Path) -> None:
    handler = BlockingHandler()
    service = JobService(_settings(tmp_path), [handler])
    service.start()
    try:
        job = service.submit(JobRequest(job_type="blocking", payload={}))
        assert handler.started.wait(timeout=1)
        assert service.cancel(job.job_id).status == JobStatus.CANCEL_REQUESTED
        assert (
            _wait_for_status(service, job.job_id, JobStatus.CANCELLED).error_code == "JOB_CANCELLED"
        )
    finally:
        service.shutdown()


def test_job_api_submission_and_result(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    service = JobService(_settings(tmp_path), [DeterministicBatchInferenceHandler()])
    service.start()
    monkeypatch.setattr("modelops.serving.job_routes.get_job_service", lambda: service)
    monkeypatch.setenv("MODELOPS_API_KEY", "test-api-key")
    monkeypatch.setenv("MODELOPS_ADMIN_API_KEY", "test-admin-key")
    from modelops.core.config import get_settings

    get_settings.cache_clear()
    try:
        with TestClient(app) as client:
            response = client.post(
                "/v1/jobs",
                headers={"X-API-Key": "test-api-key"},
                json={
                    "job_type": "deterministic_batch_inference",
                    "payload": {"records": [{"x": 2}]},
                },
            )
            assert response.status_code == 202
            job_id = response.json()["job_id"]
            _wait_for_status(service, job_id, JobStatus.SUCCEEDED)
            result = client.get(f"/v1/jobs/{job_id}/result", headers={"X-API-Key": "test-api-key"})
            assert result.status_code == 200
            assert result.json()["result_metadata"]["result_count"] == 1
            assert (
                client.get("/v1/jobs/missing", headers={"X-API-Key": "test-api-key"}).status_code
                == 404
            )
    finally:
        service.shutdown()
        get_settings.cache_clear()


def test_generic_jobs_package_has_no_task_imports() -> None:
    package = Path(__file__).parents[2] / "src" / "modelops" / "jobs"
    for path in package.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imports = [
            node for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))
        ]
        assert all("modelops.tasks" not in ast.unparse(node) for node in imports)
