"""Phase 75 job-framework handler for deployment rollback execution."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from modelops.deployment.service import DeploymentService
from modelops.jobs.contracts import JobExecutionContext, JobHandler
from modelops.jobs.models import JobResult


class DeploymentRollbackJobHandler(JobHandler):
    job_type = "deployment_rollback"

    def __init__(self, service: DeploymentService) -> None:
        self.service = service

    def validate_payload(self, payload: Mapping[str, Any]) -> Mapping[str, Any]:
        rollback_id = payload.get("rollback_id")
        requester = payload.get("requester_identity")
        if not isinstance(rollback_id, str) or not rollback_id.strip():
            raise ValueError("rollback_id must be a non-empty string.")
        if not isinstance(requester, str) or not requester.strip():
            raise ValueError("requester_identity must be a non-empty string.")
        return dict(payload)

    def execute(self, payload: Mapping[str, Any], context: JobExecutionContext) -> JobResult:
        context.raise_if_cancelled()
        result = self.service.execute_plan(
            str(payload["rollback_id"]),
            requester_identity=str(payload["requester_identity"]),
            approval_principal_id=(
                str(payload["approval_principal_id"])
                if payload.get("approval_principal_id")
                else None
            ),
        )
        context.update_progress(1.0)
        return JobResult(
            result_metadata={
                "rollback_id": result.rollback_id,
                "target_release_id": result.target_release_id,
                "rollback_status": result.status.value,
                "completed_checkpoints": list(result.completed_checkpoints),
                "manual_intervention_required": result.manual_intervention_required,
            }
        )
