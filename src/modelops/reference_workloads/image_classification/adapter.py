from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

from modelops.adapters import ModelAdapter
from modelops.reference_workloads.image_classification.contract import (
    IMAGE_ADAPTER_NAME,
    IMAGE_MODEL_INPUT_NAME,
    ImageAdapterInput,
)
from modelops.reference_workloads.image_classification.profiles import (
    IMAGENET_MEAN,
    IMAGENET_STD,
    ImageModelConfig,
    build_image_model_config,
    sha256_file,
)


@dataclass(frozen=True)
class ImageClassificationPrediction:
    prediction: int
    prediction_label: str
    probabilities: dict[str, float]
    top_k: tuple[dict[str, int | float | str], ...] = ()
    all_probabilities: tuple[float, ...] = ()


class ImageClassificationAdapter(
    ModelAdapter[
        list[ImageAdapterInput],
        list[ImageAdapterInput],
        np.ndarray[Any, np.dtype[np.float32]],
        np.ndarray[Any, np.dtype[np.float32]],
        list[ImageClassificationPrediction],
    ]
):
    def __init__(
        self,
        model_path: Path,
        *,
        profile: str = "fixture",
        labels_path: Path | None = None,
        metadata_path: Path | None = None,
        input_size: int | None = None,
        top_k: int = 5,
    ) -> None:
        if top_k <= 0:
            raise ValueError(f"top_k must be greater than zero; received {top_k}.")
        self.config: ImageModelConfig = build_image_model_config(
            profile=profile,
            model_path=model_path,
            labels_path=labels_path,
            metadata_path=metadata_path,
            input_size=input_size,
        )
        self.model_path = self.config.model_path
        self.top_k = top_k
        self._session: ort.InferenceSession | None = None
        self._model_signature: tuple[int, int] | None = None

    @property
    def adapter_name(self) -> str:
        return IMAGE_ADAPTER_NAME

    def load_model(self) -> ort.InferenceSession:
        signature = _model_signature(self.model_path)
        if self._session is not None and signature != self._model_signature:
            self._session = None
        if self._session is None:
            self._session = ort.InferenceSession(
                str(self.model_path),
                providers=["CPUExecutionProvider"],
            )
            self._model_signature = signature
        return self._session

    def reload_model(self, model_path: Path | None = None) -> ort.InferenceSession:
        if model_path is not None and model_path != self.model_path:
            self.config = build_image_model_config(
                profile=self.config.profile,
                model_path=model_path,
                labels_path=self.config.labels_path,
                metadata_path=self.config.metadata_path,
                input_size=self.config.input_size,
            )
            self.model_path = self.config.model_path
        self._session = None
        self._model_signature = None
        return self.load_model()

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
            resized = _resize_image(item.image, self.config.input_size, self.config.profile)
            array = np.asarray(resized, dtype=np.float32) / 255.0
            if self.config.profile == "real":
                array = np.asarray(
                    (array - np.asarray(IMAGENET_MEAN, dtype=np.float32))
                    / np.asarray(IMAGENET_STD, dtype=np.float32),
                    dtype=np.float32,
                )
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
            labels = self.config.labels
            if len(labels) != len(row):
                raise ValueError(
                    f"Image model returned {len(row)} classes but "
                    f"{len(labels)} labels are configured."
                )
            ranking = np.argsort(row)[::-1][: min(self.top_k, len(labels))]
            probability_map = (
                {labels[prediction]: float(row[prediction])}
                if self.config.profile == "real"
                else {label: float(row[index]) for index, label in enumerate(labels)}
            )
            top_k: tuple[dict[str, int | float | str], ...] = tuple(
                cast(
                    dict[str, int | float | str],
                    {
                        "index": int(index),
                        "label": labels[int(index)],
                        "probability": float(row[int(index)]),
                    },
                )
                for index in ranking
            )
            results.append(
                ImageClassificationPrediction(
                    prediction=prediction,
                    prediction_label=labels[prediction],
                    probabilities=probability_map,
                    top_k=top_k if self.config.profile == "real" else (),
                    all_probabilities=tuple(float(value) for value in row),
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
                "profile": self.config.profile,
                "architecture": self.config.architecture,
                "reason": str(exc),
            }
        return {
            "adapter_name": self.adapter_name,
            "model_loaded": True,
            "model_path": str(self.model_path),
            "profile": self.config.profile,
            "architecture": self.config.architecture,
            "input_size": self.config.input_size,
            "class_count": self.config.class_count,
            "execution_provider": "CPUExecutionProvider",
            "model_checksum": sha256_file(self.model_path) if self.model_path.is_file() else None,
            "device": "cpu",
        }


def _stable_softmax(
    logits: np.ndarray[Any, np.dtype[np.float32]],
) -> np.ndarray[Any, np.dtype[np.float32]]:
    shifted = logits - np.max(logits, axis=1, keepdims=True)
    exp = np.exp(shifted)
    return cast(np.ndarray[Any, np.dtype[np.float32]], exp / np.sum(exp, axis=1, keepdims=True))


def _resize_image(image: Image.Image, input_size: int, profile: str) -> Image.Image:
    rgb_image = image.convert("RGB")
    if profile == "real":
        return ImageOps.fit(
            rgb_image,
            (input_size, input_size),
            method=Image.Resampling.BILINEAR,
        )
    return rgb_image.resize((input_size, input_size))


def _model_signature(path: Path) -> tuple[int, int] | None:
    try:
        stat = path.stat()
    except OSError:
        return None
    return stat.st_mtime_ns, stat.st_size
