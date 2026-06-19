import pandas as pd

from modelops.core.config import get_settings
from modelops.serving.model_loader import load_champion_model
from modelops.serving.schemas import BreastCancerPredictionRequest, PredictionResponse

CLASS_LABELS: dict[int, str] = {
    0: "malignant",
    1: "benign",
}


def predict_breast_cancer(
    request: BreastCancerPredictionRequest,
) -> PredictionResponse:
    settings = get_settings()
    model = load_champion_model()

    features = pd.DataFrame([request.to_feature_dict()])

    raw_prediction = model.predict(features)
    prediction = int(raw_prediction[0])

    probability_class_0: float | None = None
    probability_class_1: float | None = None

    predict_proba = getattr(model, "predict_proba", None)

    if callable(predict_proba):
        probabilities = predict_proba(features)
        probability_class_0 = float(probabilities[0][0])
        probability_class_1 = float(probabilities[0][1])

    return PredictionResponse(
        model_name=settings.model_name,
        model_alias=settings.model_alias,
        prediction=prediction,
        prediction_label=CLASS_LABELS.get(prediction, "unknown"),
        probability_class_0=probability_class_0,
        probability_class_1=probability_class_1,
    )
