from __future__ import annotations

import time
from typing import Any

import pandas as pd

from modelops.core.config import get_settings
from modelops.monitoring.prediction_logger import (
    generate_request_id,
    write_prediction_log,
)
from modelops.serving.logging import log_event
from modelops.serving.metrics import record_prediction_metrics
from modelops.serving.model_loader import get_champion_model_uri, load_champion_model
from modelops.serving.schemas import (
    BreastCancerPredictionRequest,
    PredictionResponse,
)
from modelops.tasks.tabular_breast_cancer.contract import (
    BREAST_CANCER_CLASS_LABELS,
    build_breast_cancer_feature_frame,
)

CLASS_LABELS = BREAST_CANCER_CLASS_LABELS


def _extract_probabilities(
    model: Any,
    features: pd.DataFrame,
) -> tuple[float | None, float | None]:
    predict_proba = getattr(model, "predict_proba", None)

    if not callable(predict_proba):
        return None, None

    probabilities = predict_proba(features)[0]
    return float(probabilities[0]), float(probabilities[1])


def _extract_prediction_output(
    model_output: Any,
    model: Any,
    features: pd.DataFrame,
) -> tuple[int, float | None, float | None]:
    if isinstance(model_output, pd.DataFrame):
        prediction = int(model_output.loc[0, "prediction"])

        probability_class_0 = model_output.loc[0, "probability_class_0"]
        probability_class_1 = model_output.loc[0, "probability_class_1"]

        probability_class_0 = None if pd.isna(probability_class_0) else float(probability_class_0)
        probability_class_1 = None if pd.isna(probability_class_1) else float(probability_class_1)

        return prediction, probability_class_0, probability_class_1

    prediction = int(model_output[0])
    probability_class_0, probability_class_1 = _extract_probabilities(
        model,
        features,
    )

    return prediction, probability_class_0, probability_class_1


def predict_breast_cancer(
    request: BreastCancerPredictionRequest,
) -> PredictionResponse:
    start_time = time.perf_counter()
    settings = get_settings()
    request_id = generate_request_id()
    model_uri = get_champion_model_uri()
    model = load_champion_model()

    feature_dict = request.to_feature_dict()
    features = build_breast_cancer_feature_frame([feature_dict])
    model_output = model.predict(features)

    prediction, probability_class_0, probability_class_1 = _extract_prediction_output(
        model_output=model_output,
        model=model,
        features=features,
    )
    prediction_label = CLASS_LABELS.get(prediction, "unknown")

    latency_ms = (time.perf_counter() - start_time) * 1000

    response = PredictionResponse(
        request_id=request_id,
        model_name=settings.model_name,
        model_alias=settings.model_alias,
        model_uri=model_uri,
        prediction=prediction,
        prediction_label=prediction_label,
        probability_class_0=probability_class_0,
        probability_class_1=probability_class_1,
        latency_ms=latency_ms,
    )

    write_prediction_log(
        {
            "request_id": request_id,
            "model_name": settings.model_name,
            "model_alias": settings.model_alias,
            "model_uri": model_uri,
            "features": feature_dict,
            "prediction": prediction,
            "prediction_label": prediction_label,
            "probability_class_0": probability_class_0,
            "probability_class_1": probability_class_1,
            "latency_ms": latency_ms,
        }
    )

    log_event(
        "prediction_completed",
        request_id=request_id,
        model_name=settings.model_name,
        model_alias=settings.model_alias,
        model_uri=model_uri,
        prediction=prediction,
        prediction_label=prediction_label,
        latency_ms=latency_ms,
    )

    record_prediction_metrics(
        model_name=settings.model_name,
        model_alias=settings.model_alias,
        prediction_label=prediction_label,
        latency_ms=latency_ms,
    )

    return response
