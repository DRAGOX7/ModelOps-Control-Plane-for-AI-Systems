"""Versioned API routes for local background jobs."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, Path, Query, Request
from pydantic import BaseModel, Field

from modelops.jobs.errors import (
    InvalidJobTransitionError,
    JobError,
    JobNotFoundError,
    JobQueueFullError,
    UnknownJobTypeError,
)
from modelops.jobs.models import Job, JobRequest, JobStatus
from modelops.security.permissions import Permission
from modelops.serving.auth import require_permission
from modelops.serving.errors import (
    ApiErrorCode,
    api_error,
    job_cancellation_failed_error,
    job_not_found_error,
    job_queue_full_error,
    job_store_unavailable_error,
)
from modelops.serving.job_composition import get_job_service
from modelops.serving.security_composition import get_authorization_service

router = APIRouter(prefix="/v1/jobs")
JobsCreateDependency = Depends(require_permission(Permission.JOBS_CREATE))
JobsReadDependency = Depends(require_permission(Permission.JOBS_READ))
JobsCancelDependency = Depends(require_permission(Permission.JOBS_CANCEL))


class JobSubmissionRequest(BaseModel):
    job_type: str = Field(min_length=1, max_length=100)
    payload: dict[str, Any] = Field(default_factory=dict)


class JobResponse(BaseModel):
    job_id: str
    job_type: str
    status: JobStatus
    created_at: str
    started_at: str | None
    completed_at: str | None
    progress: float
    attempt_count: int
    payload_metadata: dict[str, Any]
    error_code: str | None
    error_message: str | None
    result_metadata: dict[str, Any]
    worker_instance_id: str | None = None
    attempt: int | None = None
    lease_expires_at: str | None = None
    state_revision: int | None = None
    owner_principal_id: str | None = None
    links: dict[str, str]


class JobListResponse(BaseModel):
    jobs: list[JobResponse]
    offset: int
    limit: int


class JobResultResponse(BaseModel):
    job_id: str
    job_type: str
    status: JobStatus
    result_metadata: dict[str, Any]
    artifact_available: bool
    result: dict[str, Any] | None = None


def _response(job: Job) -> JobResponse:
    return JobResponse(
        job_id=job.job_id,
        job_type=job.job_type,
        status=job.status,
        created_at=job.created_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
        progress=job.progress,
        attempt_count=job.attempt_count,
        payload_metadata=job.payload_metadata,
        error_code=job.error_code,
        error_message=job.error_message,
        result_metadata=job.result_metadata,
        worker_instance_id=job.worker_instance_id,
        attempt=job.attempt_count,
        lease_expires_at=job.lease_expires_at,
        state_revision=job.state_revision,
        owner_principal_id=job.owner_principal_id,
        links={
            "status": f"/v1/jobs/{job.job_id}",
            "result": f"/v1/jobs/{job.job_id}/result",
        },
    )


@router.post("", response_model=JobResponse, status_code=202, dependencies=[JobsCreateDependency])
def submit_job(request: Request, submission: JobSubmissionRequest) -> JobResponse:
    context = getattr(request.state, "security_context", None)
    if submission.job_type == "model_promotion" and context is not None:
        decision = get_authorization_service().decide(
            context,
            Permission.MODELS_PROMOTE_EXECUTE,
        )
        if not decision.allowed:
            from modelops.serving.errors import authorization_failed_error, permission_denied_error

            raise (
                authorization_failed_error()
                if context.legacy
                else permission_denied_error("Model promotion execution permission is required.")
            )
    try:
        job = get_job_service().submit(
            JobRequest(job_type=submission.job_type, payload=submission.payload),
            actor_key=request.headers.get("x-api-key"),
            actor_principal_id=context.principal_id
            if context is not None and not context.legacy
            else None,
        )
    except JobQueueFullError as exc:
        raise job_queue_full_error() from exc
    except (UnknownJobTypeError, ValueError) as exc:
        raise api_error(
            422,
            ApiErrorCode.VALIDATION_ERROR,
            "Background job request is invalid.",
        ) from exc
    except JobError as exc:
        raise job_store_unavailable_error() from exc
    return _response(job)


@router.get("", response_model=JobListResponse, dependencies=[JobsReadDependency])
def list_jobs(
    request: Request,
    offset: int = Query(default=0, ge=0, le=100_000),
    limit: int = Query(default=50, ge=1, le=200),
) -> JobListResponse:
    try:
        context = getattr(request.state, "security_context", None)
        owner_id = None
        if context is not None and not context.legacy:
            is_admin = get_authorization_service().decide(context, Permission.JOBS_ADMIN).allowed
            if not is_admin:
                owner_id = context.principal_id
        jobs = get_job_service().list(offset=offset, limit=limit, owner_principal_id=owner_id)
    except Exception as exc:
        raise job_store_unavailable_error() from exc
    return JobListResponse(jobs=[_response(job) for job in jobs], offset=offset, limit=limit)


@router.get("/{job_id}", response_model=JobResponse, dependencies=[JobsReadDependency])
def get_job(request: Request, job_id: str = Path(min_length=1, max_length=100)) -> JobResponse:
    try:
        job = get_job_service().get(job_id)
        context = getattr(request.state, "security_context", None)
        if (
            context is not None
            and not context.legacy
            and job.owner_principal_id
            not in {
                context.principal_id,
            }
        ):
            if not get_authorization_service().decide(context, Permission.JOBS_ADMIN).allowed:
                raise JobNotFoundError("Job not found.")
        return _response(job)
    except JobNotFoundError as exc:
        raise job_not_found_error(job_id) from exc


@router.post("/{job_id}/cancel", response_model=JobResponse, dependencies=[JobsCancelDependency])
def cancel_job(request: Request, job_id: str = Path(min_length=1, max_length=100)) -> JobResponse:
    try:
        job = get_job_service().get(job_id)
        context = getattr(request.state, "security_context", None)
        if (
            context is not None
            and not context.legacy
            and job.owner_principal_id
            not in {
                context.principal_id,
            }
            and not get_authorization_service().decide(context, Permission.JOBS_ADMIN).allowed
        ):
            raise JobNotFoundError("Job not found.")
        job = get_job_service().cancel(
            job_id,
            actor_key=request.headers.get("x-api-key"),
            actor_principal_id=context.principal_id
            if context is not None and not context.legacy
            else None,
        )
    except JobNotFoundError as exc:
        raise job_not_found_error(job_id) from exc
    except InvalidJobTransitionError as exc:
        raise job_cancellation_failed_error(str(exc)) from exc
    return _response(job)


@router.get("/{job_id}/result", response_model=JobResultResponse, dependencies=[JobsReadDependency])
def job_result(
    request: Request, job_id: str = Path(min_length=1, max_length=100)
) -> JobResultResponse:
    try:
        job = get_job_service().get(job_id)
        context = getattr(request.state, "security_context", None)
        if (
            context is not None
            and not context.legacy
            and job.owner_principal_id
            not in {
                context.principal_id,
            }
            and not get_authorization_service().decide(context, Permission.JOBS_ADMIN).allowed
        ):
            raise JobNotFoundError("Job not found.")
    except JobNotFoundError as exc:
        raise job_not_found_error(job_id) from exc

    result: dict[str, Any] | None = None
    artifact_available = False
    if job.artifact_path:
        try:
            result = get_job_service().read_result(job.job_id)
            artifact_available = result is not None
        except (OSError, UnicodeError, json.JSONDecodeError):
            result = None
    return JobResultResponse(
        job_id=job.job_id,
        job_type=job.job_type,
        status=job.status,
        result_metadata=job.result_metadata,
        artifact_available=artifact_available,
        result=result,
    )
