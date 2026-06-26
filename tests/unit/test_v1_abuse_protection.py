from __future__ import annotations

from collections.abc import Iterator

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from modelops.core.config import get_settings
from modelops.serving.app import app
from modelops.serving.rate_limit import rate_limiter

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


def _csv_content(records: list[dict[str, float]]) -> bytes:
    columns = list(VALID_FEATURES)
    lines = [",".join(columns)]
    for record in records:
        lines.append(",".join(str(record[column]) for column in columns))
    return ("\n".join(lines) + "\n").encode("utf-8")


@pytest.fixture(autouse=True)
def configure_limits_and_mocks(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("MODELOPS_API_KEY", "test-api-key")
    monkeypatch.setenv("MODELOPS_ADMIN_API_KEY", "test-admin-key")
    monkeypatch.setenv("MODELOPS_RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("MODELOPS_RATE_LIMIT_REQUESTS", "2")
    monkeypatch.setenv("MODELOPS_RATE_LIMIT_WINDOW_SECONDS", "60")
    monkeypatch.setenv("MODELOPS_MAX_BATCH_ROWS", "2")
    monkeypatch.setenv("MODELOPS_MAX_CSV_UPLOAD_BYTES", "100")
    monkeypatch.setenv("MODELOPS_MAX_JSON_BODY_BYTES", "1048576")
    get_settings.cache_clear()
    rate_limiter.reset()

    monkeypatch.setattr(
        "modelops.serving.prediction.load_champion_model",
        lambda: DummyModel(),
    )
    monkeypatch.setattr(
        "modelops.serving.prediction.get_champion_model_uri",
        lambda: "models:/baseline-classifier@champion",
    )
    monkeypatch.setattr(
        "modelops.serving.batch_prediction.load_champion_model",
        lambda: DummyModel(),
    )
    monkeypatch.setattr(
        "modelops.serving.batch_prediction.get_champion_model_uri",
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
    rate_limiter.reset()
    get_settings.cache_clear()


def test_protected_endpoint_is_allowed_under_rate_limit() -> None:
    response = client.post(
        "/v1/predictions",
        json=VALID_FEATURES,
        headers={"X-API-Key": "test-api-key"},
    )

    assert response.status_code == 200


def test_protected_endpoint_returns_429_after_exceeding_rate_limit() -> None:
    headers = {"X-API-Key": "test-api-key"}

    assert client.post("/v1/predictions", json=VALID_FEATURES, headers=headers).status_code == 200
    assert client.post("/v1/predictions", json=VALID_FEATURES, headers=headers).status_code == 200
    response = client.post("/v1/predictions", json=VALID_FEATURES, headers=headers)

    assert response.status_code == 429
    assert response.json()["detail"]["error_code"] == "RATE_LIMIT_EXCEEDED"


def test_rate_limit_is_per_api_key() -> None:
    regular_headers = {"X-API-Key": "test-api-key"}
    admin_headers = {"X-API-Key": "test-admin-key"}

    assert (
        client.post("/v1/predictions", json=VALID_FEATURES, headers=regular_headers).status_code
        == 200
    )
    assert (
        client.post("/v1/predictions", json=VALID_FEATURES, headers=regular_headers).status_code
        == 200
    )
    response = client.post("/v1/models/reload", headers=admin_headers)

    assert response.status_code == 200


def test_public_endpoints_still_work_without_api_key() -> None:
    assert client.get("/v1/health").status_code == 200
    assert client.get("/v1/metadata").status_code == 200


def test_batch_rows_over_limit_are_rejected() -> None:
    response = client.post(
        "/v1/predictions/batch",
        json={"records": [VALID_FEATURES, VALID_FEATURES, VALID_FEATURES]},
        headers={"X-API-Key": "test-api-key"},
    )

    assert response.status_code == 413
    assert response.json()["detail"]["error_code"] == "BATCH_SIZE_EXCEEDED"


def test_csv_upload_over_limit_is_rejected() -> None:
    csv_content = _csv_content([VALID_FEATURES, VALID_FEATURES])

    response = client.post(
        "/v1/predictions/batch/file",
        files={"file": ("batch.csv", csv_content, "text/csv")},
        headers={"X-API-Key": "test-api-key"},
    )

    assert response.status_code == 413
    assert response.json()["detail"]["error_code"] == "PAYLOAD_TOO_LARGE"


def test_json_body_over_limit_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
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
    assert response.json()["detail"]["error_code"] == "PAYLOAD_TOO_LARGE"


def test_rate_limiting_can_be_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODELOPS_RATE_LIMIT_ENABLED", "false")
    get_settings.cache_clear()
    headers = {"X-API-Key": "test-api-key"}

    for _ in range(3):
        response = client.post("/v1/predictions", json=VALID_FEATURES, headers=headers)
        assert response.status_code == 200
