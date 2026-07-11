from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

from modelops.reference_workloads.image_classification.contract import (
    IMAGE_CLASS_LABELS,
    IMAGE_INPUT_SIZE,
)

ImageModelProfile = Literal["fixture", "real"]
FIXTURE_MODEL_PROFILE: ImageModelProfile = "fixture"
REAL_MODEL_PROFILE: ImageModelProfile = "real"
REAL_IMAGE_INPUT_SIZE = 224
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)


@dataclass(frozen=True)
class ImageModelConfig:
    profile: ImageModelProfile
    model_path: Path
    labels_path: Path | None
    metadata_path: Path | None
    labels: tuple[str, ...]
    input_size: int
    architecture: str
    model_checksum: str | None
    preprocessing_version: str

    @property
    def class_count(self) -> int:
        return len(self.labels)


def build_image_model_config(
    *,
    profile: str = FIXTURE_MODEL_PROFILE,
    model_path: Path | None = None,
    labels_path: Path | None = None,
    metadata_path: Path | None = None,
    input_size: int | None = None,
) -> ImageModelConfig:
    if profile not in {FIXTURE_MODEL_PROFILE, REAL_MODEL_PROFILE}:
        raise ValueError(f"Unsupported image model profile: {profile}.")
    if input_size is not None and input_size <= 0:
        raise ValueError(f"input_size must be greater than zero; received {input_size}.")

    if profile == FIXTURE_MODEL_PROFILE:
        fixture_size = input_size or IMAGE_INPUT_SIZE[0]
        return ImageModelConfig(
            profile=FIXTURE_MODEL_PROFILE,
            model_path=model_path or Path("artifacts/models/image-fixture.onnx"),
            labels_path=None,
            metadata_path=None,
            labels=IMAGE_CLASS_LABELS,
            input_size=fixture_size,
            architecture="deterministic_fixture",
            model_checksum=sha256_file(model_path) if model_path and model_path.is_file() else None,
            preprocessing_version="fixture-rgb-scale-v1",
        )

    if model_path is None:
        raise ValueError("model_path is required for the real image model profile.")
    if labels_path is None:
        raise ValueError("labels_path is required for the real image model profile.")
    if not model_path.is_file():
        raise ValueError(f"Real image model file does not exist: {model_path}")
    if not labels_path.is_file():
        raise ValueError(f"Real image labels file does not exist: {labels_path}")

    model_checksum = sha256_file(model_path)
    if metadata_path is not None:
        expected_checksum = _metadata_checksum(metadata_path)
        if expected_checksum != model_checksum:
            raise ValueError("Real image model checksum does not match metadata.")

    return ImageModelConfig(
        profile=REAL_MODEL_PROFILE,
        model_path=model_path,
        labels_path=labels_path,
        metadata_path=metadata_path,
        labels=load_image_labels(labels_path),
        input_size=input_size or REAL_IMAGE_INPUT_SIZE,
        architecture="DenseNet121",
        model_checksum=model_checksum,
        preprocessing_version="imagenet-rgb-normalize-v1",
    )


def load_image_labels(path: Path) -> tuple[str, ...]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Unable to read image labels file: {path}") from exc

    labels: object = payload.get("labels") if isinstance(payload, dict) else payload
    if (
        not isinstance(labels, list)
        or not labels
        or not all(isinstance(label, str) and label.strip() for label in labels)
    ):
        raise ValueError("Image labels file must contain a non-empty list of label strings.")
    return tuple(cast(str, label).strip() for label in labels)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as file_handle:
            for chunk in iter(lambda: file_handle.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as exc:
        raise ValueError(f"Unable to checksum image model file: {path}") from exc
    return digest.hexdigest()


def _metadata_checksum(path: Path) -> str:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Unable to read image model metadata: {path}") from exc
    checksum = payload.get("sha256") if isinstance(payload, dict) else None
    if not isinstance(checksum, str) or not checksum:
        raise ValueError("Image model metadata must contain a sha256 checksum.")
    return checksum
