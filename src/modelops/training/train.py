from __future__ import annotations

from pathlib import Path
from typing import Any

import mlflow
import mlflow.pyfunc
import pandas as pd
from mlflow.models import infer_signature
from sklearn.ensemble import RandomForestClassifier

from modelops.core.config import get_settings
from modelops.evaluation.gates import evaluate_metric_gates
from modelops.evaluation.metrics import compute_binary_classification_metrics
from modelops.evaluation.reports import write_json_report
from modelops.registry.model_registry import register_and_promote_model
from modelops.tasks.tabular_breast_cancer.contract import require_breast_cancer_feature_columns
from modelops.training.config import (
    TrainingConfig,
    flatten_config_for_mlflow,
    load_training_config,
)
from modelops.training.pyfunc_model import BreastCancerPyFuncModel


def load_training_data(
    train_path: str | Path,
    validation_path: str | Path,
    target_column: str,
) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame, pd.Series]:
    train_data = pd.read_csv(train_path)
    validation_data = pd.read_csv(validation_path)

    x_train = train_data.drop(columns=[target_column])
    y_train = train_data[target_column]

    x_validation = validation_data.drop(columns=[target_column])
    y_validation = validation_data[target_column]

    return x_train, y_train, x_validation, y_validation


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


def build_model_signature_and_input_example(
    model: RandomForestClassifier,
    input_data: pd.DataFrame,
) -> tuple[Any, pd.DataFrame]:
    input_example = require_breast_cancer_feature_columns(input_data).head(3)

    output_example = BreastCancerPyFuncModel(model).predict(
        context=None,
        model_input=input_example,
    )

    signature = infer_signature(
        model_input=input_example,
        model_output=output_example,
    )

    return signature, input_example


def _log_training_parameters(
    training_config_params: dict[str, Any],
) -> None:
    for key, value in training_config_params.items():
        mlflow.log_param(key, value)


def _log_training_metrics(
    metrics: dict[str, float],
) -> None:
    for key, value in metrics.items():
        mlflow.log_metric(key, value)


def main() -> None:
    settings = get_settings()
    training_config = load_training_config()

    mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
    mlflow.set_experiment(training_config.experiment.name)

    x_train, y_train, x_validation, y_validation = load_training_data(
        train_path=training_config.data.train_path,
        validation_path=training_config.data.validation_path,
        target_column=training_config.data.target_column,
    )

    model = train_baseline_model(
        x_train=x_train,
        y_train=y_train,
        config=training_config,
    )

    validation_predictions = model.predict(x_validation)

    validation_metrics = compute_binary_classification_metrics(
        y_true=y_validation,
        y_pred=validation_predictions,
    )
    validation_metrics_dict = validation_metrics.to_dict()

    gate_result = evaluate_metric_gates(
        metrics=validation_metrics_dict,
        thresholds=training_config.evaluation.thresholds,
    )

    evaluation_report: dict[str, Any] = {
        "metrics": validation_metrics_dict,
        "gate": gate_result.to_dict(),
        "model": {
            "name": training_config.model.name,
            "type": training_config.model.type,
            "random_state": training_config.model.random_state,
            "n_estimators": training_config.model.n_estimators,
            "max_depth": training_config.model.max_depth,
        },
        "data": {
            "train_path": str(training_config.data.train_path),
            "validation_path": str(training_config.data.validation_path),
            "target_column": training_config.data.target_column,
        },
    }

    write_json_report(
        report=evaluation_report,
        output_path=Path(training_config.evaluation.report_path),
    )

    signature, input_example = build_model_signature_and_input_example(
        model=model,
        input_data=x_validation,
    )

    registered_model_version: str | None = None

    with mlflow.start_run(run_name=training_config.experiment.run_name) as run:
        _log_training_parameters(flatten_config_for_mlflow(training_config))
        _log_training_metrics(validation_metrics_dict)

        mlflow.log_dict(
            evaluation_report,
            artifact_file="evaluation_report.json",
        )

        model_info = mlflow.pyfunc.log_model(
            name=training_config.registry.artifact_name,
            python_model=BreastCancerPyFuncModel(model),
            signature=signature,
            input_example=input_example,
            pip_requirements=[
                "mlflow",
                "pandas",
                "numpy",
                "scikit-learn",
                "cloudpickle",
            ],
        )

        mlflow.set_tag("model_type", training_config.model.type)
        mlflow.set_tag("promotion_gate_passed", str(gate_result.passed))
        mlflow.set_tag("model_output_format", "prediction_with_probabilities")
        mlflow.set_tag("model_signature_logged", "true")
        mlflow.set_tag("model_input_example_logged", "true")

        if gate_result.passed:
            registered_model_version = register_and_promote_model(
                model_uri=model_info.model_uri,
                registered_model_name=settings.model_name,
                alias=settings.model_alias,
                run_id=run.info.run_id,
                metrics=validation_metrics_dict,
            )

            mlflow.set_tag("registered_model_name", settings.model_name)
            mlflow.set_tag("registered_model_alias", settings.model_alias)
            mlflow.set_tag("registered_model_version", registered_model_version)

    print("Training completed.")
    print(f"Validation metrics: {validation_metrics_dict}")
    print(f"Promotion gate passed: {gate_result.passed}")

    if gate_result.failures:
        print(f"Promotion gate failures: {gate_result.failures}")

    if registered_model_version is not None:
        print(
            "Registered model: "
            f"{settings.model_name}, version: {registered_model_version}, "
            f"alias: {settings.model_alias}"
        )
    else:
        print("Model was not registered because the promotion gate failed.")

    print(f"Evaluation report: {training_config.evaluation.report_path}")


if __name__ == "__main__":
    main()
