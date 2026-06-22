from __future__ import annotations

import os
from pathlib import Path

import mlflow
import mlflow.sklearn
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from modelops.core.config import get_settings
from modelops.evaluation.gates import evaluate_metric_gates
from modelops.evaluation.metrics import compute_binary_classification_metrics
from modelops.evaluation.reports import write_json_report
from modelops.registry.model_registry import register_and_promote_model
from modelops.training.config import (
    TrainingConfig,
    flatten_config_for_mlflow,
    load_training_config,
)


def configure_mlflow_environment() -> None:
    settings = get_settings()

    os.environ.setdefault("MLFLOW_S3_ENDPOINT_URL", settings.mlflow_s3_endpoint_url)
    os.environ.setdefault("AWS_ACCESS_KEY_ID", settings.aws_access_key_id)
    os.environ.setdefault("AWS_SECRET_ACCESS_KEY", settings.aws_secret_access_key)
    os.environ.setdefault("AWS_DEFAULT_REGION", settings.aws_default_region)

    mlflow.set_tracking_uri(settings.mlflow_tracking_uri)


def load_features_and_target(
    data_path: Path,
    target_column: str,
) -> tuple[pd.DataFrame, pd.Series]:
    dataframe = pd.read_csv(data_path)

    features = dataframe.drop(columns=[target_column])
    target = dataframe[target_column]

    return features, target


def train_baseline_model(
    x_train: pd.DataFrame,
    y_train: pd.Series,
    config: TrainingConfig,
) -> RandomForestClassifier:
    model = RandomForestClassifier(
        n_estimators=config.model.n_estimators,
        max_depth=config.model.max_depth,
        random_state=config.model.random_state,
    )
    model.fit(x_train, y_train)

    return model


def build_evaluation_report(
    config: TrainingConfig,
    metrics: dict[str, float],
    gate_result: object,
) -> dict[str, object]:
    return {
        "model": {
            "name": config.model.name,
            "type": config.model.type,
            "random_state": config.model.random_state,
            "n_estimators": config.model.n_estimators,
            "max_depth": config.model.max_depth,
        },
        "data": {
            "train_path": str(config.data.train_path),
            "validation_path": str(config.data.validation_path),
            "target_column": config.data.target_column,
        },
        "metrics": metrics,
        "promotion_gate": gate_result,
    }


def main() -> None:
    configure_mlflow_environment()

    settings = get_settings()
    training_config = load_training_config()

    x_train, y_train = load_features_and_target(
        training_config.data.train_path,
        training_config.data.target_column,
    )
    x_val, y_val = load_features_and_target(
        training_config.data.validation_path,
        training_config.data.target_column,
    )

    model = train_baseline_model(x_train, y_train, training_config)
    predictions = model.predict(x_val)

    metrics = compute_binary_classification_metrics(y_val, predictions).to_dict()
    gate_result = evaluate_metric_gates(
        metrics,
        thresholds=training_config.evaluation.thresholds,
    )

    evaluation_report = build_evaluation_report(
        training_config,
        metrics,
        gate_result.to_dict(),
    )

    write_json_report(
        evaluation_report,
        training_config.evaluation.report_path,
    )

    with mlflow.start_run(
        experiment_id=mlflow.set_experiment(training_config.experiment.name).experiment_id,
        run_name=training_config.experiment.run_name,
    ):
        active_run = mlflow.active_run()

        if active_run is None:
            raise RuntimeError("MLflow active run was not created.")

        mlflow.log_params(flatten_config_for_mlflow(training_config))
        mlflow.log_metrics(metrics)
        mlflow.set_tag("promotion_gate_passed", str(gate_result.passed).lower())

        if gate_result.failures:
            mlflow.set_tag(
                "promotion_gate_failures",
                "; ".join(gate_result.failures),
            )

        model_info = mlflow.sklearn.log_model(
            sk_model=model,
            name=training_config.registry.artifact_name,
        )

        mlflow.log_artifact(
            str(training_config.evaluation.report_path),
            artifact_path="evaluation",
        )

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
            "Registered model: "
            f"{settings.model_name}, version: {registered_model_version}, "
            f"alias: {settings.model_alias}"
        )

    print(f"Evaluation report: {training_config.evaluation.report_path}")


if __name__ == "__main__":
    main()
