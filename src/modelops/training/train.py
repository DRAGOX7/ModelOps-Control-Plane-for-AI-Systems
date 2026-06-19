import os
from pathlib import Path
from typing import Any

import mlflow
import mlflow.sklearn
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from modelops.core.config import get_settings
from modelops.evaluation.gates import DEFAULT_CLASSIFICATION_THRESHOLDS, evaluate_metric_gates
from modelops.evaluation.metrics import compute_binary_classification_metrics
from modelops.evaluation.reports import write_json_report
from modelops.registry.model_registry import register_and_promote_model

TRAIN_PATH = Path("data/processed/train.csv")
VAL_PATH = Path("data/processed/val.csv")
MODEL_OUTPUT_PATH = Path("models/baseline_random_forest")
EVALUATION_REPORT_PATH = Path("reports/evaluation/baseline_random_forest_val.json")

TARGET_COLUMN = "target"
EXPERIMENT_NAME = "modelops-baseline-training"
RUN_NAME = "baseline-random-forest"

RANDOM_STATE = 42
N_ESTIMATORS = 100
MAX_DEPTH = 5


def configure_mlflow_environment() -> None:
    settings = get_settings()

    os.environ.setdefault("MLFLOW_S3_ENDPOINT_URL", settings.mlflow_s3_endpoint_url)
    os.environ.setdefault("AWS_ACCESS_KEY_ID", settings.aws_access_key_id)
    os.environ.setdefault("AWS_SECRET_ACCESS_KEY", settings.aws_secret_access_key)
    os.environ.setdefault("AWS_DEFAULT_REGION", settings.aws_default_region)

    mlflow.set_tracking_uri(settings.mlflow_tracking_uri)


def load_features_and_target(data_path: Path) -> tuple[pd.DataFrame, pd.Series]:
    dataframe = pd.read_csv(data_path)

    features = dataframe.drop(columns=[TARGET_COLUMN])
    target = dataframe[TARGET_COLUMN]

    return features, target


def train_baseline_model(
    x_train: pd.DataFrame,
    y_train: pd.Series,
) -> RandomForestClassifier:
    model = RandomForestClassifier(
        n_estimators=N_ESTIMATORS,
        max_depth=MAX_DEPTH,
        random_state=RANDOM_STATE,
    )
    model.fit(x_train, y_train)

    return model


def build_evaluation_report(
    metrics: dict[str, float],
    train_path: Path,
    val_path: Path,
    model_params: dict[str, Any],
    gate_result: dict[str, object],
) -> dict[str, Any]:
    return {
        "model_name": "baseline_random_forest",
        "model_type": "RandomForestClassifier",
        "train_path": str(train_path),
        "validation_path": str(val_path),
        "target_column": TARGET_COLUMN,
        "model_params": model_params,
        "metrics": metrics,
        "promotion_gate": gate_result,
    }


def main() -> None:
    configure_mlflow_environment()
    settings = get_settings()

    mlflow.set_experiment(EXPERIMENT_NAME)

    x_train, y_train = load_features_and_target(TRAIN_PATH)
    x_val, y_val = load_features_and_target(VAL_PATH)

    model_params = {
        "n_estimators": N_ESTIMATORS,
        "max_depth": MAX_DEPTH,
        "random_state": RANDOM_STATE,
    }

    with mlflow.start_run(run_name=RUN_NAME):
        active_run = mlflow.active_run()

        if active_run is None:
            raise RuntimeError("No active MLflow run found.")

        model = train_baseline_model(x_train, y_train)
        predictions = pd.Series(model.predict(x_val), index=y_val.index)

        metrics = compute_binary_classification_metrics(y_val, predictions).to_dict()
        gate_result = evaluate_metric_gates(metrics)

        report = build_evaluation_report(
            metrics=metrics,
            train_path=TRAIN_PATH,
            val_path=VAL_PATH,
            model_params=model_params,
            gate_result=gate_result.to_dict(),
        )
        report_path = write_json_report(report, EVALUATION_REPORT_PATH)

        mlflow.log_params(model_params)
        mlflow.log_param("model_type", "RandomForestClassifier")
        mlflow.log_param("target_column", TARGET_COLUMN)
        mlflow.log_param("train_path", str(TRAIN_PATH))
        mlflow.log_param("validation_path", str(VAL_PATH))

        for metric_name, threshold in DEFAULT_CLASSIFICATION_THRESHOLDS.items():
            mlflow.log_param(f"gate_min_{metric_name}", threshold)

        mlflow.log_metrics(metrics)
        mlflow.set_tag("promotion_gate_passed", str(gate_result.passed).lower())

        if gate_result.failures:
            mlflow.set_tag("promotion_gate_failures", " | ".join(gate_result.failures))

        model_info = mlflow.sklearn.log_model(
            sk_model=model,
            name="model",
        )
        mlflow.log_artifact(str(report_path), artifact_path="evaluation")

        registered_model_version: str | None = None

        if gate_result.passed:
            registered_model_version = register_and_promote_model(
                model_uri=model_info.model_uri,
                registered_model_name=settings.model_name,
                alias=settings.model_alias,
                run_id=active_run.info.run_id,
                metrics=metrics,
            )
            mlflow.set_tag("registered_model_name", settings.model_name)
            mlflow.set_tag("registered_model_alias", settings.model_alias)
            mlflow.set_tag("registered_model_version", registered_model_version)

        print("Training completed.")
        print(f"Validation metrics: {metrics}")
        print(f"Promotion gate passed: {gate_result.passed}")

        if gate_result.failures:
            print(f"Promotion gate failures: {gate_result.failures}")

        if registered_model_version is not None:
            print(
                f"Registered model: {settings.model_name}, "
                f"version: {registered_model_version}, "
                f"alias: {settings.model_alias}"
            )

        print(f"Evaluation report: {report_path}")


if __name__ == "__main__":
    main()
