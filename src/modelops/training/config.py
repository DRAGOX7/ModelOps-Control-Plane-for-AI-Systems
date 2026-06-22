from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field

DEFAULT_TRAINING_CONFIG_PATH = Path("configs/training/baseline_random_forest.yaml")


class ExperimentConfig(BaseModel):
    name: str
    run_name: str


class DataConfig(BaseModel):
    train_path: Path
    validation_path: Path
    target_column: str = "target"


class ModelConfig(BaseModel):
    name: str
    type: str
    random_state: int = 42
    n_estimators: int = Field(gt=0)
    max_depth: int | None = Field(default=None, gt=0)


class EvaluationConfig(BaseModel):
    report_path: Path
    thresholds: dict[str, float]


class RegistryConfig(BaseModel):
    artifact_name: str = "model"


class TrainingConfig(BaseModel):
    experiment: ExperimentConfig
    data: DataConfig
    model: ModelConfig
    evaluation: EvaluationConfig
    registry: RegistryConfig


def load_training_config(
    config_path: Path = DEFAULT_TRAINING_CONFIG_PATH,
) -> TrainingConfig:
    raw_config = yaml.safe_load(config_path.read_text(encoding="utf-8"))

    if not isinstance(raw_config, dict):
        raise ValueError(f"Training config must be a mapping: {config_path}")

    return TrainingConfig.model_validate(raw_config)


def flatten_config_for_mlflow(
    config: TrainingConfig,
) -> dict[str, str | int | float | None]:
    flattened: dict[str, str | int | float | None] = {
        "experiment_name": config.experiment.name,
        "run_name": config.experiment.run_name,
        "train_path": str(config.data.train_path),
        "validation_path": str(config.data.validation_path),
        "target_column": config.data.target_column,
        "model_name": config.model.name,
        "model_type": config.model.type,
        "random_state": config.model.random_state,
        "n_estimators": config.model.n_estimators,
        "max_depth": config.model.max_depth,
        "evaluation_report_path": str(config.evaluation.report_path),
        "registry_artifact_name": config.registry.artifact_name,
    }

    for metric_name, threshold in config.evaluation.thresholds.items():
        flattened[f"gate_min_{metric_name}"] = threshold

    return flattened
