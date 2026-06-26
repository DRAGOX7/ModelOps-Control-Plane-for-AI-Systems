from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, File

from modelops.core.config import get_settings
from modelops.registry.rollback import (
    ModelVersionNotFoundError,
    list_registered_model_versions,
    rollback_registered_model_alias,
)
from modelops.serving import routes
from modelops.serving.auth import require_admin_api_key, require_api_key
from modelops.serving.errors import (
    model_registry_unavailable_error,
    model_reload_failed_error,
    model_rollback_failed_error,
    model_version_not_found_error,
)
from modelops.serving.model_loader import reload_champion_model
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
    ModelRollbackRequest,
    ModelRollbackResponse,
    ModelVersionItem,
    ModelVersionsResponse,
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


ApiKeyDependency = Depends(require_api_key)
AdminApiKeyDependency = Depends(require_admin_api_key)


@router.get(
    "/models/info",
    response_model=ModelInfoResponse,
    dependencies=[ApiKeyDependency],
)
def model_info() -> ModelInfoResponse:
    return routes.model_info()


@router.get(
    "/models/current",
    response_model=CurrentModelResponse,
    dependencies=[ApiKeyDependency],
)
def current_model() -> CurrentModelResponse:
    return routes.current_model()


@router.post(
    "/models/reload",
    response_model=ModelReloadResponse,
    dependencies=[AdminApiKeyDependency],
)
def reload_model() -> ModelReloadResponse:
    return routes.reload_model()


@router.get(
    "/models/versions",
    response_model=ModelVersionsResponse,
    dependencies=[ApiKeyDependency],
)
def model_versions() -> ModelVersionsResponse:
    settings = get_settings()

    try:
        versions = list_registered_model_versions(
            model_name=settings.model_name,
            champion_alias=settings.model_alias,
        )
    except Exception as exc:
        raise model_registry_unavailable_error(
            f"Failed to read model registry versions: {exc}"
        ) from exc

    return ModelVersionsResponse(
        model_name=settings.model_name,
        versions=[ModelVersionItem(**version.__dict__) for version in versions],
    )


@router.post(
    "/models/rollback",
    response_model=ModelRollbackResponse,
    dependencies=[AdminApiKeyDependency],
)
def rollback_model(request: ModelRollbackRequest) -> ModelRollbackResponse:
    settings = get_settings()

    try:
        rollback_result = rollback_registered_model_alias(
            model_name=settings.model_name,
            alias=settings.model_alias,
            target_version=request.target_version,
        )
    except ModelVersionNotFoundError as exc:
        raise model_version_not_found_error(exc.model_name, exc.version) from exc
    except Exception as exc:
        raise model_rollback_failed_error(f"Failed to roll back model alias: {exc}") from exc

    reloaded = False
    if request.reload_after_rollback:
        try:
            reload_champion_model()
        except Exception as exc:
            raise model_reload_failed_error(
                f"Rollback applied, but failed to reload champion model: {exc}"
            ) from exc
        reloaded = True

    return ModelRollbackResponse(
        model_name=settings.model_name,
        target_version=request.target_version,
        alias=settings.model_alias,
        rollback_applied=True,
        reloaded=reloaded,
        reason=request.reason,
        previous_champion_version=rollback_result.previous_champion_version,
        current_champion_version=rollback_result.current_champion_version,
        timestamp_utc=datetime.now(timezone.utc),
    )


@router.post(
    "/predictions",
    response_model=PredictionResponse,
    dependencies=[ApiKeyDependency],
)
def predict(request: BreastCancerPredictionRequest) -> PredictionResponse:
    return routes.predict(request)


@router.post(
    "/predictions/batch",
    response_model=BatchPredictionResponse,
    dependencies=[ApiKeyDependency],
)
def predict_batch(request: BatchPredictionRequest) -> BatchPredictionResponse:
    return routes.predict_batch(request)


@router.post(
    "/predictions/batch/file",
    response_model=BatchPredictionResponse,
    dependencies=[ApiKeyDependency],
)
async def predict_batch_file(
    file: Annotated[bytes, File()],
) -> BatchPredictionResponse:
    return await routes.predict_batch_file(file)


@router.get(
    "/predictions/batch/history",
    response_model=BatchPredictionHistoryResponse,
    dependencies=[ApiKeyDependency],
)
def batch_prediction_history() -> BatchPredictionHistoryResponse:
    return routes.batch_prediction_history()


@router.get(
    "/predictions/batch/history/{batch_id}",
    response_model=BatchPredictionReportResponse,
    dependencies=[ApiKeyDependency],
)
def batch_prediction_report(batch_id: str) -> BatchPredictionReportResponse:
    return routes.batch_prediction_report(batch_id)


@router.get(
    "/monitoring/predictions/summary",
    response_model=PredictionSummaryResponse,
    dependencies=[ApiKeyDependency],
)
def prediction_summary() -> PredictionSummaryResponse:
    return routes.prediction_summary()


@router.get(
    "/monitoring/drift/report",
    response_model=DriftReportResponse,
    dependencies=[ApiKeyDependency],
)
def drift_report() -> DriftReportResponse:
    return routes.drift_report()
