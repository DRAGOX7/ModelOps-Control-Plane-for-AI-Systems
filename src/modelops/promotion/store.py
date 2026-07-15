"""Thread-safe, restart-safe SQLite persistence for promotion decisions."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, replace
from pathlib import Path
from threading import Lock
from typing import Any

from modelops.promotion.errors import PromotionDecisionNotFoundError
from modelops.promotion.models import (
    ManualApproval,
    PolicyRuleResult,
    PromotionDecision,
    PromotionDecisionStatus,
    PromotionEvidence,
    PromotionExecutionStatus,
    PromotionRequest,
)


class PromotionDecisionStore:
    def __init__(self, path: str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS promotion_decisions (
                    decision_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    decision_json TEXT NOT NULL,
                    execution_json TEXT
                )
                """
            )

    def create(self, decision: PromotionDecision) -> PromotionDecision:
        payload = json.dumps(_decision_to_dict(decision), sort_keys=True)
        with self._lock, self._connect() as connection:
            connection.execute(
                "INSERT INTO promotion_decisions(decision_id, created_at, decision_json) "
                "VALUES (?, ?, ?)",
                (decision.decision_id, decision.evaluated_at, payload),
            )
        return decision

    def get(self, decision_id: str) -> PromotionDecision:
        with self._lock, self._connect() as connection:
            row = connection.execute(
                "SELECT decision_json, execution_json FROM promotion_decisions "
                "WHERE decision_id = ?",
                (decision_id,),
            ).fetchone()
        if row is None:
            raise PromotionDecisionNotFoundError(f"Promotion decision was not found: {decision_id}")
        return _decision_from_dict(json.loads(row[0]), json.loads(row[1]) if row[1] else None)

    def list(self, *, offset: int = 0, limit: int = 50) -> list[PromotionDecision]:
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT decision_json, execution_json FROM promotion_decisions "
                "ORDER BY created_at DESC, decision_id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return [
            _decision_from_dict(json.loads(row[0]), json.loads(row[1]) if row[1] else None)
            for row in rows
        ]

    def record_execution(
        self,
        decision_id: str,
        *,
        execution_status: PromotionExecutionStatus,
        manual_approval: ManualApproval | None = None,
    ) -> PromotionDecision:
        decision = self.get(decision_id)
        updated = replace(
            decision,
            manual_approval=manual_approval or decision.manual_approval,
            execution_status=execution_status,
        )
        execution_json = json.dumps(
            {
                "execution_status": execution_status.value,
                "manual_approval": asdict(updated.manual_approval)
                if updated.manual_approval
                else None,
            },
            sort_keys=True,
        )
        with self._lock, self._connect() as connection:
            connection.execute(
                "UPDATE promotion_decisions SET execution_json = ? WHERE decision_id = ?",
                (execution_json, decision_id),
            )
        return updated

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection


def _decision_to_dict(decision: PromotionDecision) -> dict[str, Any]:
    value = asdict(decision)
    value["request"] = asdict(decision.request)
    value["status"] = decision.status.value
    value["rules"] = [asdict(rule) for rule in decision.rules]
    value["evidence"] = decision.evidence.to_dict()
    value["execution_status"] = (
        decision.execution_status.value if decision.execution_status else None
    )
    return value


def _decision_from_dict(
    value: dict[str, Any], execution: dict[str, Any] | None
) -> PromotionDecision:
    request = PromotionRequest(**value["request"])
    evidence_data = value["evidence"]
    evidence = PromotionEvidence(
        **{
            **evidence_data,
            "security_findings": tuple(evidence_data.get("security_findings", [])),
        }
    )
    approval_data = value.get("manual_approval") or (execution or {}).get("manual_approval")
    approval = ManualApproval(**approval_data) if approval_data else None
    execution_status = (execution or {}).get("execution_status") or value.get("execution_status")
    return PromotionDecision(
        decision_id=value["decision_id"],
        request=request,
        policy_version=value["policy_version"],
        status=PromotionDecisionStatus(value["status"]),
        reasons=tuple(value["reasons"]),
        rules=tuple(PolicyRuleResult(**rule) for rule in value["rules"]),
        evidence=evidence,
        evidence_fingerprint=value["evidence_fingerprint"],
        registry_state_fingerprint=value["registry_state_fingerprint"],
        current_target_version=value.get("current_target_version"),
        evaluated_at=value["evaluated_at"],
        requester_identity=value["requester_identity"],
        manual_approval=approval,
        execution_status=PromotionExecutionStatus(execution_status) if execution_status else None,
    )
