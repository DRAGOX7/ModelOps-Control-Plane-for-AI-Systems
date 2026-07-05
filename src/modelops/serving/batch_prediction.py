from __future__ import annotations

import json
import time
from collections import Counter
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import uuid4

import pandas as pd

from modelops.core.config import get_settings
from modelops.serving.adapters import get_prediction_adapter
from modelops.serving.logging import log_event
from modelops.serving.metrics import record_batch_prediction_metrics
from modelops.serving.model_loader import get_champion_model_uri
from modelops.serving.model_loader import load_champion_model as load_champion_model  # noqa: F401
from modelops.serving.schemas import (
    BatchPredictionHistoryItem,
    BatchPredictionHistoryResponse,
    BatchPredictionItem,
    BatchPredictionReportResponse,
    BatchPredictionRequest,
    BatchPredictionResponse,
)
from modelops.tasks.tabular_breast_cancer.contract import (
    get_breast_cancer_feature_columns,
    require_breast_cancer_feature_columns,
)

BATCH_PREDICTION_REPORT_DIR = Path("reports/batch_predictions")


def get_required_feature_columns() -> list[str]:
    return get_breast_cancer_feature_columns()


def load_batch_features_from_csv(csv_content: bytes) -> pd.DataFrame:
    if not csv_content:
        raise ValueError("CSV file is empty.")

    try:
        dataframe = pd.read_csv(BytesIO(csv_content))
    except Exception as exc:
        raise ValueError("Unable to parse CSV file.") from exc

    try:
        features = require_breast_cancer_feature_columns(dataframe)
    except ValueError as exc:
        raise ValueError(
            str(exc).replace(
                "Missing required breast cancer feature columns",
                "CSV file is missing required feature columns",
            )
        ) from exc

    if dataframe.empty:
        raise ValueError("CSV file is empty.")

    numeric_features = features.apply(pd.to_numeric, errors="coerce")
    invalid_columns = [
        column for column in get_required_feature_columns() if numeric_features[column].isna().any()
    ]

    if invalid_columns:
        raise ValueError(
            "CSV file contains non-numeric values in required feature columns: "
            + ", ".join(invalid_columns)
        )

    return numeric_features


def write_batch_prediction_report(
    report: dict[str, Any],
    output_dir: Path = BATCH_PREDICTION_REPORT_DIR,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)

    report_path = output_dir / f"{report['batch_id']}.json"

    report_with_path = {
        **report,
        "report_path": report.get("report_path", str(report_path)),
    }

    report_path.write_text(
        json.dumps(report_with_path, indent=2),
        encoding="utf-8",
    )

    return report_path


def get_batch_report_path(
    batch_id: str,
    report_dir: Path = BATCH_PREDICTION_REPORT_DIR,
) -> Path:
    return report_dir / f"{batch_id}.json"


def read_batch_prediction_report(
    batch_id: str,
    report_dir: Path = BATCH_PREDICTION_REPORT_DIR,
) -> BatchPredictionReportResponse:
    report_path = get_batch_report_path(batch_id=batch_id, report_dir=report_dir)

    if not report_path.exists():
        raise FileNotFoundError(f"Batch prediction report not found: {batch_id}")

    raw_report = json.loads(report_path.read_text(encoding="utf-8"))
    return BatchPredictionReportResponse.model_validate(raw_report)


def list_batch_prediction_reports(
    report_dir: Path = BATCH_PREDICTION_REPORT_DIR,
) -> BatchPredictionHistoryResponse:
    if not report_dir.exists():
        return BatchPredictionHistoryResponse(batch_count=0, batches=[])

    batches: list[BatchPredictionHistoryItem] = []

    for report_path in sorted(
        report_dir.glob("*.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    ):
        raw_report = json.loads(report_path.read_text(encoding="utf-8"))

        batches.append(
            BatchPredictionHistoryItem(
                batch_id=raw_report["batch_id"],
                model_name=raw_report["model_name"],
                model_alias=raw_report["model_alias"],
                model_uri=raw_report["model_uri"],
                row_count=raw_report["row_count"],
                prediction_distribution=raw_report["prediction_distribution"],
                latency_ms=raw_report["latency_ms"],
                report_path=raw_report.get("report_path", str(report_path)),
            )
        )

    return BatchPredictionHistoryResponse(
        batch_count=len(batches),
        batches=batches,
    )


def predict_breast_cancer_batch(
    request: BatchPredictionRequest,
    input_type: str = "json_request",
) -> BatchPredictionResponse:
    start_time = time.perf_counter()
    settings = get_settings()
    batch_id = str(uuid4())
    model_uri = get_champion_model_uri()
    adapter = get_prediction_adapter()

    validated_input = adapter.validate_input(
        [record.to_feature_dict() for record in request.records],
    )
    features = adapter.preprocess(validated_input)
    prediction_results = adapter.postprocess(adapter.predict(features))

    prediction_items: list[BatchPredictionItem] = []

    for row_index, prediction_result in enumerate(prediction_results):
        prediction_items.append(
            BatchPredictionItem(
                row_index=row_index,
                prediction=prediction_result.prediction,
                prediction_label=prediction_result.prediction_label,
                probability_class_0=prediction_result.probability_class_0,
                probability_class_1=prediction_result.probability_class_1,
            )
        )

    prediction_distribution = {
        str(prediction): count
        for prediction, count in Counter(item.prediction for item in prediction_items).items()
    }

    latency_ms = (time.perf_counter() - start_time) * 1000

    report: dict[str, Any] = {
        "batch_id": batch_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "input_type": input_type,
        "model_name": settings.model_name,
        "model_alias": settings.model_alias,
        "model_uri": model_uri,
        "row_count": len(prediction_items),
        "predictions": [prediction_item.model_dump() for prediction_item in prediction_items],
        "prediction_distribution": prediction_distribution,
        "latency_ms": latency_ms,
        "report_path": "",
    }

    report_path = write_batch_prediction_report(report)
    report["report_path"] = str(report_path)

    log_event(
        "batch_prediction_completed",
        batch_id=batch_id,
        model_name=settings.model_name,
        model_alias=settings.model_alias,
        model_uri=model_uri,
        row_count=len(prediction_items),
        prediction_distribution=prediction_distribution,
        latency_ms=latency_ms,
        report_path=str(report_path),
    )

    record_batch_prediction_metrics(
        model_name=settings.model_name,
        model_alias=settings.model_alias,
        row_count=len(prediction_items),
        latency_ms=latency_ms,
    )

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


def predict_breast_cancer_batch_csv(csv_content: bytes) -> BatchPredictionResponse:
    features = load_batch_features_from_csv(csv_content)
    records = features.to_dict(orient="records")
    request = BatchPredictionRequest.model_validate({"records": records})

    return predict_breast_cancer_batch(request, input_type="csv_upload")
