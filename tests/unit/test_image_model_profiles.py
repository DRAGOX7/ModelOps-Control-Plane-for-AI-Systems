from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from modelops.reference_workloads.image_classification.adapter import (
    ImageClassificationAdapter,
)
from modelops.reference_workloads.image_classification.contract import ImageAdapterInput
from modelops.reference_workloads.image_classification.profiles import (
    build_image_model_config,
    load_image_labels,
    sha256_file,
)


def test_fixture_profile_defaults_to_deterministic_contract() -> None:
    config = build_image_model_config(profile="fixture")

    assert config.profile == "fixture"
    assert config.architecture == "deterministic_fixture"
    assert config.input_size == 64
    assert config.class_count == 2
    assert config.labels == ("red_dominant", "blue_dominant")


def test_real_profile_requires_model_and_label_files(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="model_path"):
        build_image_model_config(profile="real")

    model_path = tmp_path / "densenet121.onnx"
    model_path.write_bytes(b"model")
    with pytest.raises(ValueError, match="labels_path"):
        build_image_model_config(profile="real", model_path=model_path)


def test_profile_and_input_size_are_validated(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Unsupported image model profile"):
        build_image_model_config(profile="unknown")

    model_path = tmp_path / "densenet121.onnx"
    labels_path = tmp_path / "labels.json"
    model_path.write_bytes(b"model")
    labels_path.write_text(json.dumps(["class"]), encoding="utf-8")
    with pytest.raises(ValueError, match="input_size"):
        build_image_model_config(
            profile="real",
            model_path=model_path,
            labels_path=labels_path,
            input_size=0,
        )


def test_real_profile_loads_dynamic_labels_and_checksum(tmp_path: Path) -> None:
    model_path = tmp_path / "densenet121.onnx"
    labels_path = tmp_path / "labels.json"
    model_path.write_bytes(b"model")
    labels_path.write_text(json.dumps(["class-0", "class-1"]), encoding="utf-8")

    config = build_image_model_config(
        profile="real",
        model_path=model_path,
        labels_path=labels_path,
    )

    assert config.architecture == "DenseNet121"
    assert config.input_size == 224
    assert config.class_count == 2
    assert config.labels == ("class-0", "class-1")
    assert config.model_checksum == sha256_file(model_path)
    assert load_image_labels(labels_path) == ("class-0", "class-1")


def test_real_profile_rejects_metadata_checksum_mismatch(tmp_path: Path) -> None:
    model_path = tmp_path / "densenet121.onnx"
    labels_path = tmp_path / "labels.json"
    metadata_path = tmp_path / "metadata.json"
    model_path.write_bytes(b"model")
    labels_path.write_text(json.dumps(["class-0"]), encoding="utf-8")
    metadata_path.write_text(json.dumps({"sha256": "wrong"}), encoding="utf-8")

    with pytest.raises(ValueError, match="checksum"):
        build_image_model_config(
            profile="real",
            model_path=model_path,
            labels_path=labels_path,
            metadata_path=metadata_path,
        )


def test_real_profile_preprocessing_is_imagenet_normalized(tmp_path: Path) -> None:
    labels_path = tmp_path / "labels.json"
    labels_path.write_text(json.dumps(["class"]), encoding="utf-8")
    (tmp_path / "model.onnx").write_bytes(b"model")
    adapter = ImageClassificationAdapter(
        model_path=tmp_path / "model.onnx",
        profile="real",
        labels_path=labels_path,
    )
    image = Image.new("RGB", (32, 32), (255, 0, 0))
    image_input = ImageAdapterInput(
        image=image,
        encoded_byte_size=0,
        content_type="image/png",
        image_width=32,
        image_height=32,
        image_mode="RGB",
    )

    features = adapter.preprocess([image_input])

    assert features.shape == (1, 3, 224, 224)
    assert features.dtype == np.float32
    assert features[0, 0, 0, 0] == pytest.approx((1.0 - 0.485) / 0.229)
    assert features[0, 1, 0, 0] == pytest.approx((0.0 - 0.456) / 0.224)


def test_real_profile_postprocesses_1000_logits_with_bounded_top_k(tmp_path: Path) -> None:
    labels_path = tmp_path / "labels.json"
    labels_path.write_text(
        json.dumps([f"class-{index}" for index in range(1000)]), encoding="utf-8"
    )
    (tmp_path / "model.onnx").write_bytes(b"model")
    adapter = ImageClassificationAdapter(
        model_path=tmp_path / "model.onnx",
        profile="real",
        labels_path=labels_path,
        top_k=5,
    )

    logits = np.zeros((1, 1000), dtype=np.float32)
    logits[0, 7] = 10.0
    results = adapter.postprocess(logits)

    assert results[0].prediction == 7
    assert results[0].prediction_label == "class-7"
    assert results[0].probabilities["class-7"] > 0.9
    assert len(results[0].top_k) == 5
    assert results[0].top_k[0]["label"] == "class-7"
    assert sum(results[0].all_probabilities) == pytest.approx(1.0)


def test_reload_replaces_cached_onnx_session(tmp_path: Path) -> None:
    from modelops.reference_workloads.image_classification.model_fixture import (
        generate_fixture_model,
    )

    model_path = generate_fixture_model(tmp_path / "fixture.onnx")
    adapter = ImageClassificationAdapter(model_path=model_path)
    first = adapter.load_model()

    second = adapter.reload_model()

    assert second is not first


def test_runtime_image_modules_do_not_import_pytorch() -> None:
    package_root = (
        Path(__file__).parents[2]
        / "src"
        / "modelops"
        / "reference_workloads"
        / "image_classification"
    )
    runtime_sources = [path for path in package_root.glob("*.py") if path.name != "__init__.py"]

    assert all("import torch" not in path.read_text(encoding="utf-8") for path in runtime_sources)
