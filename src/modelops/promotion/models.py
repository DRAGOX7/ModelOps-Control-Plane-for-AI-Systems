"""Transport-independent models for controlled model promotion."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

PromotionAlias = Literal["staging", "champion"]


class PromotionDecisionStatus(str, Enum):
    APPROVED = "approved"
    REJECTED = "rejected"
    MANUAL_REVIEW_REQUIRED = "manual_review_required"
    ERROR = "error"


class PromotionExecutionStatus(str, Enum):
    PROMOTED = "promoted"
    PROMOTION_FAILED = "promotion_failed"
    PROMOTED_THEN_ROLLED_BACK = "promoted_then_rolled_back"
    ROLLBACK_FAILED = "rollback_failed"


@dataclass(frozen=True)
class PromotionRequest:
    model_name: str
    candidate_version: str
    source_alias: str
    target_alias: PromotionAlias
    policy_id: str


@dataclass(frozen=True)
class PromotionEvidence:
    candidate_exists: bool
    evaluation_report_present: bool
    evaluation_dataset_fingerprint: str | None
    metrics: dict[str, float] = field(default_factory=dict)
    current_champion_metrics: dict[str, float] = field(default_factory=dict)
    signature_present: bool | None = None
    model_schema_matches: bool | None = None
    artifact_readable: bool | None = None
    model_checksum: str | None = None
    smoke_test_passed: bool | None = None
    drift_severity: str | None = None
    drift_insufficient_data: bool | None = None
    ci_status: str | None = None
    security_findings: tuple[str, ...] = ()

    def fingerprint(self) -> str:
        import hashlib
        import json

        canonical = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self) | {"security_findings": list(self.security_findings)}


@dataclass(frozen=True)
class PolicyRuleResult:
    rule_id: str
    passed: bool
    required: bool
    reason: str
    actual: Any = None
    expected: Any = None


@dataclass(frozen=True)
class PromotionContext:
    request: PromotionRequest
    evidence: PromotionEvidence
    current_target_version: str | None
    registry_state_fingerprint: str
    evaluated_at: str
    decision_id: str
    requester_identity: str


@dataclass(frozen=True)
class ManualApproval:
    approved_by: str
    reason: str
    approved_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass(frozen=True)
class PromotionDecision:
    decision_id: str
    request: PromotionRequest
    policy_version: str
    status: PromotionDecisionStatus
    reasons: tuple[str, ...]
    rules: tuple[PolicyRuleResult, ...]
    evidence: PromotionEvidence
    evidence_fingerprint: str
    registry_state_fingerprint: str
    current_target_version: str | None
    evaluated_at: str
    requester_identity: str
    manual_approval: ManualApproval | None = None
    execution_status: PromotionExecutionStatus | None = None


@dataclass(frozen=True)
class PromotionExecutionResult:
    decision_id: str
    model_name: str
    candidate_version: str
    target_alias: str
    outcome: PromotionExecutionStatus
    previous_target_version: str | None
    resulting_target_version: str | None
    reloaded: bool = False
    reason: str | None = None
