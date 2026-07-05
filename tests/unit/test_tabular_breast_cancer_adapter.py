from __future__ import annotations

from typing import Any

import pandas as pd
import pytest

from modelops.adapters import AdapterRegistry
from modelops.tasks.tabular_breast_cancer.contract import (
    BREAST_CANCER_CLASS_LABELS,
    get_breast_cancer_feature_columns,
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


class DataFrameProbabilityModel:
    def __init__(self) -> None:
        self.predict_calls = 0

    def predict(self, model_input: pd.DataFrame) -> pd.DataFrame:
        self.predict_calls += 1
        return pd.DataFrame(
            {
                "prediction": [0 for _ in range(len(model_input))],
                "probability_class_0": [0.9843 for _ in range(len(model_input))],
                "probability_class_1": [0.0157 for _ in range(len(model_input))],
            }
        )


class ArrayPredictionModel:
    def predict(self, model_input: pd.DataFrame) -> list[int]:
        return [1 for _ in range(len(model_input))]

    def predict_proba(self, model_input: pd.DataFrame) -> list[list[float]]:
        return [[0.22, 0.78] for _ in range(len(model_input))]


def test_tabular_breast_cancer_adapter_implements_complete_lifecycle() -> None:
    from modelops.tasks.tabular_breast_cancer.adapter import TabularBreastCancerAdapter

    model = DataFrameProbabilityModel()
    adapter = TabularBreastCancerAdapter(
        model_loader=lambda: model,
        model_uri_provider=lambda: "models:/baseline-classifier@champion",
    )

    validated = adapter.validate_input([VALID_FEATURES])
    features = adapter.preprocess(validated)
    raw_predictions = adapter.predict(features)
    predictions = adapter.postprocess(raw_predictions)

    assert adapter.adapter_name == "tabular_breast_cancer"
    assert list(features.columns) == get_breast_cancer_feature_columns()
    assert predictions[0].prediction == 0
    assert predictions[0].prediction_label == "malignant"
    assert predictions[0].probability_class_0 == 0.9843
    assert predictions[0].probability_class_1 == 0.0157
    assert adapter.readiness_details() == {
        "adapter_name": "tabular_breast_cancer",
        "model_uri": "models:/baseline-classifier@champion",
        "ready": True,
    }


def test_tabular_breast_cancer_adapter_preserves_probability_fallback() -> None:
    from modelops.tasks.tabular_breast_cancer.adapter import TabularBreastCancerAdapter

    adapter = TabularBreastCancerAdapter(
        model_loader=lambda: ArrayPredictionModel(),
        model_uri_provider=lambda: "models:/baseline-classifier@champion",
    )

    features = adapter.preprocess(adapter.validate_input([VALID_FEATURES]))
    predictions = adapter.postprocess(adapter.predict(features))

    assert predictions[0].prediction == 1
    assert predictions[0].prediction_label == "benign"
    assert predictions[0].probability_class_0 == 0.22
    assert predictions[0].probability_class_1 == 0.78


def test_tabular_breast_cancer_adapter_uses_vectorized_batch_prediction() -> None:
    from modelops.tasks.tabular_breast_cancer.adapter import TabularBreastCancerAdapter

    model = DataFrameProbabilityModel()
    adapter = TabularBreastCancerAdapter(
        model_loader=lambda: model,
        model_uri_provider=lambda: "models:/baseline-classifier@champion",
    )

    features = adapter.preprocess(adapter.validate_input([VALID_FEATURES, VALID_FEATURES]))
    predictions = adapter.postprocess(adapter.predict(features))

    assert model.predict_calls == 1
    assert len(predictions) == 2
    assert [prediction.prediction_label for prediction in predictions] == [
        "malignant",
        "malignant",
    ]


def test_feature_order_and_label_mapping_are_unchanged() -> None:
    from modelops.tasks.tabular_breast_cancer.adapter import TabularBreastCancerAdapter

    adapter = TabularBreastCancerAdapter(
        model_loader=lambda: DataFrameProbabilityModel(),
        model_uri_provider=lambda: "models:/baseline-classifier@champion",
    )

    features = adapter.preprocess(adapter.validate_input([dict(reversed(VALID_FEATURES.items()))]))

    assert list(features.columns) == get_breast_cancer_feature_columns()
    assert adapter.class_labels == BREAST_CANCER_CLASS_LABELS


def test_registry_creates_tabular_breast_cancer_adapter() -> None:
    from modelops.tasks.tabular_breast_cancer.adapter import TabularBreastCancerAdapter

    registry = AdapterRegistry()
    registry.register(
        "tabular_breast_cancer",
        lambda **kwargs: TabularBreastCancerAdapter(**kwargs),
    )

    adapter = registry.create(
        "tabular_breast_cancer",
        model_loader=lambda: DataFrameProbabilityModel(),
        model_uri_provider=lambda: "models:/baseline-classifier@champion",
    )

    assert isinstance(adapter, TabularBreastCancerAdapter)
    assert adapter.adapter_name == "tabular_breast_cancer"


def test_readiness_fails_safely_when_model_loading_fails() -> None:
    from modelops.tasks.tabular_breast_cancer.adapter import TabularBreastCancerAdapter

    def fail_load() -> Any:
        raise RuntimeError("model unavailable")

    adapter = TabularBreastCancerAdapter(
        model_loader=fail_load,
        model_uri_provider=lambda: "models:/baseline-classifier@champion",
    )

    with pytest.raises(RuntimeError, match="model unavailable"):
        adapter.readiness_details()
