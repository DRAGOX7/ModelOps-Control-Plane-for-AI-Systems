"""Application-independent deployment lifecycle service."""

from __future__ import annotations

from modelops.audit.logger import write_audit_event
from modelops.core.config import Settings
from modelops.deployment.contracts import ReleaseRepository
from modelops.deployment.errors import ReleaseNotFoundError, RollbackPlanNotFoundError
from modelops.deployment.executor import DeploymentExecutor, StepRunner
from modelops.deployment.models import (
    CompatibilityStatus,
    DeploymentRelease,
    RollbackPlan,
    RollbackResult,
)
from modelops.deployment.planner import RollbackPlanner
from modelops.persistence.contracts import CoordinationRepository
from modelops.serving.metrics import (
    record_deployment_release,
    record_rollback_execution,
    record_rollback_plan,
)


class DeploymentService:
    def __init__(
        self,
        *,
        settings: Settings,
        repository: ReleaseRepository,
        coordination: CoordinationRepository,
    ) -> None:
        self.settings = settings
        self.repository = repository
        self.planner = RollbackPlanner()
        self.executor = DeploymentExecutor(
            repository=repository,
            coordination=coordination,
            environment=settings.modelops_deployment_environment,
            owner_id=settings.modelops_instance_id,
            lock_seconds=settings.modelops_rollback_lock_seconds,
            maintenance_path=settings.modelops_maintenance_mode_file,
        )

    def record_release(self, release: DeploymentRelease) -> DeploymentRelease:
        result = self.repository.record_release(release)
        record_deployment_release("recorded")
        write_audit_event(
            event_type="DEPLOYMENT_RELEASE_RECORDED",
            actor_type="principal",
            actor_key_label=f"principal:{release.deployer_identity}",
            status="succeeded",
            metadata={
                "release_id": release.release_id,
                "image_digest": release.image_digest,
                "application_version": release.application_version,
                "compose_checksum": release.compose_checksum,
            },
        )
        return result

    def list_releases(self, *, offset: int, limit: int) -> list[DeploymentRelease]:
        return self.repository.list_releases(offset=offset, limit=limit)

    def get_release(self, release_id: str) -> DeploymentRelease:
        release = self.repository.get_release(release_id)
        if release is None:
            raise ReleaseNotFoundError("Deployment release was not found.")
        return release

    def plan_rollback(
        self,
        *,
        target_release_id: str,
        reason: str,
        requester_identity: str,
        current_release_id: str | None = None,
        expected_source_fingerprint: str | None = None,
        backup_id: str | None = None,
        backup_available: bool = False,
        image_available: bool = True,
        signature_verified: bool = True,
        compatibility_status: CompatibilityStatus = CompatibilityStatus.UNKNOWN,
        compatibility_reasons: tuple[str, ...] = (),
        dry_run: bool = True,
    ) -> RollbackPlan:
        target = self.get_release(target_release_id)
        current = (
            self.get_release(current_release_id) if current_release_id else self._current_release()
        )
        plan = self.planner.plan(
            environment=self.settings.modelops_deployment_environment,
            current_release=current,
            target_release=target,
            reason=reason,
            requester_identity=requester_identity,
            compatibility_status=compatibility_status,
            compatibility_reasons=compatibility_reasons,
            backup_id=backup_id,
            backup_available=backup_available,
            image_available=image_available,
            signature_verified=signature_verified,
            require_backup=self.settings.modelops_rollback_require_backup,
            require_signature=self.settings.modelops_rollback_require_signature,
            expected_source_release_id=current.release_id,
            expected_source_fingerprint=expected_source_fingerprint,
            dry_run=dry_run,
        )
        result = self.repository.save_plan(plan)
        record_rollback_plan("created")
        write_audit_event(
            event_type="ROLLBACK_PLAN_CREATED",
            actor_type="principal",
            actor_key_label=f"principal:{requester_identity}",
            status="planned",
            reason=reason,
            metadata={
                "rollback_id": plan.rollback_id,
                "source_release_id": plan.source_release_id,
                "target_release_id": plan.target_release_id,
                "plan_fingerprint": plan.plan_fingerprint,
                "compatibility_status": plan.compatibility_status.value,
            },
        )
        return result

    def get_plan(self, rollback_id: str) -> RollbackPlan:
        plan = self.repository.get_plan(rollback_id)
        if plan is None:
            raise RollbackPlanNotFoundError("Rollback plan was not found.")
        return plan

    def execute_plan(
        self,
        rollback_id: str,
        *,
        requester_identity: str,
        approval_principal_id: str | None = None,
        apply_step: StepRunner | None = None,
    ) -> RollbackResult:
        plan = self.get_plan(rollback_id)
        if self.settings.modelops_enforce_deployment_rollback_approval:
            if not approval_principal_id or approval_principal_id == requester_identity:
                write_audit_event(
                    event_type="ROLLBACK_MANUAL_INTERVENTION_REQUIRED",
                    actor_type="principal",
                    actor_key_label=f"principal:{requester_identity}",
                    status="blocked",
                    reason="Separation of duties requires an independent approver.",
                    metadata={"rollback_id": rollback_id},
                )
                raise ValueError("An independent authorized approver is required for rollback.")
        write_audit_event(
            event_type="ROLLBACK_STARTED",
            actor_type="principal",
            actor_key_label=f"principal:{requester_identity}",
            status="started",
            metadata={"rollback_id": rollback_id, "target_release_id": plan.target_release_id},
        )
        result = self.executor.execute(plan, apply_step=apply_step)
        outcome = "succeeded" if result.status.value == "rollback_succeeded" else "failed"
        record_rollback_execution(outcome)
        write_audit_event(
            event_type=("ROLLBACK_SUCCEEDED" if outcome == "succeeded" else "ROLLBACK_FAILED"),
            actor_type="principal",
            actor_key_label=f"principal:{requester_identity}",
            status=result.status.value,
            metadata={"rollback_id": rollback_id, "target_release_id": plan.target_release_id},
        )
        return result

    def get_result(self, rollback_id: str) -> RollbackResult:
        result = self.repository.get_result(rollback_id)
        if result is None:
            raise RollbackPlanNotFoundError("Rollback result was not found.")
        return result

    def checkpoints(self, rollback_id: str) -> list[dict[str, str]]:
        self.get_plan(rollback_id)
        return self.repository.list_checkpoints(rollback_id)

    def _current_release(self) -> DeploymentRelease:
        releases = self.repository.list_releases(offset=0, limit=1)
        if not releases:
            raise ReleaseNotFoundError("No current deployment release has been recorded.")
        return releases[0]
