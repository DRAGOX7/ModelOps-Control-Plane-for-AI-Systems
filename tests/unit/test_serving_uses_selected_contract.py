from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import pandas as pd
import pytest

from modelops.serving.batch_prediction import (
    predict_breast_cancer_batch,
    predict_breast_cancer_batch_csv,
)
from modelops.serving.prediction import predict_breast_cancer
from modelops.serving.schemas import BatchPredictionRequest, BreastCancerPredictionRequest
from modelops.tasks.tabular_breast_cancer.adapter import (
    TabularPredictionResult,
    TabularRawPrediction,
)
from modelops.tasks.tabular_breast_cancer.api_contract import (
    TabularBreastCancerServingContract,
)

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


class SpyAdapter:
    def validate_input(self, raw_input: list[dict[str, float]]) -> list[dict[str, float]]:
        return raw_input

    def preprocess(self, validated_input: list[dict[str, float]]) -> pd.DataFrame:
        return pd.DataFrame.from_records(validated_input)

    def predict(self, model_input: pd.DataFrame) -> TabularRawPrediction:
        return TabularRawPrediction(
            model=object(),
            features=model_input,
            model_output=[0 for _ in range(len(model_input))],
        )

    def postprocess(
        self,
        raw_prediction: TabularRawPrediction,
    ) -> list[TabularPredictionResult]:
        return [
            TabularPredictionResult(
                prediction=0,
                prediction_label="malignant",
                probability_class_0=0.9843,
                probability_class_1=0.0157,
            )
            for _ in range(len(raw_prediction.features))
        ]


class SpyContract(TabularBreastCancerServingContract):
    def __init__(self) -> None:
        self.single_calls = 0
        self.batch_calls = 0
        self.file_calls = 0

    def single_request_to_adapter_input(
        self,
        request: BreastCancerPredictionRequest,
    ) -> list[Mapping[str, float]]:
        self.single_calls += 1
        return [request.to_feature_dict()]

    def batch_request_to_adapter_input(
        self,
        request: BatchPredictionRequest,
    ) -> list[Mapping[str, float]]:
        self.batch_calls += 1
        return [record.to_feature_dict() for record in request.records]

    def file_content_to_batch_request(self, content: bytes) -> BatchPredictionRequest:
        self.file_calls += 1
        return super().file_content_to_batch_request(content)


def test_single_prediction_uses_selected_serving_contract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spy_contract = SpyContract()
    monkeypatch.setattr("modelops.serving.prediction.get_prediction_adapter", SpyAdapter)
    monkeypatch.setattr("modelops.serving.prediction.get_serving_contract", lambda: spy_contract)

    predict_breast_cancer(BreastCancerPredictionRequest.model_validate(VALID_FEATURES))

    assert spy_contract.single_calls == 1


def test_json_batch_prediction_uses_selected_serving_contract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spy_contract = SpyContract()
    monkeypatch.setattr("modelops.serving.batch_prediction.get_prediction_adapter", SpyAdapter)
    monkeypatch.setattr(
        "modelops.serving.batch_prediction.get_serving_contract",
        lambda: spy_contract,
    )
    monkeypatch.setattr(
        "modelops.serving.batch_prediction.write_batch_prediction_report",
        lambda report: Path("reports/batch_predictions/batch.json"),
    )

    request = BatchPredictionRequest.model_validate({"records": [VALID_FEATURES, VALID_FEATURES]})
    predict_breast_cancer_batch(request)

    assert spy_contract.batch_calls == 1


def test_csv_batch_prediction_uses_selected_serving_contract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spy_contract = SpyContract()
    monkeypatch.setattr("modelops.serving.batch_prediction.get_prediction_adapter", SpyAdapter)
    monkeypatch.setattr(
        "modelops.serving.batch_prediction.get_serving_contract",
        lambda: spy_contract,
    )
    monkeypatch.setattr(
        "modelops.serving.batch_prediction.write_batch_prediction_report",
        lambda report: Path("reports/batch_predictions/batch.json"),
    )
    columns = list(VALID_FEATURES)
    values = [str(VALID_FEATURES[column]) for column in columns]
    csv_content = (",".join(columns) + "\n" + ",".join(values) + "\n").encode("utf-8")

    predict_breast_cancer_batch_csv(csv_content)

    assert spy_contract.file_calls == 1
