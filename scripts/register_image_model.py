from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from modelops.reference_workloads.image_classification.profiles import sha256_file

try:
    from export_densenet121_onnx import validate_export_metadata
except ModuleNotFoundError:
    from scripts.export_densenet121_onnx import validate_export_metadata


def validate_artifacts(model_path: Path, labels_path: Path, metadata_path: Path) -> dict[str, Any]:
    import onnx

    if not model_path.is_file() or not labels_path.is_file() or not metadata_path.is_file():
        raise ValueError("Model, labels, and metadata files are all required.")
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Unable to read model metadata: {metadata_path}") from exc
    if not isinstance(metadata, dict):
        raise ValueError("Model metadata must be a JSON object.")
    validate_export_metadata(metadata)
    if metadata.get("sha256") != sha256_file(model_path):
        raise ValueError("Model checksum does not match metadata.")
    onnx.checker.check_model(onnx.load(model_path))
    return metadata


def register_image_model(
    *,
    model_path: Path,
    labels_path: Path,
    metadata_path: Path,
    model_name: str,
    tracking_uri: str | None,
    assign_staging: bool,
    promote_champion: bool,
    confirm_champion: bool,
) -> str:
    import mlflow
    from mlflow import MlflowClient

    if promote_champion and not confirm_champion:
        raise ValueError("Champion assignment requires --confirm-champion.")
    metadata = validate_artifacts(model_path, labels_path, metadata_path)
    if tracking_uri:
        mlflow.set_tracking_uri(tracking_uri)

    with mlflow.start_run() as run:
        mlflow.log_artifact(str(labels_path), artifact_path="metadata")
        mlflow.log_artifact(str(metadata_path), artifact_path="metadata")
        mlflow.log_param("architecture", metadata["architecture"])
        mlflow.log_param("preprocessing_version", "imagenet-rgb-normalize-v1")
        mlflow.log_param("model_checksum", metadata["sha256"])
        model = __import__("onnx").load(model_path)
        mlflow.onnx.log_model(model, artifact_path="model")
        model_uri = f"runs:/{run.info.run_id}/model"
        registered = mlflow.register_model(model_uri, model_name)

    client = MlflowClient()
    if assign_staging:
        client.set_registered_model_alias(model_name, "staging", registered.version)
    if promote_champion:
        client.set_registered_model_alias(model_name, "champion", registered.version)
    return str(registered.version)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Register a validated DenseNet121 ONNX model in MLflow."
    )
    parser.add_argument(
        "--model-path", type=Path, default=Path("artifacts/models/densenet121.onnx")
    )
    parser.add_argument(
        "--labels-path", type=Path, default=Path("artifacts/models/imagenet_classes.json")
    )
    parser.add_argument(
        "--metadata-path", type=Path, default=Path("artifacts/models/densenet121.metadata.json")
    )
    parser.add_argument("--model-name", default="image-classifier")
    parser.add_argument("--tracking-uri")
    parser.add_argument("--assign-staging", action="store_true")
    parser.add_argument("--promote-champion", action="store_true")
    parser.add_argument("--confirm-champion", action="store_true")
    args = parser.parse_args()
    try:
        version = register_image_model(
            model_path=args.model_path,
            labels_path=args.labels_path,
            metadata_path=args.metadata_path,
            model_name=args.model_name,
            tracking_uri=args.tracking_uri,
            assign_staging=args.assign_staging,
            promote_champion=args.promote_champion,
            confirm_champion=args.confirm_champion,
        )
    except (OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Registered {args.model_name} version {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
