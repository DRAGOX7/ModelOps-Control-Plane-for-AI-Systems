import pandas as pd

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
            "mean radius": [1.0, 2.0, 3.0],
            "mean texture": [1.0, 2.0, 3.0],
        }
    )
    y_train = pd.Series([0, 1, 0])

    model = train_baseline_model(x_train, y_train, config)

    signature, input_example = build_model_signature_and_input_example(
        model=model,
        input_data=x_train,
    )

    assert input_example.shape == (3, 2)
    assert signature is not None
