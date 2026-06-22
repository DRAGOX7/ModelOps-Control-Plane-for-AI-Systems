from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path
from uuid import uuid4

import pandas as pd

from modelops.core.config import get_settings
from modelops.serving.model_loader import get_champion_model_uri, load_champion_model
from modelops.serving.prediction import CLASS_LABELS
from modelops.serving.schemas import (
    BatchPredictionItem,
    BatchPredictionRequest,
    BatchPredictionResponse,
)

BATCH_PREDICTION_REPORT_DIR = Path("reports/batch_predictions")


def generate_batch_id() -> str:
    return str(uuid4())


def write_batch_prediction_report(
    report: dict[str, object],
    output_dir: Path = BATCH_PREDICTION_REPORT_DIR,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)

    batch_id = str(report["batch_id"])
    output_path = output_dir / f"{batch_id}.json"
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return output_path


def predict_breast_cancer_batch(
    request: BatchPredictionRequest,
) -> BatchPredictionResponse:
    start_time = time.perf_counter()

    settings = get_settings()
    batch_id = generate_batch_id()
    model_uri = get_champion_model_uri()
    model = load_champion_model()

    feature_rows = [record.to_feature_dict() for record in request.records]
    features = pd.DataFrame(feature_rows)

    raw_predictions = model.predict(features)
    predictions = [int(prediction) for prediction in raw_predictions]

    probability_rows: list[list[float | None]] = [[None, None] for _ in predictions]

    predict_proba = getattr(model, "predict_proba", None)

    if callable(predict_proba):
        raw_probabilities = predict_proba(features)
        probability_rows = [
            [float(probabilities[0]), float(probabilities[1])]
            for probabilities in raw_probabilities
        ]

    prediction_items = [
        BatchPredictionItem(
            row_index=row_index,
            prediction=prediction,
            prediction_label=CLASS_LABELS.get(prediction, "unknown"),
            probability_class_0=probability_rows[row_index][0],
            probability_class_1=probability_rows[row_index][1],
        )
        for row_index, prediction in enumerate(predictions)
    ]

    prediction_distribution = dict(Counter(str(prediction) for prediction in predictions))
    latency_ms = (time.perf_counter() - start_time) * 1000

    report: dict[str, object] = {
        "batch_id": batch_id,
        "model_name": settings.model_name,
        "model_alias": settings.model_alias,
        "model_uri": model_uri,
        "row_count": len(prediction_items),
        "predictions": [item.model_dump() for item in prediction_items],
        "prediction_distribution": prediction_distribution,
        "latency_ms": latency_ms,
    }

    report_path = write_batch_prediction_report(report)

    return BatchPredictionResponse(
        batch_id=batch_id,
        model_name=settings.model_name,
        model_alias=settings.model_alias,
        model_uri=model_uri,
        row_count=len(prediction_items),
        predictions=prediction_items,
        prediction_distribution=prediction_distribution,
        latency_ms=latency_ms,
        report_path=str(report_path),
    )
