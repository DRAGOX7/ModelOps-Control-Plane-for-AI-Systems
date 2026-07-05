from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import pandas as pd

from modelops.adapters import ModelAdapter
from modelops.tasks.tabular_breast_cancer.contract import (
    BREAST_CANCER_CLASS_LABELS,
    build_breast_cancer_feature_frame,
)


@dataclass(frozen=True)
class TabularPredictionResult:
    prediction: int
    prediction_label: str
    probability_class_0: float | None
    probability_class_1: float | None


@dataclass(frozen=True)
class TabularRawPrediction:
    model: Any
    features: pd.DataFrame
    model_output: Any


class TabularBreastCancerAdapter(
    ModelAdapter[
        Sequence[Mapping[str, float]],
        list[Mapping[str, float]],
        pd.DataFrame,
        TabularRawPrediction,
        list[TabularPredictionResult],
    ]
):
    """ModelAdapter implementation for the breast-cancer tabular workload."""

    def __init__(
        self,
        *,
        model_loader: Callable[[], Any],
        model_uri_provider: Callable[[], str],
    ) -> None:
        self._model_loader = model_loader
        self._model_uri_provider = model_uri_provider
        self.class_labels = BREAST_CANCER_CLASS_LABELS

    @property
    def adapter_name(self) -> str:
        return "tabular_breast_cancer"

    def load_model(self) -> Any:
        return self._model_loader()

    def validate_input(
        self,
        raw_input: Sequence[Mapping[str, float]],
    ) -> list[Mapping[str, float]]:
        return list(raw_input)

    def preprocess(self, validated_input: list[Mapping[str, float]]) -> pd.DataFrame:
        return build_breast_cancer_feature_frame(validated_input)

    def predict(self, model_input: pd.DataFrame) -> TabularRawPrediction:
        model = self.load_model()
        model_output = model.predict(model_input)
        return TabularRawPrediction(
            model=model,
            features=model_input,
            model_output=model_output,
        )

    def postprocess(
        self,
        raw_prediction: TabularRawPrediction,
    ) -> list[TabularPredictionResult]:
        return [
            self._build_prediction_result(raw_prediction, row_index)
            for row_index in range(len(raw_prediction.features))
        ]

    def readiness_details(self) -> Mapping[str, Any]:
        self.load_model()
        return {
            "adapter_name": self.adapter_name,
            "model_uri": self._model_uri_provider(),
            "ready": True,
        }

    def _build_prediction_result(
        self,
        raw_prediction: TabularRawPrediction,
        row_index: int,
    ) -> TabularPredictionResult:
        prediction = _extract_prediction_value(
            model_output=raw_prediction.model_output,
            row_index=row_index,
        )
        probability_class_0, probability_class_1 = _extract_probability_values(
            model_output=raw_prediction.model_output,
            model=raw_prediction.model,
            features=raw_prediction.features,
            row_index=row_index,
        )

        return TabularPredictionResult(
            prediction=prediction,
            prediction_label=self.class_labels.get(prediction, "unknown"),
            probability_class_0=probability_class_0,
            probability_class_1=probability_class_1,
        )


def extract_probabilities(
    model: Any,
    features: pd.DataFrame,
) -> tuple[float | None, float | None]:
    predict_proba = getattr(model, "predict_proba", None)

    if not callable(predict_proba):
        return None, None

    probabilities = predict_proba(features)[0]
    return float(probabilities[0]), float(probabilities[1])


def _extract_prediction_value(
    model_output: Any,
    row_index: int,
) -> int:
    if isinstance(model_output, pd.DataFrame):
        return int(model_output.loc[row_index, "prediction"])

    return int(model_output[row_index])


def _extract_probability_values(
    model_output: Any,
    model: Any,
    features: pd.DataFrame,
    row_index: int,
) -> tuple[float | None, float | None]:
    if isinstance(model_output, pd.DataFrame):
        probability_class_0 = model_output.loc[row_index, "probability_class_0"]
        probability_class_1 = model_output.loc[row_index, "probability_class_1"]

        probability_class_0 = None if pd.isna(probability_class_0) else float(probability_class_0)
        probability_class_1 = None if pd.isna(probability_class_1) else float(probability_class_1)

        return probability_class_0, probability_class_1

    row_features = features.iloc[[row_index]]
    return extract_probabilities(model, row_features)
