from __future__ import annotations

from typing import Any

import pytest

from modelops.adapters.base import ModelAdapter


class IncompleteAdapter(ModelAdapter[Any, Any, Any, Any, Any]):
    @property
    def adapter_name(self) -> str:
        return "incomplete"


class FakeAdapter(ModelAdapter[dict[str, Any], dict[str, Any], list[float], int, dict[str, Any]]):
    @property
    def adapter_name(self) -> str:
        return "fake"

    def load_model(self) -> str:
        return "loaded"

    def validate_input(self, raw_input: dict[str, Any]) -> dict[str, Any]:
        if "value" not in raw_input:
            raise ValueError("value is required")
        return raw_input

    def preprocess(self, validated_input: dict[str, Any]) -> list[float]:
        return [float(validated_input["value"])]

    def predict(self, model_input: list[float]) -> int:
        return int(model_input[0] > 0.5)

    def postprocess(self, raw_prediction: int) -> dict[str, Any]:
        return {"prediction": raw_prediction}

    def readiness_details(self) -> dict[str, Any]:
        return {"ready": True, "adapter": self.adapter_name}


def test_incomplete_adapters_cannot_be_instantiated() -> None:
    adapter_class: type[Any] = IncompleteAdapter

    with pytest.raises(TypeError):
        adapter_class()


def test_valid_adapter_implements_lifecycle() -> None:
    adapter = FakeAdapter()

    assert adapter.adapter_name == "fake"
    assert adapter.load_model() == "loaded"

    validated_input = adapter.validate_input({"value": "1"})
    model_input = adapter.preprocess(validated_input)
    raw_prediction = adapter.predict(model_input)
    response = adapter.postprocess(raw_prediction)

    assert response == {"prediction": 1}
    assert adapter.readiness_details() == {"ready": True, "adapter": "fake"}
