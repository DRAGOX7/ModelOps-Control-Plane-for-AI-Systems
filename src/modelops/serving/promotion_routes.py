"""Product API routes for policy-controlled model promotion."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Path, Query, Request, status
from pydantic import BaseModel, Field, field_validator

from modelops.audit.logger import hash_actor_key
from modelops.core.config import get_settings
from modelops.promotion.errors import (
    PromotionDecisionNotFoundError,
    PromotionExecutionError,
    PromotionManualApprovalError,
    UnknownPromotionPolicyError,
)
from modelops.promotion.models import (
    ManualApproval,
    PromotionDecision,
    PromotionDecisionStatus,
    PromotionRequest,
)
from modelops.security.identities import SecurityContext
from modelops.security.permissions import Permission
from modelops.serving.auth import require_permission
from modelops.serving.errors import (
    api_error,
    promotion_decision_not_found_error,
    promotion_execution_failed_error,
    promotion_manual_approval_required_error,
    promotion_policy_not_found_error,
)
from modelops.serving.job_composition import get_job_service
from modelops.serving.promotion_composition import get_promotion_service

router = APIRouter(prefix="/v1/models/{model_name}/promotion")
EvaluateDependency = Depends(require_permission(Permission.MODELS_PROMOTE_EVALUATE))
ExecuteDependency = Depends(require_permission(Permission.MODELS_PROMOTE_EXECUTE))
ReadDependency = Depends(require_permission(Permission.MODELS_READ))


class PromotionEvaluateRequest(BaseModel):
    candidate_version: str = Field(min_length=1, max_length=100)
    source_alias: Literal["candidate", "staging"]
    target_alias: Literal["staging", "champion"]
    policy_id: str | None = Field(default=None, min_length=1, max_length=100)

    @field_validator("candidate_version")
    @classmethod
    def normalize_version(cls, value: str) -> str:
        return value.strip()


class ManualApprovalRequest(BaseModel):
    approved_by: str | None = Field(default=None, max_length=200)
    reason: str = Field(min_length=1, max_length=1000)

    @field_validator("reason")
    @classmethod
    def normalize_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Value must not be empty.")
        return value


class PromotionExecuteRequest(BaseModel):
    decision_id: str = Field(min_length=1, max_length=100)
    manual_approval: ManualApprovalRequest | None = None


class PromotionDecisionResponse(BaseModel):
    decision_id: str
    model_name: str
    candidate_version: str
    source_alias: str
    target_alias: str
    policy_id: str
    policy_version: str
    status: PromotionDecisionStatus
    reasons: list[str]
    rules: list[dict[str, object]]
    evidence: dict[str, object]
    evidence_fingerprint: str
    registry_state_fingerprint: str
    current_target_version: str | None
    evaluated_at: str
    execution_status: str | None


class PromotionDecisionListResponse(BaseModel):
    decisions: list[PromotionDecisionResponse]
    offset: int
    limit: int


class PromotionExecuteResponse(BaseModel):
    decision_id: str
    job_id: str
    status: str


def _identity(request: Request) -> str:
    context = getattr(request.state, "security_context", None)
    if isinstance(context, SecurityContext) and not context.legacy:
        return context.principal_id
    actor_key = request.headers.get("x-api-key")
    return hash_actor_key(actor_key) if actor_key else "unknown"


def _response(decision: PromotionDecision) -> PromotionDecisionResponse:
    return PromotionDecisionResponse(
        decision_id=decision.decision_id,
        model_name=decision.request.model_name,
        candidate_version=decision.request.candidate_version,
        source_alias=decision.request.source_alias,
        target_alias=decision.request.target_alias,
        policy_id=decision.request.policy_id,
        policy_version=decision.policy_version,
        status=decision.status,
        reasons=list(decision.reasons),
        rules=[rule.__dict__ for rule in decision.rules],
        evidence=decision.evidence.to_dict(),
        evidence_fingerprint=decision.evidence_fingerprint,
        registry_state_fingerprint=decision.registry_state_fingerprint,
        current_target_version=decision.current_target_version,
        evaluated_at=decision.evaluated_at,
        execution_status=decision.execution_status.value if decision.execution_status else None,
    )


@router.post(
    "/evaluate", response_model=PromotionDecisionResponse, dependencies=[EvaluateDependency]
)
def evaluate_promotion(
    request: Request,
    body: PromotionEvaluateRequest,
    model_name: str = Path(min_length=1, max_length=200),
) -> PromotionDecisionResponse:
    settings = get_settings()
    if model_name != settings.model_name:
        raise api_error(404, "MODEL_NOT_FOUND", "Configured model was not found.")
    policy_id = body.policy_id or settings.modelops_promotion_policy_id
    try:
        decision = get_promotion_service().evaluate(
            PromotionRequest(
                model_name=model_name,
                candidate_version=body.candidate_version,
                source_alias=body.source_alias,
                target_alias=body.target_alias,
                policy_id=policy_id,
            ),
            requester_identity=_identity(request),
        )
    except UnknownPromotionPolicyError as exc:
        raise promotion_policy_not_found_error(policy_id) from exc
    except Exception as exc:
        raise promotion_execution_failed_error("Promotion policy evaluation failed.") from exc
    return _response(decision)


@router.post(
    "/execute",
    response_model=PromotionExecuteResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[ExecuteDependency],
)
def execute_promotion(
    request: Request,
    body: PromotionExecuteRequest,
    model_name: str = Path(min_length=1, max_length=200),
) -> PromotionExecuteResponse:
    if model_name != get_settings().model_name:
        raise api_error(404, "MODEL_NOT_FOUND", "Configured model was not found.")
    context = getattr(request.state, "security_context", None)
    approver_identity = (
        context.principal_id
        if isinstance(context, SecurityContext) and not context.legacy
        else body.manual_approval.approved_by or ""
        if body.manual_approval
        else ""
    )
    approval = (
        ManualApproval(
            approved_by=approver_identity,
            reason=body.manual_approval.reason,
        )
        if body.manual_approval
        else None
    )
    try:
        job = get_promotion_service().enqueue_execution(
            body.decision_id,
            manual_approval=approval,
            job_service=get_job_service(),
            actor_key=request.headers.get("x-api-key"),
            actor_principal_id=(
                context.principal_id
                if isinstance(context, SecurityContext) and not context.legacy
                else None
            ),
        )
    except PromotionDecisionNotFoundError as exc:
        raise promotion_decision_not_found_error(body.decision_id) from exc
    except PromotionManualApprovalError as exc:
        raise promotion_manual_approval_required_error(str(exc)) from exc
    except PromotionExecutionError as exc:
        raise promotion_execution_failed_error(str(exc)) from exc
    return PromotionExecuteResponse(
        decision_id=body.decision_id, job_id=job.job_id, status=job.status.value
    )


@router.get(
    "/decisions", response_model=PromotionDecisionListResponse, dependencies=[ReadDependency]
)
def list_promotion_decisions(
    offset: int = Query(default=0, ge=0, le=100_000),
    limit: int = Query(default=50, ge=1, le=200),
) -> PromotionDecisionListResponse:
    decisions = get_promotion_service().store.list(offset=offset, limit=limit)
    return PromotionDecisionListResponse(
        decisions=[_response(decision) for decision in decisions], offset=offset, limit=limit
    )


@router.get(
    "/decisions/{decision_id}",
    response_model=PromotionDecisionResponse,
    dependencies=[ReadDependency],
)
def get_promotion_decision(
    decision_id: str = Path(min_length=1, max_length=100),
) -> PromotionDecisionResponse:
    try:
        return _response(get_promotion_service().store.get(decision_id))
    except PromotionDecisionNotFoundError as exc:
        raise promotion_decision_not_found_error(decision_id) from exc
