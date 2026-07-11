from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest


@pytest.fixture
def export_module() -> Any:
    path = Path(__file__).parents[2] / "scripts" / "export_densenet121_onnx.py"
    spec = importlib.util.spec_from_file_location("modelops_densenet_export", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_export_metadata_contains_artifact_contract(
    export_module: Any,
    tmp_path: Path,
) -> None:
    model_path = tmp_path / "densenet121.onnx"
    labels_path = tmp_path / "imagenet_classes.json"
    model_path.write_bytes(b"onnx-artifact")
    labels_path.write_text(json.dumps(["class-0", "class-1"]), encoding="utf-8")

    metadata = export_module.build_export_metadata(
        model_path=model_path,
        labels_path=labels_path,
        opset=17,
        torch_version="2.0.0",
        torchvision_version="0.15.0",
    )

    assert metadata["architecture"] == "DenseNet121"
    assert metadata["weights_identifier"] == "DenseNet121_Weights.DEFAULT"
    assert metadata["input_shape"] == ["N", 3, 224, 224]
    assert metadata["output_class_count"] == 2
    assert metadata["sha256"] == export_module.sha256_file(model_path)
    assert metadata["labels_path"] == labels_path.name
    export_module.validate_export_metadata(metadata)
