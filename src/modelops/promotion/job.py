"""Background-job adapter for approved model promotion decisions."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from modelops.jobs.contracts import JobExecutionContext, JobHandler
from modelops.jobs.models import JobResult
from modelops.promotion.models import ManualApproval
from modelops.promotion.service import PromotionService


class ModelPromotionJobHandler(JobHandler):
    job_type = "model_promotion"

    def __init__(self, service: PromotionService) -> None:
        self.service = service

    def validate_payload(self, payload: Mapping[str, Any]) -> Mapping[str, Any]:
        decision_id = payload.get("decision_id")
        if not isinstance(decision_id, str) or not decision_id.strip():
            raise ValueError("decision_id must be a non-empty string.")
        approval = payload.get("manual_approval")
        if approval is not None and not isinstance(approval, Mapping):
            raise ValueError("manual_approval must be an object.")
        return dict(payload)

    def execute(self, payload: Mapping[str, Any], context: JobExecutionContext) -> JobResult:
        context.raise_if_cancelled()
        decision_id = payload["decision_id"]
        approval_data = payload.get("manual_approval")
        approval = (
            ManualApproval(**dict(approval_data)) if isinstance(approval_data, Mapping) else None
        )
        result = self.service.execute_decision(decision_id, manual_approval=approval)
        context.update_progress(1.0)
        return JobResult(
            result_metadata={
                "decision_id": result.decision_id,
                "promotion_outcome": result.outcome.value,
                "target_alias": result.target_alias,
                "candidate_version": result.candidate_version,
                "resulting_target_version": result.resulting_target_version,
            }
        )
