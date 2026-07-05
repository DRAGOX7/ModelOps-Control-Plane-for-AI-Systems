from __future__ import annotations

from functools import lru_cache
from typing import Any

import pandas as pd
import pytest


class DummyModel:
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


def test_application_composition_registers_only_selected_adapter() -> None:
    from modelops.serving.adapters import create_adapter_registry

    registry = create_adapter_registry()

    assert registry.available_adapters() == ("tabular_breast_cancer",)


def test_serving_provider_returns_one_adapter_instance_per_process() -> None:
    from modelops.serving.adapters import get_prediction_adapter

    first = get_prediction_adapter()
    second = get_prediction_adapter()

    assert first is second


def test_serving_provider_injects_existing_model_cache(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import modelops.serving.adapters as serving_adapters
    import modelops.serving.prediction as prediction

    serving_adapters.clear_prediction_adapter_cache()

    model = DummyModel()
    load_calls = 0

    @lru_cache
    def load_model() -> DummyModel:
        nonlocal load_calls
        load_calls += 1
        return model

    monkeypatch.setattr(prediction, "load_champion_model", load_model)
    monkeypatch.setattr(
        prediction,
        "get_champion_model_uri",
        lambda: "models:/baseline-classifier@champion",
    )

    adapter = serving_adapters.get_prediction_adapter()
    features = adapter.preprocess(adapter.validate_input([_valid_features(), _valid_features()]))

    adapter.postprocess(adapter.predict(features))
    adapter.postprocess(adapter.predict(features))

    assert load_calls == 1
    assert model.predict_calls == 2

    load_model.cache_clear()
    serving_adapters.clear_prediction_adapter_cache()


def test_readiness_uses_selected_adapter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import modelops.serving.v1_routes as v1_routes

    class ReadyAdapter:
        def readiness_details(self) -> dict[str, Any]:
            return {"ready": True}

    monkeypatch.setattr(v1_routes, "get_prediction_adapter", lambda: ReadyAdapter())

    response = v1_routes.health_ready()

    assert response.status == "ready"


def _valid_features() -> dict[str, float]:
    return {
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
