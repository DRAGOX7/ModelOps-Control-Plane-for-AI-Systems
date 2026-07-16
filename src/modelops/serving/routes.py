from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File

from modelops.core.config import get_settings
from modelops.monitoring.drift import generate_drift_report
from modelops.monitoring.summary import get_prediction_summary
from modelops.serving.batch_prediction import (
    list_batch_prediction_reports,
    predict_breast_cancer_batch,
    predict_breast_cancer_batch_csv,
    read_batch_prediction_report,
)
from modelops.serving.errors import (
    ApiErrorCode,
    batch_prediction_failed_error,
    batch_report_not_found_error,
    invalid_csv_error,
    model_reload_failed_error,
    prediction_failed_error,
)
from modelops.serving.logging import log_event
from modelops.serving.metrics import (
    record_api_error_metrics,
    record_model_reload_metrics,
    record_prediction_request,
)
from modelops.serving.model_loader import get_champion_model_uri, reload_champion_model
from modelops.serving.prediction import predict_breast_cancer
from modelops.serving.schemas import (
    BatchPredictionHistoryResponse,
    BatchPredictionReportResponse,
    BatchPredictionRequest,
    BatchPredictionResponse,
    BreastCancerPredictionRequest,
    CurrentModelResponse,
    DriftReportResponse,
    HealthResponse,
    MetadataResponse,
    ModelInfoResponse,
    ModelReloadResponse,
    PredictionResponse,
    PredictionSummaryResponse,
)

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/metadata", response_model=MetadataResponse)
def metadata() -> MetadataResponse:
    settings = get_settings()

    return MetadataResponse(
        app_name=settings.app_name,
        environment=settings.app_env,
        model_name=settings.model_name,
        model_alias=settings.model_alias,
    )


@router.get("/model/info", response_model=ModelInfoResponse)
def model_info() -> ModelInfoResponse:
    settings = get_settings()

    return ModelInfoResponse(
        model_name=settings.model_name,
        model_alias=settings.model_alias,
        model_uri=get_champion_model_uri(),
    )


@router.get("/model/current", response_model=CurrentModelResponse)
def current_model() -> CurrentModelResponse:
    settings = get_settings()

    return CurrentModelResponse(
        model_name=settings.model_name,
        model_alias=settings.model_alias,
        model_uri=get_champion_model_uri(),
    )


@router.post("/model/reload", response_model=ModelReloadResponse)
def reload_model() -> ModelReloadResponse:
    settings = get_settings()

    try:
        reload_champion_model()
    except Exception as exc:
        raise model_reload_failed_error(f"Failed to reload champion model: {exc}") from exc

    log_event(
        "model_reloaded",
        model_name=settings.model_name,
        model_alias=settings.model_alias,
        model_uri=get_champion_model_uri(),
    )

    record_model_reload_metrics(
        model_name=settings.model_name,
        model_alias=settings.model_alias,
    )

    return ModelReloadResponse(
        model_name=settings.model_name,
        model_alias=settings.model_alias,
        model_uri=get_champion_model_uri(),
        reloaded=True,
    )


@router.post("/predict", response_model=PredictionResponse)
def predict(request: BreastCancerPredictionRequest) -> PredictionResponse:
    try:
        return predict_breast_cancer(request)
    except Exception as exc:
        record_prediction_request("failure")
        raise prediction_failed_error(f"Prediction failed: {exc}") from exc


@router.post("/predict/batch", response_model=BatchPredictionResponse)
def predict_batch(request: BatchPredictionRequest) -> BatchPredictionResponse:
    try:
        return predict_breast_cancer_batch(request)
    except Exception as exc:
        raise batch_prediction_failed_error(f"Batch prediction failed: {exc}") from exc


@router.post("/predict/batch/file", response_model=BatchPredictionResponse)
async def predict_batch_file(
    file: Annotated[bytes, File()],
) -> BatchPredictionResponse:
    try:
        return predict_breast_cancer_batch_csv(file)
    except ValueError as exc:
        log_event(
            "invalid_csv_upload",
            level=30,
            reason=str(exc),
        )
        record_api_error_metrics(
            error_code=ApiErrorCode.INVALID_CSV,
            endpoint="/predict/batch/file",
        )
        raise invalid_csv_error(str(exc)) from exc
    except Exception as exc:
        raise batch_prediction_failed_error(f"Batch CSV prediction failed: {exc}") from exc


@router.get(
    "/predict/batch/history",
    response_model=BatchPredictionHistoryResponse,
)
def batch_prediction_history() -> BatchPredictionHistoryResponse:
    return list_batch_prediction_reports()


@router.get(
    "/predict/batch/history/{batch_id}",
    response_model=BatchPredictionReportResponse,
)
def batch_prediction_report(batch_id: str) -> BatchPredictionReportResponse:
    try:
        return read_batch_prediction_report(batch_id)
    except FileNotFoundError as exc:
        log_event(
            "batch_report_not_found",
            level=30,
            batch_id=batch_id,
        )
        record_api_error_metrics(
            error_code=ApiErrorCode.BATCH_REPORT_NOT_FOUND,
            endpoint="/predict/batch/history/{batch_id}",
        )
        raise batch_report_not_found_error(batch_id) from exc


@router.get(
    "/monitoring/predictions/summary",
    response_model=PredictionSummaryResponse,
)
def prediction_summary() -> PredictionSummaryResponse:
    return PredictionSummaryResponse.model_validate(get_prediction_summary())


@router.get("/monitoring/drift/report", response_model=DriftReportResponse)
def drift_report() -> DriftReportResponse:
    return DriftReportResponse.model_validate(generate_drift_report())
