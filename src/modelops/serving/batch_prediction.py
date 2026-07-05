from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

import pandas as pd

from modelops.core.config import get_settings
from modelops.monitoring.prediction_logger import generate_request_id, write_prediction_log
from modelops.serving.adapters import (
    get_monitoring_contract,
    get_prediction_adapter,
    get_serving_contract,
)
from modelops.serving.logging import log_event
from modelops.serving.metrics import record_batch_prediction_metrics
from modelops.serving.model_loader import get_champion_model_uri
from modelops.serving.model_loader import load_champion_model as load_champion_model  # noqa: F401
from modelops.serving.schemas import (
    BatchPredictionHistoryItem,
    BatchPredictionHistoryResponse,
    BatchPredictionReportResponse,
    BatchPredictionRequest,
    BatchPredictionResponse,
)
from modelops.tasks.tabular_breast_cancer.contract import get_breast_cancer_feature_columns

BATCH_PREDICTION_REPORT_DIR = Path("reports/batch_predictions")


def get_required_feature_columns() -> list[str]:
    return get_breast_cancer_feature_columns()


def load_batch_features_from_csv(csv_content: bytes) -> pd.DataFrame:
    return get_serving_contract().load_batch_features_from_csv(csv_content)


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
    contract = get_serving_contract()

    adapter_input = contract.batch_request_to_adapter_input(request)
    validated_input = adapter.validate_input(adapter_input)
    features = adapter.preprocess(validated_input)
    prediction_results = adapter.postprocess(adapter.predict(features))
    latency_ms = (time.perf_counter() - start_time) * 1000
    serialization = contract.serialize_batch_response(
        batch_id=batch_id,
        input_type=input_type,
        model_name=settings.model_name,
        model_alias=settings.model_alias,
        model_uri=model_uri,
        prediction_results=prediction_results,
        latency_ms=latency_ms,
    )

    monitoring_contract = get_monitoring_contract()
    for row_features, prediction_result in zip(adapter_input, prediction_results, strict=True):
        observation = monitoring_contract.create_observation(
            request_id=generate_request_id(),
            model_name=settings.model_name,
            model_alias=settings.model_alias,
            model_uri=model_uri,
            features=row_features,
            prediction_result=prediction_result,
            latency_ms=latency_ms,
        )
        write_prediction_log(observation)

    report = serialization.report
    report_path = write_batch_prediction_report(report)
    report["report_path"] = str(report_path)
    response = serialization.response.model_copy(update={"report_path": str(report_path)})
    log_event(
        "batch_prediction_completed",
        batch_id=batch_id,
        model_name=settings.model_name,
        model_alias=settings.model_alias,
        model_uri=model_uri,
        row_count=response.row_count,
        prediction_distribution=response.prediction_distribution,
        latency_ms=latency_ms,
        report_path=str(report_path),
    )

    record_batch_prediction_metrics(
        model_name=settings.model_name,
        model_alias=settings.model_alias,
        row_count=response.row_count,
        latency_ms=latency_ms,
    )

    return response


def predict_breast_cancer_batch_csv(csv_content: bytes) -> BatchPredictionResponse:
    request = get_serving_contract().file_content_to_batch_request(csv_content)
    return predict_breast_cancer_batch(request, input_type="csv_upload")
