from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi.testclient import TestClient

from modelops.core.config import get_settings
from modelops.jobs.models import Job, JobStatus
from modelops.promotion.models import (
    PolicyRuleResult,
    PromotionDecision,
    PromotionDecisionStatus,
    PromotionEvidence,
    PromotionRequest,
)
from modelops.serving.app import app
from modelops.serving.rate_limit import rate_limiter

client = TestClient(app)


def _decision() -> PromotionDecision:
    request = PromotionRequest(
        model_name="baseline-classifier",
        candidate_version="2",
        source_alias="candidate",
        target_alias="staging",
        policy_id="tabular-classifier-v1",
    )
    evidence = PromotionEvidence(
        candidate_exists=True,
        evaluation_report_present=True,
        evaluation_dataset_fingerprint="fingerprint",
        metrics={"accuracy": 0.95},
        model_schema_matches=True,
    )
    return PromotionDecision(
        decision_id="decision-1",
        request=request,
        policy_version="1.0.0",
        status=PromotionDecisionStatus.APPROVED,
        reasons=("passed",),
        rules=(PolicyRuleResult("quality", True, True, "passed"),),
        evidence=evidence,
        evidence_fingerprint=evidence.fingerprint(),
        registry_state_fingerprint="state",
        current_target_version=None,
        evaluated_at="2026-01-01T00:00:00+00:00",
        requester_identity="sha256:requester",
    )


@dataclass
class FakePromotionService:
    decision: PromotionDecision

    def evaluate(self, request: PromotionRequest, *, requester_identity: str) -> PromotionDecision:
        return self.decision

    def enqueue_execution(self, decision_id: str, **kwargs: Any) -> Job:
        return Job(
            job_id="job-1",
            job_type="model_promotion",
            status=JobStatus.QUEUED,
            created_at="2026-01-01T00:00:00+00:00",
        )

    class Store:
        def __init__(self, decision: PromotionDecision) -> None:
            self.decision = decision

        def list(self, *, offset: int, limit: int) -> list[PromotionDecision]:
            return [self.decision][offset : offset + limit]

        def get(self, decision_id: str) -> PromotionDecision:
            return self.decision

    @property
    def store(self) -> Store:
        return self._store

    @store.setter
    def store(self, value: Store) -> None:
        self._store = value


@pytest.fixture(autouse=True)
def configured_keys(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("MODELOPS_API_KEY", "test-api-key")
    monkeypatch.setenv("MODELOPS_ADMIN_API_KEY", "test-admin-key")
    get_settings.cache_clear()
    rate_limiter.reset()
    yield
    get_settings.cache_clear()
    rate_limiter.reset()


def test_promotion_routes_require_auth_and_expose_decisions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = FakePromotionService(_decision())
    service.store = FakePromotionService.Store(service.decision)
    monkeypatch.setattr("modelops.serving.promotion_routes.get_promotion_service", lambda: service)

    unauthenticated = client.post(
        "/v1/models/baseline-classifier/promotion/evaluate",
        json={
            "candidate_version": "2",
            "source_alias": "candidate",
            "target_alias": "staging",
        },
    )
    assert unauthenticated.status_code == 401

    evaluated = client.post(
        "/v1/models/baseline-classifier/promotion/evaluate",
        headers={"X-API-Key": "test-api-key"},
        json={
            "candidate_version": "2",
            "source_alias": "candidate",
            "target_alias": "staging",
        },
    )
    assert evaluated.status_code == 200
    assert evaluated.json()["decision_id"] == "decision-1"

    listed = client.get(
        "/v1/models/baseline-classifier/promotion/decisions",
        headers={"X-API-Key": "test-api-key"},
    )
    assert listed.status_code == 200
    assert listed.json()["decisions"][0]["policy_id"] == "tabular-classifier-v1"


def test_promotion_execute_requires_admin_key(monkeypatch: pytest.MonkeyPatch) -> None:
    service = FakePromotionService(_decision())
    service.store = FakePromotionService.Store(service.decision)
    monkeypatch.setattr("modelops.serving.promotion_routes.get_promotion_service", lambda: service)

    response = client.post(
        "/v1/models/baseline-classifier/promotion/execute",
        headers={"X-API-Key": "test-api-key"},
        json={"decision_id": "decision-1"},
    )
    assert response.status_code == 403
    assert response.json()["detail"]["error_code"] == "AUTHORIZATION_FAILED"
