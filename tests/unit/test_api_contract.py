from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import pandas as pd
import pytest
from fastapi.testclient import TestClient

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
def patch_model_loader(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_health_contract() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()

    assert payload["status"] == "ok"


def test_metadata_contract() -> None:
    response = client.get("/metadata")

    assert response.status_code == 200
    payload = response.json()

    assert payload["app_name"] == "modelops-control-plane"
    assert payload["environment"] == "local"
    assert payload["model_name"] == "baseline-classifier"
    assert payload["model_alias"] == "champion"


def test_predict_contract_includes_probabilities() -> None:
    response = client.post("/predict", json=VALID_FEATURES)

    assert response.status_code == 200
    payload = response.json()

    assert payload["model_name"] == "baseline-classifier"
    assert payload["model_alias"] == "champion"
    assert payload["model_uri"] == "models:/baseline-classifier@champion"
    assert payload["prediction"] == 0
    assert payload["prediction_label"] == "malignant"
    assert payload["probability_class_0"] == 0.9843
    assert payload["probability_class_1"] == 0.0157
    assert isinstance(payload["latency_ms"], float)
    assert isinstance(payload["request_id"], str)


def test_batch_predict_contract_includes_probabilities() -> None:
    response = client.post(
        "/predict/batch",
        json={"records": [VALID_FEATURES, VALID_FEATURES]},
    )

    assert response.status_code == 200
    payload = response.json()

    assert payload["model_name"] == "baseline-classifier"
    assert payload["model_alias"] == "champion"
    assert payload["model_uri"] == "models:/baseline-classifier@champion"
    assert payload["row_count"] == 2
    assert payload["prediction_distribution"] == {"0": 2}
    assert isinstance(payload["batch_id"], str)
    assert isinstance(payload["latency_ms"], float)
    assert isinstance(payload["report_path"], str)

    predictions: list[dict[str, Any]] = payload["predictions"]
    assert len(predictions) == 2

    for row_index, prediction in enumerate(predictions):
        assert prediction["row_index"] == row_index
        assert prediction["prediction"] == 0
        assert prediction["prediction_label"] == "malignant"
        assert prediction["probability_class_0"] == 0.9843
        assert prediction["probability_class_1"] == 0.0157


def test_batch_predict_file_contract_includes_probabilities() -> None:
    response = client.post(
        "/predict/batch/file",
        files={"file": ("batch.csv", _csv_content([VALID_FEATURES, VALID_FEATURES]), "text/csv")},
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

    for prediction in predictions:
        assert prediction["prediction"] == 0
        assert prediction["prediction_label"] == "malignant"
        assert prediction["probability_class_0"] == 0.9843
        assert prediction["probability_class_1"] == 0.0157


def test_batch_predict_file_returns_invalid_csv_for_missing_column() -> None:
    csv_content = b"mean radius,mean texture\n17.99,10.38\n"

    response = client.post(
        "/predict/batch/file",
        files={"file": ("batch.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 400
    payload = response.json()

    assert payload["detail"]["error_code"] == "INVALID_CSV"
    assert "missing required feature columns" in payload["detail"]["message"]


def test_batch_predict_file_returns_invalid_csv_for_empty_file() -> None:
    response = client.post(
        "/predict/batch/file",
        files={"file": ("batch.csv", b"", "text/csv")},
    )

    assert response.status_code == 400
    payload = response.json()

    assert payload["detail"]["error_code"] == "INVALID_CSV"
    assert payload["detail"]["message"] == "CSV file is empty."


def test_batch_predict_file_returns_invalid_csv_for_non_numeric_value() -> None:
    invalid_record: dict[str, object] = {
        **VALID_FEATURES,
        "mean radius": "not-a-number",
    }

    response = client.post(
        "/predict/batch/file",
        files={"file": ("batch.csv", _csv_content([invalid_record]), "text/csv")},
    )

    assert response.status_code == 400
    payload = response.json()

    assert payload["detail"]["error_code"] == "INVALID_CSV"
    assert "non-numeric values" in payload["detail"]["message"]
    assert "mean radius" in payload["detail"]["message"]


def test_metrics_contract() -> None:
    response = client.get("/metrics/")

    assert response.status_code == 200
    assert "modelops_predictions_total" in response.text


def test_predict_validation_error_contract_for_missing_fields() -> None:
    response = client.post("/predict", json={})

    assert response.status_code == 422
    payload = response.json()

    assert payload["detail"]["error_code"] == "VALIDATION_ERROR"
    assert payload["detail"]["message"] == "Request validation failed."
    assert "errors" in payload["detail"]["details"]
    assert isinstance(payload["detail"]["details"]["errors"], list)


def test_batch_predict_validation_error_contract_for_invalid_records() -> None:
    response = client.post(
        "/predict/batch",
        json={"records": [{}]},
    )

    assert response.status_code == 422
    payload = response.json()

    assert payload["detail"]["error_code"] == "VALIDATION_ERROR"
    assert payload["detail"]["message"] == "Request validation failed."
    assert "errors" in payload["detail"]["details"]
    assert isinstance(payload["detail"]["details"]["errors"], list)
