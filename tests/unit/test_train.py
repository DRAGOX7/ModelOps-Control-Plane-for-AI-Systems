import pandas as pd
import pytest

from modelops.domain.breast_cancer import BREAST_CANCER_FEATURE_COLUMN_NAMES
from modelops.training.config import load_training_config
from modelops.training.train import build_model_signature_and_input_example, train_baseline_model


def test_train_baseline_model_fits_random_forest() -> None:
    x_train = pd.DataFrame(
        {
            "feature_1": [0.1, 0.2, 0.8, 0.9],
            "feature_2": [1.0, 1.1, 2.0, 2.1],
        }
    )
    y_train = pd.Series([0, 0, 1, 1])
    config = load_training_config()

    model = train_baseline_model(x_train, y_train, config)

    predictions = model.predict(x_train)

    assert len(predictions) == len(y_train)
    assert model.n_estimators == config.model.n_estimators
    assert model.max_depth == config.model.max_depth
    assert model.random_state == config.model.random_state


def test_build_model_signature_and_input_example_returns_signature() -> None:
    config = load_training_config()
    x_train = pd.DataFrame(
        {
            column: [float(index), float(index + 1), float(index + 2)]
            for index, column in enumerate(BREAST_CANCER_FEATURE_COLUMN_NAMES)
        }
    )
    y_train = pd.Series([0, 1, 0])

    model = train_baseline_model(x_train, y_train, config)
    shuffled_input = x_train.loc[:, list(reversed(BREAST_CANCER_FEATURE_COLUMN_NAMES))]

    signature, input_example = build_model_signature_and_input_example(
        model=model,
        input_data=shuffled_input,
    )

    assert input_example.shape == (3, 30)
    assert list(input_example.columns) == list(BREAST_CANCER_FEATURE_COLUMN_NAMES)
    assert signature is not None


def test_build_model_signature_and_input_example_rejects_missing_feature() -> None:
    config = load_training_config()
    x_train = pd.DataFrame(
        {
            column: [float(index), float(index + 1), float(index + 2)]
            for index, column in enumerate(BREAST_CANCER_FEATURE_COLUMN_NAMES)
        }
    )
    y_train = pd.Series([0, 1, 0])
    model = train_baseline_model(x_train, y_train, config)
    input_data = x_train.drop(columns=["worst fractal dimension"])

    with pytest.raises(
        ValueError,
        match="Missing required breast cancer feature columns: worst fractal dimension",
    ):
        build_model_signature_and_input_example(
            model=model,
            input_data=input_data,
        )
