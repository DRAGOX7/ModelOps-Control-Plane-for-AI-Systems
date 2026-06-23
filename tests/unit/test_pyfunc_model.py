import pandas as pd

from modelops.training.pyfunc_model import BreastCancerPyFuncModel


class DummyProbabilisticModel:
    def predict(self, model_input: pd.DataFrame) -> list[int]:
        return [0, 1]

    def predict_proba(self, model_input: pd.DataFrame) -> list[list[float]]:
        return [[0.9, 0.1], [0.2, 0.8]]


def test_breast_cancer_pyfunc_model_returns_predictions_and_probabilities() -> None:
    model = BreastCancerPyFuncModel(DummyProbabilisticModel())

    output = model.predict(
        context=None,
        model_input=pd.DataFrame({"feature": [1.0, 2.0]}),
    )

    assert output.to_dict(orient="records") == [
        {
            "prediction": 0,
            "probability_class_0": 0.9,
            "probability_class_1": 0.1,
        },
        {
            "prediction": 1,
            "probability_class_0": 0.2,
            "probability_class_1": 0.8,
        },
    ]
