from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from modelops.reference_workloads.image_classification.profiles import sha256_file

MODEL_FILE_NAME = "densenet121.onnx"
LABELS_FILE_NAME = "imagenet_classes.json"
METADATA_FILE_NAME = "densenet121.metadata.json"


def build_export_metadata(
    *,
    model_path: Path,
    labels_path: Path,
    opset: int,
    torch_version: str,
    torchvision_version: str,
) -> dict[str, Any]:
    labels = json.loads(labels_path.read_text(encoding="utf-8"))
    if not isinstance(labels, list) or not labels:
        raise ValueError("ImageNet labels must be a non-empty JSON list.")
    return {
        "schema_version": 1,
        "architecture": "DenseNet121",
        "weights_identifier": "DenseNet121_Weights.DEFAULT",
        "framework_versions": {
            "torch": torch_version,
            "torchvision": torchvision_version,
        },
        "onnx_opset": opset,
        "input_name": "input",
        "output_name": "logits",
        "input_shape": ["N", 3, 224, 224],
        "preprocessing": {
            "color": "RGB",
            "resize": 256,
            "crop": 224,
            "scale": "[0, 1]",
            "mean": [0.485, 0.456, 0.406],
            "std": [0.229, 0.224, 0.225],
            "layout": "HWC->CHW->NCHW",
        },
        "output_class_count": len(labels),
        "labels_path": labels_path.name,
        "sha256": sha256_file(model_path),
        "export_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "model_license_source": (
            "Torchvision DenseNet121 ImageNet weights; verify upstream terms before redistribution."
        ),
        "git_commit": _git_commit(),
    }


def validate_export_metadata(metadata: dict[str, Any]) -> None:
    required = {
        "architecture",
        "weights_identifier",
        "framework_versions",
        "onnx_opset",
        "input_shape",
        "preprocessing",
        "output_class_count",
        "sha256",
    }
    missing = required - metadata.keys()
    if missing:
        raise ValueError(f"Export metadata is missing: {', '.join(sorted(missing))}.")
    if metadata["architecture"] != "DenseNet121":
        raise ValueError("Export metadata architecture must be DenseNet121.")
    if metadata["input_shape"] != ["N", 3, 224, 224]:
        raise ValueError("Export metadata input shape must be [N, 3, 224, 224].")
    if not isinstance(metadata["output_class_count"], int) or metadata["output_class_count"] <= 0:
        raise ValueError("Export metadata output class count must be positive.")


def export_densenet121(output_dir: Path, *, opset: int = 17, force: bool = False) -> Path:
    import onnx
    import onnxruntime as ort
    import torch
    from torchvision.models import DenseNet121_Weights, densenet121

    output_dir.mkdir(parents=True, exist_ok=True)
    model_path = output_dir / MODEL_FILE_NAME
    labels_path = output_dir / LABELS_FILE_NAME
    metadata_path = output_dir / METADATA_FILE_NAME
    if not force and any(path.exists() for path in (model_path, labels_path, metadata_path)):
        raise FileExistsError(
            f"Refusing to overwrite existing DenseNet artifacts in {output_dir}; use --force."
        )

    torch.manual_seed(0)
    weights = DenseNet121_Weights.DEFAULT
    model = densenet121(weights=weights).eval()
    categories = list(weights.meta["categories"])
    labels_path.write_text(json.dumps(categories, indent=2) + "\n", encoding="utf-8")
    dummy_input = torch.zeros(1, 3, 224, 224, dtype=torch.float32)
    with torch.no_grad():
        torch.onnx.export(
            model,
            dummy_input,
            model_path,
            input_names=["input"],
            output_names=["logits"],
            dynamic_axes={"input": {0: "batch"}, "logits": {0: "batch"}},
            opset_version=opset,
            dynamo=False,
        )
    onnx_model = onnx.load(model_path)
    onnx.checker.check_model(onnx_model)
    ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])

    metadata = build_export_metadata(
        model_path=model_path,
        labels_path=labels_path,
        opset=opset,
        torch_version=torch.__version__,
        torchvision_version=__import__("torchvision").__version__,
    )
    validate_export_metadata(metadata)
    metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return model_path


def _git_commit() -> str | None:
    result = subprocess.run(  # nosec B603 - fixed local git metadata command
        ["git", "rev-parse", "HEAD"],
        check=False,
        capture_output=True,
        text=True,
    )
    commit = result.stdout.strip()
    return commit or None


def main() -> int:
    parser = argparse.ArgumentParser(description="Export DenseNet121 ImageNet weights to ONNX.")
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts/models"))
    parser.add_argument("--opset", type=int, default=17)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    try:
        model_path = export_densenet121(args.output_dir, opset=args.opset, force=args.force)
    except (FileExistsError, OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Exported {model_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
