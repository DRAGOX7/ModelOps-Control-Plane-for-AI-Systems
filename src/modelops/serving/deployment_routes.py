"""Protected deployment release and rollback API."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Path, Query, Request
from pydantic import BaseModel, Field

from modelops.deployment.errors import (
    DeploymentStateStaleError,
    ReleaseNotFoundError,
    RollbackBlockedError,
    RollbackPlanNotFoundError,
)
from modelops.deployment.models import CompatibilityStatus, DeploymentRelease, RollbackPlan
from modelops.jobs.models import JobRequest
from modelops.security.identities import SecurityContext
from modelops.security.permissions import Permission
from modelops.serving.auth import require_permission
from modelops.serving.deployment_composition import get_deployment_service
from modelops.serving.errors import api_error
from modelops.serving.job_composition import get_job_service

router = APIRouter(prefix="/v1/admin/deployments")
DeploymentsReadDependency = Depends(require_permission(Permission.DEPLOYMENTS_READ))
RollbackPlanDependency = Depends(require_permission(Permission.DEPLOYMENTS_ROLLBACK_PLAN))
RollbackExecuteDependency = Depends(require_permission(Permission.DEPLOYMENTS_ROLLBACK_EXECUTE))


class RollbackPlanRequest(BaseModel):
    target_release_id: str = Field(min_length=1, max_length=200)
    reason: str = Field(min_length=1, max_length=1000)
    current_release_id: str | None = Field(default=None, max_length=200)
    expected_source_fingerprint: str | None = Field(default=None, max_length=128)
    backup_id: str | None = Field(default=None, max_length=200)
    backup_available: bool = False
    image_available: bool = True
    signature_verified: bool = True
    compatibility_status: CompatibilityStatus = CompatibilityStatus.UNKNOWN
    compatibility_reasons: list[str] = Field(default_factory=list, max_length=20)
    dry_run: bool = True


class RollbackExecuteRequest(BaseModel):
    rollback_id: str = Field(min_length=1, max_length=100)
    approval_principal_id: str | None = Field(default=None, max_length=200)


class ReleaseResponse(BaseModel):
    release_id: str
    git_sha: str
    image_digest: str
    application_version: str
    compose_checksum: str
    environment_fingerprint: str
    openapi_version: str
    openapi_path_count: int
    database_schema_version: str
    identity_schema_version: str
    state_schema_version: str
    deployment_timestamp: str
    deployer_identity: str
    verification_result: str
    backup_id: str | None
    previous_release_id: str | None
    rollback_eligibility: str
    revision: int
    fingerprint_digest: str


class ReleaseListResponse(BaseModel):
    releases: list[ReleaseResponse]
    offset: int
    limit: int


class RollbackStepResponse(BaseModel):
    name: str
    scope: str
    checkpoint: str
    description: str
    mutating: bool


class RollbackPlanResponse(BaseModel):
    rollback_id: str
    environment: str
    source_release_id: str
    target_release_id: str
    source_fingerprint: str
    target_fingerprint: str
    requester_identity: str
    reason: str
    status: str
    compatibility_status: str
    preconditions: list[dict[str, Any]]
    steps: list[RollbackStepResponse]
    plan_fingerprint: str
    backup_id: str | None
    revision: int
    created_at: str
    dry_run: bool


class RollbackStatusResponse(BaseModel):
    rollback_id: str
    status: str
    target_release_id: str
    completed_checkpoints: list[str]
    failed_step: str | None
    diagnostics: list[str]
    checkpoints: list[dict[str, str]]
    manual_intervention_required: bool


def _release_response(release: DeploymentRelease) -> ReleaseResponse:
    return ReleaseResponse(
        **{
            key: getattr(release, key)
            for key in ReleaseResponse.model_fields
            if key != "fingerprint_digest"
        },
        fingerprint_digest=release.fingerprint.digest,
    )


def _plan_response(plan: RollbackPlan) -> RollbackPlanResponse:
    return RollbackPlanResponse(
        rollback_id=plan.rollback_id,
        environment=plan.environment,
        source_release_id=plan.source_release_id,
        target_release_id=plan.target_release_id,
        source_fingerprint=plan.source_fingerprint,
        target_fingerprint=plan.target_fingerprint,
        requester_identity=plan.requester_identity,
        reason=plan.reason,
        status=plan.status.value,
        compatibility_status=plan.compatibility_status.value,
        preconditions=[item.__dict__ for item in plan.preconditions],
        steps=[
            RollbackStepResponse(
                name=item.name,
                scope=item.scope.value,
                checkpoint=item.checkpoint,
                description=item.description,
                mutating=item.mutating,
            )
            for item in plan.steps
        ],
        plan_fingerprint=plan.plan_fingerprint,
        backup_id=plan.backup_id,
        revision=plan.revision,
        created_at=plan.created_at,
        dry_run=plan.dry_run,
    )


def _requester(request: Request) -> str:
    context = getattr(request.state, "security_context", None)
    if isinstance(context, SecurityContext):
        return context.principal_id
    return "unknown"


@router.get(
    "/releases", response_model=ReleaseListResponse, dependencies=[DeploymentsReadDependency]
)
def list_releases(
    offset: int = Query(default=0, ge=0, le=100_000),
    limit: int = Query(default=50, ge=1, le=200),
) -> ReleaseListResponse:
    releases = get_deployment_service().list_releases(offset=offset, limit=limit)
    return ReleaseListResponse(
        releases=[_release_response(release) for release in releases], offset=offset, limit=limit
    )


@router.get(
    "/releases/{release_id}",
    response_model=ReleaseResponse,
    dependencies=[DeploymentsReadDependency],
)
def get_release(release_id: str = Path(min_length=1, max_length=200)) -> ReleaseResponse:
    try:
        return _release_response(get_deployment_service().get_release(release_id))
    except ReleaseNotFoundError as exc:
        raise api_error(404, "RELEASE_NOT_FOUND", "Deployment release was not found.") from exc


@router.post(
    "/rollback/plan", response_model=RollbackPlanResponse, dependencies=[RollbackPlanDependency]
)
def plan_rollback(request: Request, body: RollbackPlanRequest) -> RollbackPlanResponse:
    try:
        plan = get_deployment_service().plan_rollback(
            target_release_id=body.target_release_id,
            reason=body.reason,
            requester_identity=_requester(request),
            current_release_id=body.current_release_id,
            expected_source_fingerprint=body.expected_source_fingerprint,
            backup_id=body.backup_id,
            backup_available=body.backup_available,
            image_available=body.image_available,
            signature_verified=body.signature_verified,
            compatibility_status=body.compatibility_status,
            compatibility_reasons=tuple(body.compatibility_reasons),
            dry_run=body.dry_run,
        )
        return _plan_response(plan)
    except ReleaseNotFoundError as exc:
        raise api_error(404, "RELEASE_NOT_FOUND", "Deployment release was not found.") from exc
    except DeploymentStateStaleError as exc:
        raise api_error(409, "DEPLOYMENT_STATE_STALE", str(exc)) from exc
    except RollbackBlockedError as exc:
        raise api_error(409, "ROLLBACK_BLOCKED", str(exc)) from exc
    except ValueError as exc:
        raise api_error(422, "VALIDATION_ERROR", str(exc)) from exc


@router.post("/rollback/execute", status_code=202, dependencies=[RollbackExecuteDependency])
def execute_rollback(request: Request, body: RollbackExecuteRequest) -> dict[str, object]:
    requester = _requester(request)
    try:
        get_deployment_service().get_plan(body.rollback_id)
        job = get_job_service().submit(
            JobRequest(
                job_type="deployment_rollback",
                payload={
                    "rollback_id": body.rollback_id,
                    "requester_identity": requester,
                    "approval_principal_id": body.approval_principal_id,
                },
            ),
            actor_principal_id=requester,
        )
    except RollbackPlanNotFoundError as exc:
        raise api_error(404, "ROLLBACK_NOT_FOUND", str(exc)) from exc
    except ValueError as exc:
        raise api_error(422, "VALIDATION_ERROR", str(exc)) from exc
    return {"job_id": job.job_id, "rollback_id": body.rollback_id, "status": job.status.value}


@router.get(
    "/rollback/{rollback_id}",
    response_model=RollbackStatusResponse,
    dependencies=[DeploymentsReadDependency],
)
def rollback_status(
    rollback_id: str = Path(min_length=1, max_length=100),
) -> RollbackStatusResponse:
    service = get_deployment_service()
    try:
        plan = service.get_plan(rollback_id)
    except RollbackPlanNotFoundError as exc:
        raise api_error(404, "ROLLBACK_NOT_FOUND", str(exc)) from exc
    result = service.repository.get_result(rollback_id)
    checkpoints = service.checkpoints(rollback_id)
    return RollbackStatusResponse(
        rollback_id=rollback_id,
        status=result.status.value if result else plan.status.value,
        target_release_id=plan.target_release_id,
        completed_checkpoints=list(result.completed_checkpoints) if result else [],
        failed_step=result.failed_step if result else None,
        diagnostics=list(result.diagnostics) if result else [],
        checkpoints=checkpoints,
        manual_intervention_required=result.manual_intervention_required if result else False,
    )
