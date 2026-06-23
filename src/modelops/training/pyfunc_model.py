from __future__ import annotations

from typing import Any

import pandas as pd
from mlflow.pyfunc.model import PythonModel


class BreastCancerPyFuncModel(PythonModel):
    def __init__(self, model: Any) -> None:
        self.model = model

    def predict(
        self,
        context: Any,
        model_input: pd.DataFrame,
        params: dict[str, Any] | None = None,
    ) -> pd.DataFrame:
        predictions = pd.Series(self.model.predict(model_input)).astype(int)

        output = pd.DataFrame(
            {
                "prediction": predictions,
            }
        )

        predict_proba = getattr(self.model, "predict_proba", None)

        if callable(predict_proba):
            probabilities = pd.DataFrame(predict_proba(model_input))
            output["probability_class_0"] = probabilities.iloc[:, 0].astype(float)
            output["probability_class_1"] = probabilities.iloc[:, 1].astype(float)
        else:
            output["probability_class_0"] = None
            output["probability_class_1"] = None

        return output
