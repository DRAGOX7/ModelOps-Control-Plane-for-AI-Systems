from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import numpy as np
import onnxruntime as ort

from modelops.adapters import ModelAdapter
from modelops.reference_workloads.image_classification.contract import (
    IMAGE_ADAPTER_NAME,
    IMAGE_CLASS_LABELS,
    IMAGE_INPUT_SIZE,
    IMAGE_MODEL_INPUT_NAME,
    ImageAdapterInput,
)


@dataclass(frozen=True)
class ImageClassificationPrediction:
    prediction: int
    prediction_label: str
    probabilities: dict[str, float]


class ImageClassificationAdapter(
    ModelAdapter[
        list[ImageAdapterInput],
        list[ImageAdapterInput],
        np.ndarray[Any, np.dtype[np.float32]],
        np.ndarray[Any, np.dtype[np.float32]],
        list[ImageClassificationPrediction],
    ]
):
    def __init__(self, model_path: Path) -> None:
        self.model_path = model_path
        self._session: ort.InferenceSession | None = None

    @property
    def adapter_name(self) -> str:
        return IMAGE_ADAPTER_NAME

    def load_model(self) -> ort.InferenceSession:
        if self._session is None:
            self._session = ort.InferenceSession(
                str(self.model_path),
                providers=["CPUExecutionProvider"],
            )
        return self._session

    def validate_input(self, raw_input: list[ImageAdapterInput]) -> list[ImageAdapterInput]:
        if not raw_input:
            raise ValueError("At least one image is required.")
        return raw_input

    def preprocess(
        self,
        validated_input: list[ImageAdapterInput],
    ) -> np.ndarray[Any, np.dtype[np.float32]]:
        tensors: list[np.ndarray[Any, np.dtype[np.float32]]] = []
        for item in validated_input:
            resized = item.image.resize(IMAGE_INPUT_SIZE)
            array = np.asarray(resized, dtype=np.float32) / 255.0
            tensors.append(np.transpose(array, (2, 0, 1)))
        return np.stack(tensors, axis=0).astype(np.float32)

    def predict(
        self,
        model_input: np.ndarray[Any, np.dtype[np.float32]],
    ) -> np.ndarray[Any, np.dtype[np.float32]]:
        session = self.load_model()
        output = session.run(None, {IMAGE_MODEL_INPUT_NAME: model_input})[0]
        return np.asarray(output, dtype=np.float32)

    def postprocess(
        self,
        raw_prediction: np.ndarray[Any, np.dtype[np.float32]],
    ) -> list[ImageClassificationPrediction]:
        probabilities = _stable_softmax(raw_prediction)
        results: list[ImageClassificationPrediction] = []
        for row in probabilities:
            prediction = int(np.argmax(row))
            results.append(
                ImageClassificationPrediction(
                    prediction=prediction,
                    prediction_label=IMAGE_CLASS_LABELS[prediction],
                    probabilities={
                        label: float(row[index]) for index, label in enumerate(IMAGE_CLASS_LABELS)
                    },
                )
            )
        return results

    def readiness_details(self) -> dict[str, Any]:
        try:
            self.load_model()
        except Exception as exc:
            return {
                "adapter_name": self.adapter_name,
                "model_loaded": False,
                "model_path": str(self.model_path),
                "reason": str(exc),
            }
        return {
            "adapter_name": self.adapter_name,
            "model_loaded": True,
            "model_path": str(self.model_path),
            "device": "cpu",
        }


def _stable_softmax(
    logits: np.ndarray[Any, np.dtype[np.float32]],
) -> np.ndarray[Any, np.dtype[np.float32]]:
    shifted = logits - np.max(logits, axis=1, keepdims=True)
    exp = np.exp(shifted)
    return cast(np.ndarray[Any, np.dtype[np.float32]], exp / np.sum(exp, axis=1, keepdims=True))
