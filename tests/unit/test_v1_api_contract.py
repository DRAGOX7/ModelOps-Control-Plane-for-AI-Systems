from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from typing import Any

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from modelops.core.config import get_settings
from modelops.serving.app import app

client = TestClient(app)
API_HEADERS = {"X-API-Key": "test-api-key"}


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


def _csv_content(records: Sequence[Mapping[str, object]]) -> bytes:
    columns = list(VALID_FEATURES)
    rows = [",".join(str(record[column]) for column in columns) for record in records]
    return (",".join(columns) + "\n" + "\n".join(rows) + "\n").encode("utf-8")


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
def patch_model_loader(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("MODELOPS_API_KEY", "test-api-key")
    monkeypatch.setenv("MODELOPS_ADMIN_API_KEY", "test-admin-key")
    get_settings.cache_clear()

    monkeypatch.setattr(
        "modelops.serving.prediction.load_champion_model",
        lambda: DummyModel(),
    )
    monkeypatch.setattr(
        "modelops.serving.batch_prediction.load_champion_model",
        lambda: DummyModel(),
    )
    monkeypatch.setattr(
        "modelops.serving.prediction.get_champion_model_uri",
        lambda: "models:/baseline-classifier@champion",
    )
    monkeypatch.setattr(
        "modelops.serving.batch_prediction.get_champion_model_uri",
        lambda: "models:/baseline-classifier@champion",
    )
    monkeypatch.setattr(
        "modelops.serving.routes.get_champion_model_uri",
        lambda: "models:/baseline-classifier@champion",
    )
    yield
    get_settings.cache_clear()


def test_v1_metadata_includes_api_version() -> None:
    response = client.get("/v1/metadata")

    assert response.status_code == 200
    payload = response.json()

    assert payload["app_name"] == "modelops-control-plane"
    assert payload["environment"] == "local"
    assert payload["model_name"] == "baseline-classifier"
    assert payload["model_alias"] == "champion"
    assert payload["api_version"] == "v1"


def test_v1_models_current_contract() -> None:
    response = client.get("/v1/models/current", headers=API_HEADERS)

    assert response.status_code == 200
    assert response.json() == {
        "model_name": "baseline-classifier",
        "model_alias": "champion",
        "model_uri": "models:/baseline-classifier@champion",
    }


def test_v1_predictions_match_legacy_predict_contract() -> None:
    legacy_response = client.post("/predict", json=VALID_FEATURES)
    v1_response = client.post("/v1/predictions", json=VALID_FEATURES, headers=API_HEADERS)

    assert legacy_response.status_code == 200
    assert v1_response.status_code == 200

    legacy_payload = legacy_response.json()
    v1_payload = v1_response.json()

    assert set(v1_payload) == set(legacy_payload)
    assert v1_payload["model_name"] == legacy_payload["model_name"]
    assert v1_payload["model_alias"] == legacy_payload["model_alias"]
    assert v1_payload["model_uri"] == legacy_payload["model_uri"]
    assert v1_payload["prediction"] == legacy_payload["prediction"]
    assert v1_payload["prediction_label"] == legacy_payload["prediction_label"]
    assert v1_payload["probability_class_0"] == legacy_payload["probability_class_0"]
    assert v1_payload["probability_class_1"] == legacy_payload["probability_class_1"]
    assert isinstance(v1_payload["latency_ms"], float)
    assert isinstance(v1_payload["request_id"], str)


def test_v1_predictions_batch_contract() -> None:
    response = client.post(
        "/v1/predictions/batch",
        json={"records": [VALID_FEATURES, VALID_FEATURES]},
        headers=API_HEADERS,
    )

    assert response.status_code == 200
    payload = response.json()

    assert payload["model_name"] == "baseline-classifier"
    assert payload["model_alias"] == "champion"
    assert payload["model_uri"] == "models:/baseline-classifier@champion"
    assert payload["row_count"] == 2
    assert payload["prediction_distribution"] == {"0": 2}

    predictions: list[dict[str, Any]] = payload["predictions"]
    assert len(predictions) == 2

    for row_index, prediction in enumerate(predictions):
        assert prediction["row_index"] == row_index
        assert prediction["prediction"] == 0
        assert prediction["prediction_label"] == "malignant"
        assert prediction["probability_class_0"] == 0.9843
        assert prediction["probability_class_1"] == 0.0157


def test_v1_predictions_batch_file_contract() -> None:
    response = client.post(
        "/v1/predictions/batch/file",
        files={"file": ("batch.csv", _csv_content([VALID_FEATURES, VALID_FEATURES]), "text/csv")},
        headers=API_HEADERS,
    )

    assert response.status_code == 200
    payload = response.json()

    assert payload["model_name"] == "baseline-classifier"
    assert payload["model_alias"] == "champion"
    assert payload["model_uri"] == "models:/baseline-classifier@champion"
    assert payload["row_count"] == 2
    assert payload["prediction_distribution"] == {"0": 2}
    assert len(payload["predictions"]) == 2


def test_v1_drift_report_contract_includes_statistical_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "modelops.serving.routes.generate_drift_report",
        lambda: {
            "reference_data_path": "data/processed/train.csv",
            "inference_record_count": 25,
            "checked_feature_count": 1,
            "drifted_feature_count": 1,
            "drift_detected": True,
            "drift_severity": "high",
            "insufficient_data": False,
            "method": "psi+ks+relative_mean",
            "thresholds": {
                "psi_low": 0.1,
                "psi_high": 0.25,
                "ks_p_value": 0.05,
                "min_records": 20,
                "relative_mean_difference": 0.25,
            },
            "relative_mean_diff_threshold": 0.25,
            "drifted_features": ["mean radius"],
            "top_drifted_features": [{"feature": "mean radius", "psi": 0.35, "severity": "high"}],
            "feature_results": [
                {
                    "feature": "mean radius",
                    "reference_mean": 10.0,
                    "current_mean": 20.0,
                    "relative_mean_difference": 1.0,
                    "psi": 0.35,
                    "ks_statistic": 1.0,
                    "ks_p_value": 0.01,
                    "drift_severity": "high",
                    "drift_detected": True,
                }
            ],
        },
    )

    response = client.get("/v1/monitoring/drift/report", headers=API_HEADERS)

    assert response.status_code == 200
    payload = response.json()
    assert payload["method"] == "psi+ks+relative_mean"
    assert payload["drift_severity"] == "high"
    assert payload["insufficient_data"] is False
    assert payload["thresholds"]["psi_high"] == 0.25
    assert payload["top_drifted_features"][0]["feature"] == "mean radius"
    assert payload["feature_results"][0]["psi"] == 0.35
    assert payload["feature_results"][0]["ks_p_value"] == 0.01
