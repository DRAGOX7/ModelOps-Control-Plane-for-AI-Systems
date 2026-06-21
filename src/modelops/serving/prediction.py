import time

import pandas as pd

from modelops.core.config import get_settings
from modelops.monitoring.prediction_logger import generate_request_id, write_prediction_log
from modelops.serving.model_loader import get_champion_model_uri, load_champion_model
from modelops.serving.schemas import BreastCancerPredictionRequest, PredictionResponse

CLASS_LABELS: dict[int, str] = {
    0: "malignant",
    1: "benign",
}


def predict_breast_cancer(
    request: BreastCancerPredictionRequest,
) -> PredictionResponse:
    start_time = time.perf_counter()

    settings = get_settings()
    request_id = generate_request_id()
    model_uri = get_champion_model_uri()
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

    latency_ms = (time.perf_counter() - start_time) * 1000

    response = PredictionResponse(
        request_id=request_id,
        model_name=settings.model_name,
        model_alias=settings.model_alias,
        model_uri=model_uri,
        prediction=prediction,
        prediction_label=CLASS_LABELS.get(prediction, "unknown"),
        probability_class_0=probability_class_0,
        probability_class_1=probability_class_1,
        latency_ms=latency_ms,
    )

    write_prediction_log(
        {
            "request_id": response.request_id,
            "model_name": response.model_name,
            "model_alias": response.model_alias,
            "model_uri": response.model_uri,
            "prediction": response.prediction,
            "prediction_label": response.prediction_label,
            "probability_class_0": response.probability_class_0,
            "probability_class_1": response.probability_class_1,
            "latency_ms": response.latency_ms,
            "features": request.to_feature_dict(),
        }
    )

    return response
