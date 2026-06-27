from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from modelops.audit.logger import read_recent_audit_events
from modelops.core.config import get_settings
from modelops.registry.promotion import (
    ModelAliasNotFoundError,
    ModelVersionNotFoundError,
    get_model_aliases,
    promote_model_version_to_staging,
    promote_staging_to_champion,
)
from modelops.serving.app import app
from modelops.serving.rate_limit import rate_limiter

client = TestClient(app)

API_HEADERS = {"X-API-Key": "test-api-key"}
ADMIN_HEADERS = {"X-API-Key": "test-admin-key"}


class DummyModelVersion:
    def __init__(self, version: str, aliases: list[str] | None = None) -> None:
        self.version = version
        self.aliases = aliases or []


class DummyMlflowClient:
    alias_updates: list[tuple[str, str, str]] = []
    versions: list[DummyModelVersion] = [
        DummyModelVersion("1", ["champion"]),
        DummyModelVersion("2", ["staging"]),
        DummyModelVersion("3", []),
    ]

    def search_model_versions(self, filter_string: str) -> list[DummyModelVersion]:
        assert filter_string == "name = 'baseline-classifier'"
        return self.versions

    def get_model_version_by_alias(self, name: str, alias: str) -> DummyModelVersion:
        assert name == "baseline-classifier"
        for version in self.versions:
            if alias in version.aliases:
                return version
        raise RuntimeError(f"Alias not found: {alias}")

    def set_registered_model_alias(self, name: str, alias: str, version: str) -> None:
        assert name == "baseline-classifier"
        self.alias_updates.append((name, alias, version))


@pytest.fixture(autouse=True)
def configure_registry(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> Iterator[None]:
    DummyMlflowClient.alias_updates = []
    DummyMlflowClient.versions = [
        DummyModelVersion("1", ["champion"]),
        DummyModelVersion("2", ["staging"]),
        DummyModelVersion("3", []),
    ]
    monkeypatch.setenv("MODELOPS_API_KEY", "test-api-key")
    monkeypatch.setenv("MODELOPS_ADMIN_API_KEY", "test-admin-key")
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_ENABLED", "true")
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_PATH", str(tmp_path / "audit.jsonl"))
    get_settings.cache_clear()
    rate_limiter.reset()

    monkeypatch.setattr("modelops.registry.promotion.MlflowClient", DummyMlflowClient)
    monkeypatch.setattr("modelops.serving.v1_routes.reload_champion_model", lambda: object())

    yield
    get_settings.cache_clear()
    rate_limiter.reset()


def test_promote_model_version_to_staging_sets_staging_alias() -> None:
    result = promote_model_version_to_staging(
        model_name="baseline-classifier",
        staging_alias="staging",
        target_version="3",
        reason="validation passed",
    )

    assert DummyMlflowClient.alias_updates == [("baseline-classifier", "staging", "3")]
    assert result.alias == "staging"
    assert result.target_version == "3"


def test_promote_staging_to_champion_sets_champion_alias() -> None:
    result = promote_staging_to_champion(
        model_name="baseline-classifier",
        staging_alias="staging",
        champion_alias="champion",
        reason="promote staging",
    )

    assert DummyMlflowClient.alias_updates == [("baseline-classifier", "champion", "2")]
    assert result.alias == "champion"
    assert result.source_alias == "staging"
    assert result.target_version == "2"


def test_promote_missing_version_fails() -> None:
    with pytest.raises(ModelVersionNotFoundError):
        promote_model_version_to_staging(
            model_name="baseline-classifier",
            staging_alias="staging",
            target_version="99",
            reason="validation passed",
        )


def test_promote_missing_staging_alias_fails() -> None:
    DummyMlflowClient.versions = [DummyModelVersion("1", ["champion"])]

    with pytest.raises(ModelAliasNotFoundError):
        promote_staging_to_champion(
            model_name="baseline-classifier",
            staging_alias="staging",
            champion_alias="champion",
            reason="promote staging",
        )


def test_get_model_aliases_returns_current_alias_versions() -> None:
    aliases = get_model_aliases(
        model_name="baseline-classifier",
        aliases=("staging", "champion"),
    )

    assert aliases == {"staging": "2", "champion": "1"}


def test_v1_promote_staging_requires_admin_key() -> None:
    response = client.post(
        "/v1/models/promote/staging",
        json={"target_version": "3", "reason": "validation passed"},
        headers=API_HEADERS,
    )

    assert response.status_code == 403
    assert response.json()["detail"]["error_code"] == "AUTHORIZATION_FAILED"


def test_v1_promote_staging_requires_reason() -> None:
    response = client.post(
        "/v1/models/promote/staging",
        json={"target_version": "3", "reason": "   "},
        headers=ADMIN_HEADERS,
    )

    assert response.status_code == 422
    assert response.json()["detail"]["error_code"] == "VALIDATION_ERROR"


def test_v1_promote_staging_sets_alias_and_writes_audit_events() -> None:
    response = client.post(
        "/v1/models/promote/staging",
        json={
            "target_version": "3",
            "reason": "validation passed",
            "reload_after_promotion": False,
        },
        headers=ADMIN_HEADERS,
    )

    assert response.status_code == 200
    assert response.json()["alias"] == "staging"
    assert response.json()["reloaded"] is False
    assert DummyMlflowClient.alias_updates == [("baseline-classifier", "staging", "3")]
    event_types = [event["event_type"] for event in read_recent_audit_events(limit=10)]
    assert "MODEL_PROMOTE_STAGING_REQUESTED" in event_types
    assert "MODEL_PROMOTE_STAGING_SUCCEEDED" in event_types


def test_v1_promote_staging_missing_version_returns_not_found() -> None:
    response = client.post(
        "/v1/models/promote/staging",
        headers=ADMIN_HEADERS,
        json={"target_version": "99", "reason": "validation passed"},
    )

    assert response.status_code == 404
    assert response.json()["detail"]["error_code"] == "MODEL_VERSION_NOT_FOUND"
    assert read_recent_audit_events(limit=1)[0]["event_type"] == "MODEL_PROMOTE_STAGING_FAILED"


def test_v1_promote_champion_sets_alias_and_reloads_when_requested(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reload_calls: list[object] = []

    def track_reload() -> object:
        reload_calls.append(object())
        return object()

    monkeypatch.setattr("modelops.serving.v1_routes.reload_champion_model", track_reload)

    response = client.post(
        "/v1/models/promote/champion",
        json={"reason": "promote staging", "reload_after_promotion": True},
        headers=ADMIN_HEADERS,
    )

    assert response.status_code == 200
    assert response.json()["alias"] == "champion"
    assert response.json()["source_alias"] == "staging"
    assert response.json()["target_version"] == "2"
    assert response.json()["reloaded"] is True
    assert DummyMlflowClient.alias_updates == [("baseline-classifier", "champion", "2")]
    assert len(reload_calls) == 1
    event_types = [event["event_type"] for event in read_recent_audit_events(limit=10)]
    assert "MODEL_PROMOTE_CHAMPION_REQUESTED" in event_types
    assert "MODEL_PROMOTE_CHAMPION_SUCCEEDED" in event_types


def test_v1_promote_champion_does_not_reload_when_not_requested(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reload_calls: list[object] = []
    monkeypatch.setattr(
        "modelops.serving.v1_routes.reload_champion_model",
        lambda: reload_calls.append(object()),
    )

    response = client.post(
        "/v1/models/promote/champion",
        json={"reason": "promote staging", "reload_after_promotion": False},
        headers=ADMIN_HEADERS,
    )

    assert response.status_code == 200
    assert response.json()["reloaded"] is False
    assert reload_calls == []


def test_v1_promote_champion_missing_staging_alias_fails_and_writes_audit() -> None:
    DummyMlflowClient.versions = [DummyModelVersion("1", ["champion"])]

    response = client.post(
        "/v1/models/promote/champion",
        json={"reason": "promote staging"},
        headers=ADMIN_HEADERS,
    )

    assert response.status_code == 404
    assert response.json()["detail"]["error_code"] == "MODEL_ALIAS_NOT_FOUND"
    assert read_recent_audit_events(limit=1)[0]["event_type"] == "MODEL_PROMOTE_CHAMPION_FAILED"


def test_v1_model_aliases_endpoint_works_with_regular_api_key() -> None:
    response = client.get("/v1/models/aliases", headers=API_HEADERS)

    assert response.status_code == 200
    assert response.json()["model_name"] == "baseline-classifier"
    assert response.json()["aliases"] == {"staging": "2", "champion": "1"}
