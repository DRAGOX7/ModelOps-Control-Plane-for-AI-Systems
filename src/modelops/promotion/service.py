"""Evaluation, stale-checking, and controlled alias execution."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timezone
from time import perf_counter
from typing import Any
from uuid import uuid4

from modelops.audit.logger import write_audit_event
from modelops.jobs.models import Job, JobRequest
from modelops.jobs.service import JobService
from modelops.persistence.contracts import CoordinationRepository, PromotionDecisionRepository
from modelops.promotion.contracts import PromotionPolicyRegistry
from modelops.promotion.errors import (
    PromotionDecisionStaleError,
    PromotionExecutionError,
    PromotionManualApprovalError,
)
from modelops.promotion.evidence import PromotionEvidenceCollector
from modelops.promotion.models import (
    ManualApproval,
    PromotionContext,
    PromotionDecision,
    PromotionDecisionStatus,
    PromotionExecutionResult,
    PromotionExecutionStatus,
    PromotionRequest,
)
from modelops.promotion.registry import PromotionRegistry
from modelops.serving.metrics import (
    record_promotion_evaluation,
    record_promotion_execution,
    record_promotion_lock,
)

logger = logging.getLogger(__name__)


class PromotionService:
    def __init__(
        self,
        *,
        policies: PromotionPolicyRegistry,
        registry: PromotionRegistry,
        evidence: PromotionEvidenceCollector,
        store: PromotionDecisionRepository,
        reload_callback: Callable[[], Any] | None = None,
        separation_of_duties: bool = True,
        coordination: CoordinationRepository | None = None,
        instance_id: str = "modelops-local",
        promotion_lock_seconds: int = 60,
    ) -> None:
        self.policies = policies
        self.registry = registry
        self.evidence = evidence
        self.store = store
        self.reload_callback = reload_callback
        self.separation_of_duties = separation_of_duties
        self.coordination = coordination
        self.instance_id = instance_id
        self.promotion_lock_seconds = promotion_lock_seconds

    def evaluate(self, request: PromotionRequest, *, requester_identity: str) -> PromotionDecision:
        started = perf_counter()
        policy = self.policies.get(request.policy_id)
        if request.source_alias not in {"candidate", "staging"} or request.target_alias not in {
            "staging",
            "champion",
        }:
            raise PromotionExecutionError(
                "Only candidate-to-staging and staging-to-champion transitions are allowed."
            )
        evidence = self.evidence.collect(request)
        alias_state = self.registry.alias_state(request.model_name, ("staging", "champion"))
        decision = policy.evaluate(
            PromotionContext(
                request=request,
                evidence=evidence,
                current_target_version=self.registry.alias_version(
                    request.model_name, request.target_alias
                ),
                registry_state_fingerprint=alias_state.fingerprint(),
                evaluated_at=datetime.now(timezone.utc).isoformat(),
                decision_id=str(uuid4()),
                requester_identity=requester_identity,
            )
        )
        self.store.create(decision)
        record_promotion_evaluation(
            request.policy_id,
            request.target_alias,
            decision.status.value,
            perf_counter() - started,
        )
        event_type = {
            PromotionDecisionStatus.APPROVED: "PROMOTION_APPROVED",
            PromotionDecisionStatus.REJECTED: "PROMOTION_REJECTED",
            PromotionDecisionStatus.MANUAL_REVIEW_REQUIRED: "PROMOTION_MANUAL_REVIEW_REQUIRED",
        }.get(decision.status, "PROMOTION_EVALUATED")
        write_audit_event(
            event_type="PROMOTION_EVALUATED",
            actor_key_label=requester_identity,
            status=decision.status.value,
            metadata={
                "decision_id": decision.decision_id,
                "policy_id": request.policy_id,
                "target_alias": request.target_alias,
                "decision_event": event_type,
            },
        )
        if event_type != "PROMOTION_EVALUATED":
            write_audit_event(
                event_type=event_type,
                actor_key_label=requester_identity,
                status=decision.status.value,
                metadata={"decision_id": decision.decision_id},
            )
        return decision

    def enqueue_execution(
        self,
        decision_id: str,
        *,
        manual_approval: ManualApproval | None,
        job_service: JobService,
        actor_key: str | None,
        actor_principal_id: str | None = None,
    ) -> Job:
        decision = self.store.get(decision_id)
        if decision.status not in {
            PromotionDecisionStatus.APPROVED,
            PromotionDecisionStatus.MANUAL_REVIEW_REQUIRED,
        }:
            raise PromotionExecutionError("Only an approved promotion decision can be executed.")
        if decision.status == PromotionDecisionStatus.MANUAL_REVIEW_REQUIRED:
            self._require_approval(decision, manual_approval)
        self._check_stale(decision)
        payload: dict[str, Any] = {"decision_id": decision_id}
        if manual_approval:
            payload["manual_approval"] = {
                "approved_by": manual_approval.approved_by,
                "reason": manual_approval.reason,
                "approved_at": manual_approval.approved_at,
            }
        return job_service.submit(
            JobRequest(job_type="model_promotion", payload=payload),
            actor_key=actor_key,
            actor_principal_id=actor_principal_id,
        )

    def execute_decision(
        self,
        decision_id: str,
        *,
        manual_approval: ManualApproval | None,
    ) -> PromotionExecutionResult:
        started = perf_counter()
        decision = self.store.get(decision_id)
        request = decision.request
        if decision.status == PromotionDecisionStatus.REJECTED:
            raise PromotionExecutionError("Rejected promotion decisions cannot be executed.")
        if decision.status == PromotionDecisionStatus.MANUAL_REVIEW_REQUIRED:
            self._require_approval(decision, manual_approval)
        self._check_stale(decision)
        previous_version = self.registry.alias_version(request.model_name, request.target_alias)
        lock_key = f"promotion:{request.model_name}:{request.target_alias}"
        lock_acquired = False
        if self.coordination is not None:
            lock_acquired = self.coordination.acquire(
                lock_key=lock_key,
                owner_id=self.instance_id,
                lease_seconds=self.promotion_lock_seconds,
            )
            record_promotion_lock("configured", "acquired" if lock_acquired else "conflict")
            if not lock_acquired:
                write_audit_event(
                    event_type="PROMOTION_LOCK_CONFLICT",
                    actor_key_label=decision.requester_identity,
                    status="rejected",
                    metadata={"target_alias": request.target_alias},
                )
                raise PromotionExecutionError(
                    "Another promotion currently owns the target alias lock."
                )
            write_audit_event(
                event_type="PROMOTION_LOCK_ACQUIRED",
                actor_key_label=self.instance_id,
                status="acquired",
                metadata={"target_alias": request.target_alias},
            )
        write_audit_event(
            event_type="PROMOTION_EXECUTION_STARTED",
            actor_key_label=decision.requester_identity,
            status="started",
            metadata={"decision_id": decision_id, "target_alias": request.target_alias},
        )
        mutated = False
        try:
            self.registry.set_alias(
                request.model_name, request.target_alias, request.candidate_version
            )
            mutated = True
            self.registry.verify_alias(
                request.model_name, request.target_alias, request.candidate_version
            )
            self.registry.verify_model_readable(request.model_name, request.candidate_version)
            reloaded = False
            if request.target_alias == "champion" and self.reload_callback is not None:
                self.reload_callback()
                reloaded = True
            result = PromotionExecutionResult(
                decision_id=decision_id,
                model_name=request.model_name,
                candidate_version=request.candidate_version,
                target_alias=request.target_alias,
                outcome=PromotionExecutionStatus.PROMOTED,
                previous_target_version=previous_version,
                resulting_target_version=request.candidate_version,
                reloaded=reloaded,
            )
        except Exception as exc:
            result = self._recover_after_failure(decision, previous_version, mutated, exc)
        finally:
            if lock_acquired and self.coordination is not None:
                self.coordination.release(lock_key=lock_key, owner_id=self.instance_id)
                write_audit_event(
                    event_type="PROMOTION_LOCK_RELEASED",
                    actor_key_label=self.instance_id,
                    status="released",
                    metadata={"target_alias": request.target_alias},
                )
        self.store.record_execution(
            decision_id,
            execution_status=result.outcome,
            manual_approval=manual_approval,
        )
        record_promotion_execution(
            request.policy_id,
            request.target_alias,
            result.outcome.value,
            perf_counter() - started,
        )
        event_type = (
            "PROMOTION_SUCCEEDED"
            if result.outcome == PromotionExecutionStatus.PROMOTED
            else "PROMOTION_ROLLED_BACK"
            if result.outcome == PromotionExecutionStatus.PROMOTED_THEN_ROLLED_BACK
            else "PROMOTION_ROLLBACK_FAILED"
            if result.outcome == PromotionExecutionStatus.ROLLBACK_FAILED
            else "PROMOTION_FAILED"
        )
        write_audit_event(
            event_type=event_type,
            actor_key_label=decision.requester_identity,
            status=result.outcome.value,
            reason=result.reason,
            metadata={"decision_id": decision_id, "target_alias": request.target_alias},
        )
        return result

    def _check_stale(self, decision: PromotionDecision) -> None:
        request = decision.request
        if not self.registry.model_version_exists(request.model_name, request.candidate_version):
            self._stale(decision, "Candidate model version no longer exists.")
        current_state = self.registry.alias_state(request.model_name, ("staging", "champion"))
        current_target = self.registry.alias_version(request.model_name, request.target_alias)
        current_evidence = self.evidence.collect(request)
        if current_target != decision.current_target_version:
            self._stale(decision, "Target alias changed since evaluation.")
        if current_state.fingerprint() != decision.registry_state_fingerprint:
            self._stale(decision, "Registry alias state changed since evaluation.")
        if current_evidence.fingerprint() != decision.evidence_fingerprint:
            self._stale(decision, "Promotion evidence changed since evaluation.")

    @staticmethod
    def _stale(decision: PromotionDecision, reason: str) -> None:
        write_audit_event(
            event_type="PROMOTION_DECISION_STALE",
            actor_key_label=decision.requester_identity,
            status="rejected",
            reason=reason,
            metadata={"decision_id": decision.decision_id},
        )
        raise PromotionDecisionStaleError(reason)

    def _require_approval(
        self,
        decision: PromotionDecision,
        approval: ManualApproval | None,
    ) -> None:
        if approval is None or not approval.approved_by.strip() or not approval.reason.strip():
            raise PromotionManualApprovalError(
                "Manual approval is required for champion promotion."
            )
        if self.separation_of_duties and approval.approved_by == decision.requester_identity:
            raise PromotionManualApprovalError("Requester cannot self-approve this promotion.")

    def _recover_after_failure(
        self,
        decision: PromotionDecision,
        previous_version: str | None,
        mutated: bool,
        error: Exception,
    ) -> PromotionExecutionResult:
        request = decision.request
        if mutated and request.target_alias == "champion" and previous_version:
            write_audit_event(
                event_type="PROMOTION_ROLLBACK_STARTED",
                actor_key_label=decision.requester_identity,
                status="started",
                metadata={"decision_id": decision.decision_id},
            )
            try:
                self.registry.set_alias(request.model_name, request.target_alias, previous_version)
                self.registry.verify_alias(
                    request.model_name, request.target_alias, previous_version
                )
                return PromotionExecutionResult(
                    decision_id=decision.decision_id,
                    model_name=request.model_name,
                    candidate_version=request.candidate_version,
                    target_alias=request.target_alias,
                    outcome=PromotionExecutionStatus.PROMOTED_THEN_ROLLED_BACK,
                    previous_target_version=previous_version,
                    resulting_target_version=previous_version,
                    reason="Promotion verification failed; previous champion restored.",
                )
            except Exception:
                logger.exception("Failed to restore previous champion after promotion failure.")
                return PromotionExecutionResult(
                    decision_id=decision.decision_id,
                    model_name=request.model_name,
                    candidate_version=request.candidate_version,
                    target_alias=request.target_alias,
                    outcome=PromotionExecutionStatus.ROLLBACK_FAILED,
                    previous_target_version=previous_version,
                    resulting_target_version=None,
                    reason="Promotion verification failed and rollback failed.",
                )
        return PromotionExecutionResult(
            decision_id=decision.decision_id,
            model_name=request.model_name,
            candidate_version=request.candidate_version,
            target_alias=request.target_alias,
            outcome=PromotionExecutionStatus.PROMOTION_FAILED,
            previous_target_version=previous_version,
            resulting_target_version=None,
            reason=str(error),
        )
