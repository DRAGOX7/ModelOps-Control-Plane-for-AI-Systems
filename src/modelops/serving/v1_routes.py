from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File

from modelops.serving import routes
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

router = APIRouter(prefix="/v1")


class V1MetadataResponse(MetadataResponse):
    api_version: str


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return routes.health()


@router.get("/metadata", response_model=V1MetadataResponse)
def metadata() -> V1MetadataResponse:
    legacy_metadata = routes.metadata()
    return V1MetadataResponse(
        **legacy_metadata.model_dump(),
        api_version="v1",
    )


@router.get("/models/info", response_model=ModelInfoResponse)
def model_info() -> ModelInfoResponse:
    return routes.model_info()


@router.get("/models/current", response_model=CurrentModelResponse)
def current_model() -> CurrentModelResponse:
    return routes.current_model()


@router.post("/models/reload", response_model=ModelReloadResponse)
def reload_model() -> ModelReloadResponse:
    return routes.reload_model()


@router.post("/predictions", response_model=PredictionResponse)
def predict(request: BreastCancerPredictionRequest) -> PredictionResponse:
    return routes.predict(request)


@router.post("/predictions/batch", response_model=BatchPredictionResponse)
def predict_batch(request: BatchPredictionRequest) -> BatchPredictionResponse:
    return routes.predict_batch(request)


@router.post("/predictions/batch/file", response_model=BatchPredictionResponse)
async def predict_batch_file(
    file: Annotated[bytes, File()],
) -> BatchPredictionResponse:
    return await routes.predict_batch_file(file)


@router.get(
    "/predictions/batch/history",
    response_model=BatchPredictionHistoryResponse,
)
def batch_prediction_history() -> BatchPredictionHistoryResponse:
    return routes.batch_prediction_history()


@router.get(
    "/predictions/batch/history/{batch_id}",
    response_model=BatchPredictionReportResponse,
)
def batch_prediction_report(batch_id: str) -> BatchPredictionReportResponse:
    return routes.batch_prediction_report(batch_id)


@router.get(
    "/monitoring/predictions/summary",
    response_model=PredictionSummaryResponse,
)
def prediction_summary() -> PredictionSummaryResponse:
    return routes.prediction_summary()


@router.get("/monitoring/drift/report", response_model=DriftReportResponse)
def drift_report() -> DriftReportResponse:
    return routes.drift_report()
