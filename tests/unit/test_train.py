import pandas as pd

from modelops.training.train import train_baseline_model


def test_train_baseline_model_fits_random_forest() -> None:
    x_train = pd.DataFrame(
        {
            "feature_1": [0.1, 0.2, 0.8, 0.9],
            "feature_2": [1.0, 1.1, 2.0, 2.1],
        }
    )
    y_train = pd.Series([0, 0, 1, 1])

    model = train_baseline_model(x_train, y_train)

    predictions = model.predict(x_train)

    assert len(predictions) == len(y_train)
