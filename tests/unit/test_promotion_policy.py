from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from modelops.promotion.contracts import PromotionPolicyRegistry
from modelops.promotion.errors import (
    DuplicatePromotionPolicyError,
    PromotionDecisionStaleError,
    PromotionManualApprovalError,
    UnknownPromotionPolicyError,
)
from modelops.promotion.models import (
    ManualApproval,
    PromotionContext,
    PromotionDecisionStatus,
    PromotionEvidence,
    PromotionRequest,
)
from modelops.promotion.policies.tabular_classifier import TabularClassifierPromotionPolicy
from modelops.promotion.service import PromotionService
from modelops.promotion.store import PromotionDecisionStore


def _evidence(**overrides: Any) -> PromotionEvidence:
    values: dict[str, Any] = {
        "candidate_exists": True,
        "evaluation_report_present": True,
        "evaluation_dataset_fingerprint": "dataset-fingerprint",
        "metrics": {"accuracy": 0.95, "precision": 0.94, "recall": 0.93, "f1": 0.935},
        "signature_present": True,
        "model_schema_matches": True,
        "artifact_readable": True,
        "model_checksum": "sha256:abc",
        "smoke_test_passed": True,
    }
    values.update(overrides)
    return PromotionEvidence(**values)


def _request(target_alias: str = "staging") -> PromotionRequest:
    return PromotionRequest(
        model_name="baseline-classifier",
        candidate_version="2",
        source_alias="candidate" if target_alias == "staging" else "staging",
        target_alias=target_alias,  # type: ignore[arg-type]
        policy_id="tabular-classifier-v1",
    )


def test_policy_registry_is_explicit_and_deterministic() -> None:
    policy = TabularClassifierPromotionPolicy()
    registry = PromotionPolicyRegistry([policy])
    assert [item.policy_id for item in registry.list()] == ["tabular-classifier-v1"]
    with pytest.raises(DuplicatePromotionPolicyError):
        registry.register(policy)
    with pytest.raises(UnknownPromotionPolicyError):
        registry.get("missing")


def test_policy_approves_quality_evidence_for_staging() -> None:
    policy = TabularClassifierPromotionPolicy()
    decision = policy.evaluate(
        PromotionContext(
            request=_request(),
            evidence=_evidence(),
            current_target_version=None,
            registry_state_fingerprint="state",
            evaluated_at="2026-01-01T00:00:00+00:00",
            decision_id="decision-1",
            requester_identity="sha256:requester",
        )
    )
    assert decision.status == PromotionDecisionStatus.APPROVED
    assert decision.evidence_fingerprint == _evidence().fingerprint()


def test_policy_rejects_metric_threshold_and_requires_champion_approval() -> None:
    policy = TabularClassifierPromotionPolicy()
    rejected = policy.evaluate(
        PromotionContext(
            request=_request(),
            evidence=_evidence(metrics={"accuracy": 0.5}),
            current_target_version=None,
            registry_state_fingerprint="state",
            evaluated_at="now",
            decision_id="decision-2",
            requester_identity="requester",
        )
    )
    assert rejected.status == PromotionDecisionStatus.REJECTED

    champion = policy.evaluate(
        PromotionContext(
            request=_request("champion"),
            evidence=_evidence(),
            current_target_version="1",
            registry_state_fingerprint="state",
            evaluated_at="now",
            decision_id="decision-3",
            requester_identity="requester",
        )
    )
    assert champion.status == PromotionDecisionStatus.MANUAL_REVIEW_REQUIRED


def test_evidence_fingerprint_is_deterministic() -> None:
    assert _evidence().fingerprint() == _evidence().fingerprint()


class FakeRegistry:
    def __init__(self) -> None:
        self.aliases = {"staging": None, "champion": "1"}
        self.versions = {"1", "2"}
        self.updates: list[tuple[str, str]] = []
        self.readable = True

    def model_version_exists(self, model_name: str, version: str) -> bool:
        return version in self.versions

    def version_metadata(self, model_name: str, version: str) -> dict[str, object]:
        return {
            "signature_present": True,
            "artifact_readable": True,
            "model_checksum": "sha256:abc",
        }

    def alias_version(self, model_name: str, alias: str) -> str | None:
        return self.aliases.get(alias)

    def alias_state(self, model_name: str, aliases: tuple[str, ...]) -> Any:
        from modelops.promotion.registry import RegistryAliasState

        return RegistryAliasState(model_name, {alias: self.aliases.get(alias) for alias in aliases})

    def set_alias(self, model_name: str, alias: str, version: str) -> None:
        self.aliases[alias] = version
        self.updates.append((alias, version))

    def verify_alias(self, model_name: str, alias: str, version: str) -> None:
        assert self.aliases[alias] == version

    def verify_model_readable(self, model_name: str, version: str) -> None:
        assert self.readable and version in self.versions


class FakeEvidence:
    def __init__(self, evidence: PromotionEvidence) -> None:
        self.evidence = evidence

    def collect(self, request: PromotionRequest) -> PromotionEvidence:
        return self.evidence


def test_service_execution_mutates_alias_and_preserves_decision_evidence(tmp_path: Path) -> None:
    registry = FakeRegistry()
    evidence = _evidence()
    service = PromotionService(
        policies=PromotionPolicyRegistry([TabularClassifierPromotionPolicy()]),
        registry=registry,
        evidence=FakeEvidence(evidence),  # type: ignore[arg-type]
        store=PromotionDecisionStore(str(tmp_path / "decisions.sqlite3")),
    )
    decision = service.evaluate(_request(), requester_identity="requester")
    result = service.execute_decision(decision.decision_id, manual_approval=None)
    assert result.outcome.value == "promoted"
    assert registry.aliases["staging"] == "2"
    assert (
        service.store.get(decision.decision_id).evidence_fingerprint
        == decision.evidence_fingerprint
    )


def test_service_rejects_stale_alias_state(tmp_path: Path) -> None:
    registry = FakeRegistry()
    service = PromotionService(
        policies=PromotionPolicyRegistry([TabularClassifierPromotionPolicy()]),
        registry=registry,
        evidence=FakeEvidence(_evidence()),  # type: ignore[arg-type]
        store=PromotionDecisionStore(str(tmp_path / "decisions.sqlite3")),
    )
    decision = service.evaluate(_request(), requester_identity="requester")
    registry.aliases["champion"] = "3"
    with pytest.raises(PromotionDecisionStaleError):
        service.execute_decision(decision.decision_id, manual_approval=None)


def test_champion_failure_restores_previous_alias(tmp_path: Path) -> None:
    registry = FakeRegistry()
    registry.readable = False
    service = PromotionService(
        policies=PromotionPolicyRegistry([TabularClassifierPromotionPolicy()]),
        registry=registry,
        evidence=FakeEvidence(_evidence()),  # type: ignore[arg-type]
        store=PromotionDecisionStore(str(tmp_path / "decisions.sqlite3")),
        separation_of_duties=True,
    )
    decision = service.evaluate(_request("champion"), requester_identity="requester")
    result = service.execute_decision(
        decision.decision_id,
        manual_approval=ManualApproval(
            approved_by="approver",
            reason="reviewed evidence",
        ),
    )
    assert result.outcome.value == "promoted_then_rolled_back"
    assert registry.aliases["champion"] == "1"


def test_champion_self_approval_is_rejected(tmp_path: Path) -> None:
    registry = FakeRegistry()
    service = PromotionService(
        policies=PromotionPolicyRegistry([TabularClassifierPromotionPolicy()]),
        registry=registry,
        evidence=FakeEvidence(_evidence()),  # type: ignore[arg-type]
        store=PromotionDecisionStore(str(tmp_path / "decisions.sqlite3")),
    )
    decision = service.evaluate(_request("champion"), requester_identity="requester")
    with pytest.raises(PromotionManualApprovalError, match="self-approve"):
        service.execute_decision(
            decision.decision_id,
            manual_approval=ManualApproval(approved_by="requester", reason="same person"),
        )
