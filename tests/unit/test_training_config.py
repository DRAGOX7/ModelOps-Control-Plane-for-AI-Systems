from pathlib import Path

from modelops.training.config import (
    flatten_config_for_mlflow,
    load_training_config,
)


def test_load_training_config_reads_yaml(tmp_path: Path) -> None:
    config_path = tmp_path / "training.yaml"
    config_path.write_text(
        """
experiment:
  name: test-experiment
  run_name: test-run

data:
  train_path: data/processed/train.csv
  validation_path: data/processed/val.csv
  target_column: target

model:
  name: test-random-forest
  type: RandomForestClassifier
  random_state: 42
  n_estimators: 10
  max_depth: 3

evaluation:
  report_path: reports/evaluation/test.json
  thresholds:
    accuracy: 0.8
    precision: 0.7
    recall: 0.6
    f1: 0.5

registry:
  artifact_name: model
""",
        encoding="utf-8",
    )

    config = load_training_config(config_path)

    assert config.experiment.name == "test-experiment"
    assert config.experiment.run_name == "test-run"
    assert config.data.train_path == Path("data/processed/train.csv")
    assert config.data.validation_path == Path("data/processed/val.csv")
    assert config.model.n_estimators == 10
    assert config.model.max_depth == 3
    assert config.evaluation.thresholds["accuracy"] == 0.8


def test_flatten_config_for_mlflow_includes_thresholds() -> None:
    config = load_training_config()
    flattened = flatten_config_for_mlflow(config)

    assert flattened["experiment_name"] == "modelops-baseline-training"
    assert flattened["model_type"] == "RandomForestClassifier"
    assert flattened["n_estimators"] == 100
    assert flattened["max_depth"] == 5
    assert flattened["gate_min_accuracy"] == 0.90
    assert flattened["gate_min_precision"] == 0.90
    assert flattened["gate_min_recall"] == 0.90
    assert flattened["gate_min_f1"] == 0.90
