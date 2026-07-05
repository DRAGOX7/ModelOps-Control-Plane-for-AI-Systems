from __future__ import annotations

from collections.abc import Iterator

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from modelops.core.config import get_settings
from modelops.serving.adapters import clear_prediction_adapter_cache
from modelops.serving.app import app

client = TestClient(app)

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


@pytest.fixture(autouse=True)
def configure_auth_and_mocks(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("MODELOPS_API_KEY", "test-api-key")
    monkeypatch.setenv("MODELOPS_ADMIN_API_KEY", "test-admin-key")
    get_settings.cache_clear()
    clear_prediction_adapter_cache()

    monkeypatch.setattr(
        "modelops.serving.prediction.load_champion_model",
        lambda: DummyModel(),
    )
    monkeypatch.setattr(
        "modelops.serving.prediction.get_champion_model_uri",
        lambda: "models:/baseline-classifier@champion",
    )
    monkeypatch.setattr(
        "modelops.serving.routes.reload_champion_model",
        lambda: DummyModel(),
    )
    monkeypatch.setattr(
        "modelops.serving.routes.get_champion_model_uri",
        lambda: "models:/baseline-classifier@champion",
    )

    yield
    clear_prediction_adapter_cache()
    get_settings.cache_clear()


def test_v1_health_works_without_api_key() -> None:
    response = client.get("/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_v1_health_live_works_without_api_key() -> None:
    response = client.get("/v1/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_v1_health_ready_works_without_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "modelops.serving.prediction.load_champion_model",
        lambda: DummyModel(),
    )

    response = client.get("/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_v1_health_ready_returns_503_when_model_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_to_load_model() -> object:
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(
        "modelops.serving.prediction.load_champion_model",
        fail_to_load_model,
    )

    response = client.get("/v1/health/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == {
        "error_code": "MODEL_NOT_READY",
        "message": "Model serving path is not ready.",
        "details": {"reason": "model unavailable"},
    }


def test_v1_metadata_works_without_api_key() -> None:
    response = client.get("/v1/metadata")

    assert response.status_code == 200
    assert response.json()["api_version"] == "v1"


def test_v1_predictions_returns_401_without_api_key() -> None:
    response = client.post("/v1/predictions", json=VALID_FEATURES)

    assert response.status_code == 401
    assert response.json()["detail"] == {
        "error_code": "AUTHENTICATION_FAILED",
        "message": "Missing or invalid API key.",
        "details": {},
    }


def test_v1_predictions_returns_401_with_wrong_api_key() -> None:
    response = client.post(
        "/v1/predictions",
        json=VALID_FEATURES,
        headers={"X-API-Key": "wrong-key"},
    )

    assert response.status_code == 401
    assert response.json()["detail"]["error_code"] == "AUTHENTICATION_FAILED"


def test_v1_predictions_works_with_correct_api_key() -> None:
    response = client.post(
        "/v1/predictions",
        json=VALID_FEATURES,
        headers={"X-API-Key": "test-api-key"},
    )

    assert response.status_code == 200
    assert response.json()["prediction_label"] == "malignant"


def test_v1_models_reload_returns_401_without_api_key() -> None:
    response = client.post("/v1/models/reload")

    assert response.status_code == 401
    assert response.json()["detail"]["error_code"] == "AUTHENTICATION_FAILED"


def test_v1_models_reload_returns_403_with_regular_api_key() -> None:
    response = client.post(
        "/v1/models/reload",
        headers={"X-API-Key": "test-api-key"},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == {
        "error_code": "AUTHORIZATION_FAILED",
        "message": "Admin API key required.",
        "details": {},
    }


def test_v1_models_reload_works_with_admin_api_key() -> None:
    response = client.post(
        "/v1/models/reload",
        headers={"X-API-Key": "test-admin-key"},
    )

    assert response.status_code == 200
    assert response.json()["reloaded"] is True


def test_v1_models_versions_returns_401_without_api_key() -> None:
    response = client.get("/v1/models/versions")

    assert response.status_code == 401
    assert response.json()["detail"]["error_code"] == "AUTHENTICATION_FAILED"


def test_v1_models_rollback_returns_401_without_api_key() -> None:
    response = client.post(
        "/v1/models/rollback",
        json={"target_version": "1", "reason": "restore previous champion"},
    )

    assert response.status_code == 401
    assert response.json()["detail"]["error_code"] == "AUTHENTICATION_FAILED"


def test_v1_models_rollback_returns_403_with_regular_api_key() -> None:
    response = client.post(
        "/v1/models/rollback",
        json={"target_version": "1", "reason": "restore previous champion"},
        headers={"X-API-Key": "test-api-key"},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == {
        "error_code": "AUTHORIZATION_FAILED",
        "message": "Admin API key required.",
        "details": {},
    }


def test_legacy_predict_still_works_without_api_key() -> None:
    response = client.post("/predict", json=VALID_FEATURES)

    assert response.status_code == 200
    assert response.json()["prediction_label"] == "malignant"
