from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import numpy as np
import onnxruntime as ort

from modelops.adapters import ModelAdapter
from modelops.reference_workloads.text_classification.contract import (
    TEXT_ADAPTER_NAME,
    TEXT_CLASS_LABELS,
    TEXT_MODEL_ATTENTION_MASK,
    TEXT_MODEL_INPUT_IDS,
    TextAdapterInput,
)
from modelops.reference_workloads.text_classification.tokenizer import (
    DeterministicTokenizer,
    build_default_tokenizer,
)


@dataclass(frozen=True)
class TextClassificationPrediction:
    prediction: int
    label: str
    confidence: float
    probabilities: dict[str, float]


@dataclass(frozen=True)
class TextModelInput:
    input_ids: np.ndarray[Any, np.dtype[np.int64]]
    attention_mask: np.ndarray[Any, np.dtype[np.int64]]


class TextClassificationAdapter(
    ModelAdapter[
        list[str],
        list[TextAdapterInput],
        TextModelInput,
        np.ndarray[Any, np.dtype[np.float32]],
        list[TextClassificationPrediction],
    ]
):
    def __init__(
        self,
        model_path: Path,
        *,
        tokenizer: DeterministicTokenizer | None = None,
        labels: tuple[str, str] = TEXT_CLASS_LABELS,
    ) -> None:
        self.model_path = model_path
        self.tokenizer = tokenizer or build_default_tokenizer()
        self.labels = labels
        self._session: ort.InferenceSession | None = None
        self._model_signature: tuple[int, int] | None = None

    @property
    def adapter_name(self) -> str:
        return TEXT_ADAPTER_NAME

    def load_model(self) -> ort.InferenceSession:
        try:
            stat = self.model_path.stat()
            signature = (stat.st_mtime_ns, stat.st_size)
        except OSError:
            signature = None
        if self._session is not None and signature != self._model_signature:
            self._session = None
        if self._session is None:
            self._session = ort.InferenceSession(
                str(self.model_path), providers=["CPUExecutionProvider"]
            )
            self._model_signature = signature
        return self._session

    def reload_model(self, model_path: Path | None = None) -> ort.InferenceSession:
        if model_path is not None:
            self.model_path = model_path
        self._session = None
        self._model_signature = None
        return self.load_model()

    def validate_input(self, raw_input: list[str]) -> list[TextAdapterInput]:
        if not raw_input:
            raise ValueError("At least one text input is required.")
        validated: list[TextAdapterInput] = []
        for text in raw_input:
            if not isinstance(text, str) or not text.strip():
                raise ValueError("Text input must not be empty or whitespace-only.")
            validated.append(self.tokenizer.tokenize(text))
        return validated

    def preprocess(self, validated_input: list[TextAdapterInput]) -> TextModelInput:
        return TextModelInput(
            input_ids=np.asarray([item.input_ids for item in validated_input], dtype=np.int64),
            attention_mask=np.asarray(
                [item.attention_mask for item in validated_input], dtype=np.int64
            ),
        )

    def predict(self, model_input: TextModelInput) -> np.ndarray[Any, np.dtype[np.float32]]:
        outputs = self.load_model().run(
            None,
            {
                TEXT_MODEL_INPUT_IDS: model_input.input_ids,
                TEXT_MODEL_ATTENTION_MASK: model_input.attention_mask,
            },
        )
        return np.asarray(outputs[0], dtype=np.float32)

    def postprocess(
        self, raw_prediction: np.ndarray[Any, np.dtype[np.float32]]
    ) -> list[TextClassificationPrediction]:
        probabilities = _stable_softmax(raw_prediction)
        return [
            TextClassificationPrediction(
                prediction=int(np.argmax(row)),
                label=self.labels[int(np.argmax(row))],
                confidence=float(np.max(row)),
                probabilities={label: float(row[index]) for index, label in enumerate(self.labels)},
            )
            for row in probabilities
        ]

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
            "labels": list(self.labels),
            "tokenizer_version": self.tokenizer.version,
            "max_length": self.tokenizer.max_length,
            "execution_provider": "CPUExecutionProvider",
        }


def _stable_softmax(
    logits: np.ndarray[Any, np.dtype[np.float32]],
) -> np.ndarray[Any, np.dtype[np.float32]]:
    shifted = logits - np.max(logits, axis=1, keepdims=True)
    exp = np.exp(shifted)
    return cast(np.ndarray[Any, np.dtype[np.float32]], exp / np.sum(exp, axis=1, keepdims=True))
