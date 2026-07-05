from __future__ import annotations

import time
from typing import Any

from modelops.core.config import get_settings
from modelops.monitoring.prediction_logger import (
    generate_request_id,
    write_prediction_log,
)
from modelops.serving.adapters import get_prediction_adapter
from modelops.serving.logging import log_event
from modelops.serving.metrics import record_prediction_metrics
from modelops.serving.model_loader import get_champion_model_uri
from modelops.serving.model_loader import load_champion_model as load_champion_model  # noqa: F401
from modelops.serving.schemas import (
    BreastCancerPredictionRequest,
    PredictionResponse,
)
from modelops.tasks.tabular_breast_cancer.adapter import extract_probabilities
from modelops.tasks.tabular_breast_cancer.contract import (
    BREAST_CANCER_CLASS_LABELS,
)

CLASS_LABELS = BREAST_CANCER_CLASS_LABELS

__all__ = [
    "CLASS_LABELS",
    "get_champion_model_uri",
    "load_champion_model",
    "predict_breast_cancer",
]


def _extract_probabilities(*args: Any, **kwargs: Any) -> tuple[float | None, float | None]:
    return extract_probabilities(*args, **kwargs)


def predict_breast_cancer(
    request: BreastCancerPredictionRequest,
) -> PredictionResponse:
    start_time = time.perf_counter()
    settings = get_settings()
    request_id = generate_request_id()
    model_uri = get_champion_model_uri()
    adapter = get_prediction_adapter()

    feature_dict = request.to_feature_dict()
    validated_input = adapter.validate_input([feature_dict])
    features = adapter.preprocess(validated_input)
    raw_prediction = adapter.predict(features)
    prediction_result = adapter.postprocess(raw_prediction)[0]

    latency_ms = (time.perf_counter() - start_time) * 1000

    response = PredictionResponse(
        request_id=request_id,
        model_name=settings.model_name,
        model_alias=settings.model_alias,
        model_uri=model_uri,
        prediction=prediction_result.prediction,
        prediction_label=prediction_result.prediction_label,
        probability_class_0=prediction_result.probability_class_0,
        probability_class_1=prediction_result.probability_class_1,
        latency_ms=latency_ms,
    )

    write_prediction_log(
        {
            "request_id": request_id,
            "model_name": settings.model_name,
            "model_alias": settings.model_alias,
            "model_uri": model_uri,
            "features": feature_dict,
            "prediction": prediction_result.prediction,
            "prediction_label": prediction_result.prediction_label,
            "probability_class_0": prediction_result.probability_class_0,
            "probability_class_1": prediction_result.probability_class_1,
            "latency_ms": latency_ms,
        }
    )

    log_event(
        "prediction_completed",
        request_id=request_id,
        model_name=settings.model_name,
        model_alias=settings.model_alias,
        model_uri=model_uri,
        prediction=prediction_result.prediction,
        prediction_label=prediction_result.prediction_label,
        latency_ms=latency_ms,
    )

    record_prediction_metrics(
        model_name=settings.model_name,
        model_alias=settings.model_alias,
        prediction_label=prediction_result.prediction_label,
        latency_ms=latency_ms,
    )

    return response
