"""Checkpointed rollback executor with explicit external mutation hooks."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone

from modelops.deployment.contracts import ReleaseRepository
from modelops.deployment.errors import RollbackExecutionError, RollbackLockConflictError
from modelops.deployment.maintenance import enter_maintenance, exit_maintenance
from modelops.deployment.models import RollbackPlan, RollbackResult, RollbackStatus
from modelops.persistence.contracts import CoordinationRepository

StepRunner = Callable[[str, bool], bool]


class DeploymentExecutor:
    def __init__(
        self,
        *,
        repository: ReleaseRepository,
        coordination: CoordinationRepository,
        environment: str,
        owner_id: str,
        lock_seconds: int,
        maintenance_path: str | None = None,
    ) -> None:
        self.repository = repository
        self.coordination = coordination
        self.environment = environment
        self.owner_id = owner_id
        self.lock_seconds = lock_seconds
        self.maintenance_path = maintenance_path

    def execute(
        self,
        plan: RollbackPlan,
        *,
        apply_step: StepRunner | None = None,
    ) -> RollbackResult:
        lock_key = f"deployment-rollback:{self.environment}"
        if not self.coordination.acquire(
            lock_key=lock_key,
            owner_id=self.owner_id,
            lease_seconds=self.lock_seconds,
        ):
            raise RollbackLockConflictError("Another rollback is active for this environment.")

        completed: list[str] = []
        started_at = datetime.now(timezone.utc).isoformat()
        maintenance_entered = False
        try:
            if not plan.dry_run and apply_step is not None and self.maintenance_path:
                enter_maintenance(self.maintenance_path, rollback_id=plan.rollback_id)
                maintenance_entered = True
            self.repository.save_checkpoint(plan.rollback_id, "plan_created", "succeeded")
            for step in plan.steps:
                if step.mutating and apply_step is None and not plan.dry_run:
                    detail = "Infrastructure mutation requires the approved deployment runner."
                    self.repository.save_checkpoint(
                        plan.rollback_id, step.checkpoint, "blocked", detail
                    )
                    result = RollbackResult(
                        rollback_id=plan.rollback_id,
                        target_release_id=plan.target_release_id,
                        status=RollbackStatus.MANUAL_INTERVENTION_REQUIRED,
                        completed_checkpoints=tuple(completed),
                        failed_step=step.name,
                        diagnostics=(detail,),
                        started_at=started_at,
                        completed_at=datetime.now(timezone.utc).isoformat(),
                        manual_intervention_required=True,
                    )
                    self.repository.save_result(result)
                    return result
                succeeded = (
                    True
                    if plan.dry_run
                    else bool(apply_step and apply_step(step.name, step.mutating))
                )
                self.repository.save_checkpoint(
                    plan.rollback_id,
                    step.checkpoint,
                    "succeeded" if succeeded else "failed",
                    "dry-run" if plan.dry_run else "",
                )
                if not succeeded:
                    result = RollbackResult(
                        rollback_id=plan.rollback_id,
                        target_release_id=plan.target_release_id,
                        status=RollbackStatus.PARTIALLY_SUCCEEDED
                        if completed
                        else RollbackStatus.FAILED,
                        completed_checkpoints=tuple(completed),
                        failed_step=step.name,
                        diagnostics=(f"Rollback step failed: {step.name}",),
                        started_at=started_at,
                        completed_at=datetime.now(timezone.utc).isoformat(),
                    )
                    self.repository.save_result(result)
                    return result
                completed.append(step.checkpoint)
            result = RollbackResult(
                rollback_id=plan.rollback_id,
                target_release_id=plan.target_release_id,
                status=RollbackStatus.SUCCEEDED,
                completed_checkpoints=tuple(completed),
                started_at=started_at,
                completed_at=datetime.now(timezone.utc).isoformat(),
            )
            self.repository.save_result(result)
            return result
        except RollbackLockConflictError:
            raise
        except Exception as exc:
            raise RollbackExecutionError("Rollback execution failed safely.") from exc
        finally:
            if maintenance_entered and self.maintenance_path:
                try:
                    exit_maintenance(self.maintenance_path)
                except OSError:
                    pass
            self.coordination.release(lock_key=lock_key, owner_id=self.owner_id)
