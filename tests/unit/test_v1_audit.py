from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from modelops.audit.logger import read_recent_audit_events
from modelops.core.config import get_settings
from modelops.serving.app import app
from modelops.serving.rate_limit import rate_limiter

client = TestClient(app)

API_HEADERS = {"X-API-Key": "test-api-key"}
ADMIN_HEADERS = {"X-API-Key": "test-admin-key"}

VALID_FEATURES: dict[str, float] = {
    "mean radius": 17.99,
    "mean texture": 10.38,
    "mean perimeter": 122.8,
    "mean area": 1001.0,
    "mean smoothness": 0.1184,
    "mean compactness": 0.2776,
    "mean concavity": 0.3001,
    "mean concave points": 0.1471,
    "mean symmetry": 0.2419,
    "mean fractal dimension": 0.07871,
    "radius error": 1.095,
    "texture error": 0.9053,
    "perimeter error": 8.589,
    "area error": 153.4,
    "smoothness error": 0.006399,
    "compactness error": 0.04904,
    "concavity error": 0.05373,
    "concave points error": 0.01587,
    "symmetry error": 0.03003,
    "fractal dimension error": 0.006193,
    "worst radius": 25.38,
    "worst texture": 17.33,
    "worst perimeter": 184.6,
    "worst area": 2019.0,
    "worst smoothness": 0.1622,
    "worst compactness": 0.6656,
    "worst concavity": 0.7119,
    "worst concave points": 0.2654,
    "worst symmetry": 0.4601,
    "worst fractal dimension": 0.1189,
}


class DummyModel:
    def predict(self, model_input: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "prediction": [0 for _ in range(len(model_input))],
                "probability_class_0": [0.9843 for _ in range(len(model_input))],
                "probability_class_1": [0.0157 for _ in range(len(model_input))],
            }
        )


class DummyModelVersion:
    def __init__(self, version: str, aliases: list[str] | None = None) -> None:
        self.version = version
        self.creation_timestamp = 1000
        self.last_updated_timestamp = 2000
        self.current_stage = "None"
        self.aliases = aliases or []
        self.run_id = "run-1"
        self.status = "READY"


class DummyMlflowClient:
    def __init__(self) -> None:
        self.versions = [
            DummyModelVersion(version="1", aliases=[]),
            DummyModelVersion(version="2", aliases=["champion"]),
        ]

    def search_model_versions(self, filter_string: str) -> list[DummyModelVersion]:
        return self.versions

    def get_model_version_by_alias(self, name: str, alias: str) -> DummyModelVersion:
        return self.versions[1]

    def set_registered_model_alias(self, name: str, alias: str, version: str) -> None:
        return None


@pytest.fixture(autouse=True)
def configure_audit_test(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Path]:
    audit_path = tmp_path / "audit" / "audit-log.jsonl"
    monkeypatch.setenv("MODELOPS_API_KEY", "test-api-key")
    monkeypatch.setenv("MODELOPS_ADMIN_API_KEY", "test-admin-key")
    monkeypatch.setenv("MODELOPS_RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("MODELOPS_RATE_LIMIT_REQUESTS", "10")
    monkeypatch.setenv("MODELOPS_RATE_LIMIT_WINDOW_SECONDS", "60")
    monkeypatch.setenv("MODELOPS_MAX_JSON_BODY_BYTES", "1048576")
    monkeypatch.setenv("MODELOPS_MAX_BATCH_ROWS", "1")
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_ENABLED", "true")
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_PATH", str(audit_path))
    get_settings.cache_clear()
    rate_limiter.reset()

    monkeypatch.setattr("modelops.serving.prediction.load_champion_model", lambda: DummyModel())
    monkeypatch.setattr(
        "modelops.serving.prediction.get_champion_model_uri",
        lambda: "models:/baseline-classifier@champion",
    )
    monkeypatch.setattr("modelops.serving.routes.reload_champion_model", lambda: DummyModel())
    monkeypatch.setattr(
        "modelops.serving.routes.get_champion_model_uri",
        lambda: "models:/baseline-classifier@champion",
    )
    monkeypatch.setattr("modelops.registry.rollback.MlflowClient", DummyMlflowClient)
    monkeypatch.setattr("modelops.serving.v1_routes.reload_champion_model", lambda: object())

    yield audit_path
    get_settings.cache_clear()
    rate_limiter.reset()


def _events(audit_path: Path) -> list[dict[str, Any]]:
    if not audit_path.exists():
        return []
    return [
        json.loads(line) for line in audit_path.read_text(encoding="utf-8").splitlines() if line
    ]


def test_auth_failure_writes_audit_event(configure_audit_test: Path) -> None:
    response = client.post(
        "/v1/predictions",
        json=VALID_FEATURES,
        headers={"X-API-Key": "wrong-key"},
    )

    assert response.status_code == 401
    events = _events(configure_audit_test)
    assert events[-1]["event_type"] == "AUTH_FAILED"
    assert events[-1]["route"] == "/v1/predictions"
    assert "wrong-key" not in configure_audit_test.read_text(encoding="utf-8")


def test_rate_limit_failure_writes_audit_event(
    configure_audit_test: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MODELOPS_RATE_LIMIT_REQUESTS", "1")
    get_settings.cache_clear()
    rate_limiter.reset()

    first_response = client.post("/v1/predictions", json=VALID_FEATURES, headers=API_HEADERS)
    assert first_response.status_code == 200
    response = client.post("/v1/predictions", json=VALID_FEATURES, headers=API_HEADERS)

    assert response.status_code == 429
    assert _events(configure_audit_test)[-1]["event_type"] == "RATE_LIMIT_EXCEEDED"


def test_payload_rejection_writes_audit_event(
    configure_audit_test: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MODELOPS_MAX_JSON_BODY_BYTES", "100")
    get_settings.cache_clear()

    response = client.post(
        "/v1/predictions",
        content="{}" * 100,
        headers={
            "Content-Type": "application/json",
            "X-API-Key": "test-api-key",
        },
    )

    assert response.status_code == 413
    assert _events(configure_audit_test)[-1]["event_type"] == "PAYLOAD_REJECTED"


def test_batch_rejection_writes_audit_event(configure_audit_test: Path) -> None:
    response = client.post(
        "/v1/predictions/batch",
        json={"records": [VALID_FEATURES, VALID_FEATURES]},
        headers=API_HEADERS,
    )

    assert response.status_code == 413
    assert _events(configure_audit_test)[-1]["event_type"] == "BATCH_REJECTED"


def test_rollback_success_writes_audit_events(configure_audit_test: Path) -> None:
    response = client.post(
        "/v1/models/rollback",
        json={"target_version": "1", "reason": "restore previous champion"},
        headers=ADMIN_HEADERS,
    )

    assert response.status_code == 200
    event_types = [event["event_type"] for event in _events(configure_audit_test)]
    assert "MODEL_ROLLBACK_REQUESTED" in event_types
    assert "MODEL_ROLLBACK_SUCCEEDED" in event_types


def test_rollback_failure_writes_audit_event(
    configure_audit_test: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_reload() -> object:
        raise RuntimeError("reload failed")

    monkeypatch.setattr("modelops.serving.v1_routes.reload_champion_model", fail_reload)

    response = client.post(
        "/v1/models/rollback",
        json={"target_version": "1", "reason": "restore previous champion"},
        headers=ADMIN_HEADERS,
    )

    assert response.status_code == 500
    assert _events(configure_audit_test)[-1]["event_type"] == "MODEL_ROLLBACK_FAILED"


def test_audit_endpoint_requires_admin_key() -> None:
    response = client.get("/v1/audit/events", headers=API_HEADERS)

    assert response.status_code == 403


def test_audit_endpoint_returns_recent_events(configure_audit_test: Path) -> None:
    client.post(
        "/v1/models/reload",
        headers=ADMIN_HEADERS,
    )

    response = client.get("/v1/audit/events?limit=5", headers=ADMIN_HEADERS)

    assert response.status_code == 200
    payload = response.json()
    assert payload["event_count"] >= 1
    assert payload["events"][0]["event_type"] == read_recent_audit_events(limit=1)[0]["event_type"]
