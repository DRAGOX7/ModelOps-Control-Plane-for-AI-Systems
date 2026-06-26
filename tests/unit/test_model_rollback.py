from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from modelops.core.config import get_settings
from modelops.serving.app import app

client = TestClient(app)

API_HEADERS = {"X-API-Key": "test-api-key"}
ADMIN_HEADERS = {"X-API-Key": "test-admin-key"}


class DummyModelVersion:
    def __init__(
        self,
        version: str,
        aliases: list[str] | None = None,
        run_id: str = "run-1",
    ) -> None:
        self.version = version
        self.creation_timestamp = 1000
        self.last_updated_timestamp = 2000
        self.current_stage = "None"
        self.aliases = aliases or []
        self.run_id = run_id
        self.status = "READY"


class DummyMlflowClient:
    alias_updates: list[tuple[str, str, str]] = []

    def __init__(self) -> None:
        self.versions = [
            DummyModelVersion(version="1", aliases=[]),
            DummyModelVersion(version="2", aliases=["champion"], run_id="run-2"),
        ]

    def search_model_versions(self, filter_string: str) -> list[DummyModelVersion]:
        assert filter_string == "name = 'baseline-classifier'"
        return self.versions

    def get_model_version_by_alias(self, name: str, alias: str) -> DummyModelVersion:
        assert name == "baseline-classifier"
        assert alias == "champion"
        return self.versions[1]

    def set_registered_model_alias(self, name: str, alias: str, version: str) -> None:
        self.alias_updates.append((name, alias, version))


@pytest.fixture(autouse=True)
def configure_auth_and_registry(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    DummyMlflowClient.alias_updates = []
    monkeypatch.setenv("MODELOPS_API_KEY", "test-api-key")
    monkeypatch.setenv("MODELOPS_ADMIN_API_KEY", "test-admin-key")
    get_settings.cache_clear()

    monkeypatch.setattr(
        "modelops.registry.rollback.MlflowClient",
        DummyMlflowClient,
    )
    monkeypatch.setattr(
        "modelops.serving.v1_routes.reload_champion_model",
        lambda: object(),
    )
    yield
    get_settings.cache_clear()


def test_v1_models_versions_returns_mocked_versions() -> None:
    response = client.get("/v1/models/versions", headers=API_HEADERS)

    assert response.status_code == 200
    payload = response.json()

    assert payload["model_name"] == "baseline-classifier"
    assert [version["version"] for version in payload["versions"]] == ["1", "2"]
    assert payload["versions"][0]["is_champion"] is False
    assert payload["versions"][1]["is_champion"] is True
    assert payload["versions"][1]["aliases"] == ["champion"]
    assert payload["versions"][1]["run_id"] == "run-2"


def test_v1_models_rollback_validates_non_empty_reason() -> None:
    response = client.post(
        "/v1/models/rollback",
        json={"target_version": "1", "reason": "   "},
        headers=ADMIN_HEADERS,
    )

    assert response.status_code == 422
    assert response.json()["detail"]["error_code"] == "VALIDATION_ERROR"


def test_v1_models_rollback_validates_target_version_exists() -> None:
    response = client.post(
        "/v1/models/rollback",
        json={"target_version": "99", "reason": "restore previous champion"},
        headers=ADMIN_HEADERS,
    )

    assert response.status_code == 404
    assert response.json()["detail"]["error_code"] == "MODEL_VERSION_NOT_FOUND"


def test_v1_models_rollback_updates_champion_alias_with_admin_key() -> None:
    response = client.post(
        "/v1/models/rollback",
        json={"target_version": "1", "reason": "restore previous champion"},
        headers=ADMIN_HEADERS,
    )

    assert response.status_code == 200
    payload = response.json()

    assert DummyMlflowClient.alias_updates == [("baseline-classifier", "champion", "1")]
    assert payload["model_name"] == "baseline-classifier"
    assert payload["target_version"] == "1"
    assert payload["alias"] == "champion"
    assert payload["rollback_applied"] is True
    assert payload["reloaded"] is True
    assert payload["reason"] == "restore previous champion"
    assert payload["previous_champion_version"] == "2"
    assert payload["current_champion_version"] == "1"
    assert isinstance(payload["timestamp_utc"], str)


def test_v1_models_rollback_reload_false_does_not_call_reload(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reload_calls: list[Any] = []

    def track_reload() -> object:
        reload_calls.append(object())
        return object()

    monkeypatch.setattr("modelops.serving.v1_routes.reload_champion_model", track_reload)

    response = client.post(
        "/v1/models/rollback",
        json={
            "target_version": "1",
            "reason": "restore previous champion",
            "reload_after_rollback": False,
        },
        headers=ADMIN_HEADERS,
    )

    assert response.status_code == 200
    assert response.json()["reloaded"] is False
    assert reload_calls == []
