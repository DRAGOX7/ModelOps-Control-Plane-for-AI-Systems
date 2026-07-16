from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request

from modelops.audit.logger import read_recent_audit_events, write_audit_event
from modelops.core.config import get_settings
from modelops.registry.promotion import (
    ModelAliasNotFoundError,
    get_model_aliases,
    promote_model_version_to_staging,
    promote_staging_to_champion,
)
from modelops.registry.promotion import (
    ModelVersionNotFoundError as PromotionModelVersionNotFoundError,
)
from modelops.registry.rollback import (
    ModelVersionNotFoundError,
    list_registered_model_versions,
    rollback_registered_model_alias,
)
from modelops.security.permissions import Permission
from modelops.serving import routes
from modelops.serving.adapters import get_prediction_adapter
from modelops.serving.auth import require_permission
from modelops.serving.errors import (
    batch_size_exceeded_error,
    model_alias_not_found_error,
    model_not_ready_error,
    model_promotion_failed_error,
    model_registry_unavailable_error,
    model_reload_failed_error,
    model_rollback_failed_error,
    model_version_not_found_error,
    payload_too_large_error,
)
from modelops.serving.metrics import record_dependency_ready
from modelops.serving.model_loader import reload_champion_model
from modelops.serving.schemas import (
    AuditEventResponse,
    AuditEventsResponse,
    BatchPredictionHistoryResponse,
    BatchPredictionReportResponse,
    BatchPredictionRequest,
    BatchPredictionResponse,
    BreastCancerPredictionRequest,
    CurrentModelResponse,
    DriftReportResponse,
    HealthResponse,
    MetadataResponse,
    ModelAliasesResponse,
    ModelInfoResponse,
    ModelPromotionResponse,
    ModelPromotionToChampionRequest,
    ModelPromotionToStagingRequest,
    ModelReloadResponse,
    ModelRollbackRequest,
    ModelRollbackResponse,
    ModelVersionItem,
    ModelVersionsResponse,
    PredictionResponse,
    PredictionSummaryResponse,
)
from modelops.serving.security_composition import get_authorization_service
from modelops.serving.state_composition import get_state_components

router = APIRouter(prefix="/v1")


class V1MetadataResponse(MetadataResponse):
    api_version: str


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return routes.health()


@router.get("/health/live", response_model=HealthResponse)
def health_live() -> HealthResponse:
    return routes.health()


@router.get("/health/ready", response_model=HealthResponse)
def health_ready() -> HealthResponse:
    try:
        model_details = get_prediction_adapter().readiness_details()
        state = get_state_components()
        details = state.readiness_details()
        record_dependency_ready("postgres", bool(details.get("database_ready", False)))
        record_dependency_ready("minio", bool(details.get("artifact_store_ready", False)))
        record_dependency_ready("identity_repository", bool(details.get("identity_ready", False)))
        record_dependency_ready("job_coordination", bool(details.get("coordination_ready", False)))
        record_dependency_ready("mlflow", bool(model_details.get("model_loaded", True)))
        if not all(value for key, value in details.items() if key.endswith("_ready")):
            raise RuntimeError("Shared operational state is not ready.")
        settings = get_settings()
        if settings.modelops_auth_mode in {"hybrid", "identity"}:
            get_authorization_service()
            if (
                settings.modelops_auth_mode == "identity"
                and not settings.modelops_identity_bootstrap_mode
                and state.identity_repository.count_enabled_administrators() < 1
            ):
                raise RuntimeError("No enabled administrator is configured.")
    except Exception as exc:
        raise model_not_ready_error(str(exc)) from exc

    return HealthResponse(status="ready")


@router.get("/metadata", response_model=V1MetadataResponse)
def metadata() -> V1MetadataResponse:
    legacy_metadata = routes.metadata()
    return V1MetadataResponse(
        **legacy_metadata.model_dump(),
        api_version="v1",
    )


ModelReadDependency = Depends(require_permission(Permission.MODELS_READ))
PredictionDependency = Depends(require_permission(Permission.PREDICTIONS_INVOKE))
MonitoringDependency = Depends(require_permission(Permission.MONITORING_READ))
AdminModelDependency = Depends(require_permission(Permission.MODELS_ROLLBACK))
PromotionEvaluateDependency = Depends(require_permission(Permission.MODELS_PROMOTE_EVALUATE))
PromotionExecuteDependency = Depends(require_permission(Permission.MODELS_PROMOTE_EXECUTE))
JobsReadDependency = Depends(require_permission(Permission.JOBS_READ))
AuditReadDependency = Depends(require_permission(Permission.AUDIT_READ))


@router.get(
    "/models/info",
    response_model=ModelInfoResponse,
    dependencies=[ModelReadDependency],
)
def model_info() -> ModelInfoResponse:
    return routes.model_info()


@router.get(
    "/models/current",
    response_model=CurrentModelResponse,
    dependencies=[ModelReadDependency],
)
def current_model() -> CurrentModelResponse:
    return routes.current_model()


@router.post(
    "/models/reload",
    response_model=ModelReloadResponse,
    dependencies=[AdminModelDependency],
)
def reload_model(request: Request) -> ModelReloadResponse:
    actor_key = request.headers.get("x-api-key")
    write_audit_event(
        event_type="MODEL_RELOAD_REQUESTED",
        actor_key=actor_key,
        route=request.url.path,
        method=request.method,
        status="requested",
    )

    try:
        response = routes.reload_model()
    except HTTPException as exc:
        write_audit_event(
            event_type="MODEL_RELOAD_FAILED",
            actor_key=actor_key,
            route=request.url.path,
            method=request.method,
            status="failed",
            reason=str(exc.detail),
        )
        raise

    write_audit_event(
        event_type="MODEL_RELOAD_SUCCEEDED",
        actor_key=actor_key,
        route=request.url.path,
        method=request.method,
        status="succeeded",
        metadata=response.model_dump(),
    )
    return response


@router.get(
    "/models/versions",
    response_model=ModelVersionsResponse,
    dependencies=[ModelReadDependency],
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


@router.get(
    "/models/aliases",
    response_model=ModelAliasesResponse,
    dependencies=[ModelReadDependency],
)
def model_aliases() -> ModelAliasesResponse:
    settings = get_settings()
    aliases = get_model_aliases(
        model_name=settings.model_name,
        aliases=("staging", settings.model_alias),
    )
    return ModelAliasesResponse(
        model_name=settings.model_name,
        aliases=aliases,
    )


@router.post(
    "/models/promote/staging",
    response_model=ModelPromotionResponse,
    dependencies=[AdminModelDependency],
)
def promote_to_staging(
    request: Request,
    promotion_request: ModelPromotionToStagingRequest,
) -> ModelPromotionResponse:
    settings = get_settings()
    actor_key = request.headers.get("x-api-key")

    write_audit_event(
        event_type="MODEL_PROMOTE_STAGING_REQUESTED",
        actor_key=actor_key,
        route=request.url.path,
        method=request.method,
        status="requested",
        reason=promotion_request.reason,
        metadata={"target_version": promotion_request.target_version},
    )

    try:
        promotion_result = promote_model_version_to_staging(
            model_name=settings.model_name,
            staging_alias="staging",
            target_version=promotion_request.target_version,
            reason=promotion_request.reason,
        )
    except PromotionModelVersionNotFoundError as exc:
        write_audit_event(
            event_type="MODEL_PROMOTE_STAGING_FAILED",
            actor_key=actor_key,
            route=request.url.path,
            method=request.method,
            status="failed",
            reason=str(exc),
            metadata={"target_version": promotion_request.target_version},
        )
        raise model_version_not_found_error(exc.model_name, exc.version) from exc
    except Exception as exc:
        write_audit_event(
            event_type="MODEL_PROMOTE_STAGING_FAILED",
            actor_key=actor_key,
            route=request.url.path,
            method=request.method,
            status="failed",
            reason=str(exc),
            metadata={"target_version": promotion_request.target_version},
        )
        raise model_promotion_failed_error(f"Failed to promote model to staging: {exc}") from exc

    response = ModelPromotionResponse(
        model_name=promotion_result.model_name,
        alias=promotion_result.alias,
        target_version=promotion_result.target_version,
        reason=promotion_result.reason,
        reloaded=False,
        source_alias=promotion_result.source_alias,
        timestamp_utc=datetime.now(timezone.utc),
    )
    write_audit_event(
        event_type="MODEL_PROMOTE_STAGING_SUCCEEDED",
        actor_key=actor_key,
        route=request.url.path,
        method=request.method,
        status="succeeded",
        reason=promotion_request.reason,
        metadata=response.model_dump(mode="json"),
    )
    return response


@router.post(
    "/models/promote/champion",
    response_model=ModelPromotionResponse,
    dependencies=[AdminModelDependency],
)
def promote_to_champion(
    request: Request,
    promotion_request: ModelPromotionToChampionRequest,
) -> ModelPromotionResponse:
    settings = get_settings()
    actor_key = request.headers.get("x-api-key")

    write_audit_event(
        event_type="MODEL_PROMOTE_CHAMPION_REQUESTED",
        actor_key=actor_key,
        route=request.url.path,
        method=request.method,
        status="requested",
        reason=promotion_request.reason,
        metadata={"source_alias": "staging", "target_alias": settings.model_alias},
    )

    try:
        promotion_result = promote_staging_to_champion(
            model_name=settings.model_name,
            staging_alias="staging",
            champion_alias=settings.model_alias,
            reason=promotion_request.reason,
        )
    except ModelAliasNotFoundError as exc:
        write_audit_event(
            event_type="MODEL_PROMOTE_CHAMPION_FAILED",
            actor_key=actor_key,
            route=request.url.path,
            method=request.method,
            status="failed",
            reason=str(exc),
            metadata={"source_alias": "staging"},
        )
        raise model_alias_not_found_error(exc.model_name, exc.alias) from exc
    except Exception as exc:
        write_audit_event(
            event_type="MODEL_PROMOTE_CHAMPION_FAILED",
            actor_key=actor_key,
            route=request.url.path,
            method=request.method,
            status="failed",
            reason=str(exc),
        )
        raise model_promotion_failed_error(f"Failed to promote staging to champion: {exc}") from exc

    reloaded = False
    if promotion_request.reload_after_promotion:
        try:
            reload_champion_model()
        except Exception as exc:
            write_audit_event(
                event_type="MODEL_PROMOTE_CHAMPION_FAILED",
                actor_key=actor_key,
                route=request.url.path,
                method=request.method,
                status="failed",
                reason=str(exc),
                metadata={"target_version": promotion_result.target_version},
            )
            raise model_reload_failed_error(
                f"Promotion applied, but failed to reload champion model: {exc}"
            ) from exc
        reloaded = True

    response = ModelPromotionResponse(
        model_name=promotion_result.model_name,
        alias=promotion_result.alias,
        target_version=promotion_result.target_version,
        reason=promotion_result.reason,
        reloaded=reloaded,
        source_alias=promotion_result.source_alias,
        timestamp_utc=datetime.now(timezone.utc),
    )
    write_audit_event(
        event_type="MODEL_PROMOTE_CHAMPION_SUCCEEDED",
        actor_key=actor_key,
        route=request.url.path,
        method=request.method,
        status="succeeded",
        reason=promotion_request.reason,
        metadata=response.model_dump(mode="json"),
    )
    return response


@router.post(
    "/models/rollback",
    response_model=ModelRollbackResponse,
    dependencies=[AdminModelDependency],
)
def rollback_model(
    request: Request,
    rollback_request: ModelRollbackRequest,
) -> ModelRollbackResponse:
    settings = get_settings()
    actor_key = request.headers.get("x-api-key")

    write_audit_event(
        event_type="MODEL_ROLLBACK_REQUESTED",
        actor_key=actor_key,
        route=request.url.path,
        method=request.method,
        status="requested",
        reason=rollback_request.reason,
        metadata={
            "target_version": rollback_request.target_version,
            "reload_after_rollback": rollback_request.reload_after_rollback,
        },
    )

    try:
        rollback_result = rollback_registered_model_alias(
            model_name=settings.model_name,
            alias=settings.model_alias,
            target_version=rollback_request.target_version,
        )
    except ModelVersionNotFoundError as exc:
        write_audit_event(
            event_type="MODEL_ROLLBACK_FAILED",
            actor_key=actor_key,
            route=request.url.path,
            method=request.method,
            status="failed",
            reason=str(exc),
            metadata={"target_version": rollback_request.target_version},
        )
        raise model_version_not_found_error(exc.model_name, exc.version) from exc
    except Exception as exc:
        write_audit_event(
            event_type="MODEL_ROLLBACK_FAILED",
            actor_key=actor_key,
            route=request.url.path,
            method=request.method,
            status="failed",
            reason=str(exc),
            metadata={"target_version": rollback_request.target_version},
        )
        raise model_rollback_failed_error(f"Failed to roll back model alias: {exc}") from exc

    reloaded = False
    if rollback_request.reload_after_rollback:
        try:
            reload_champion_model()
        except Exception as exc:
            write_audit_event(
                event_type="MODEL_ROLLBACK_FAILED",
                actor_key=actor_key,
                route=request.url.path,
                method=request.method,
                status="failed",
                reason=str(exc),
                metadata={"target_version": rollback_request.target_version},
            )
            raise model_reload_failed_error(
                f"Rollback applied, but failed to reload champion model: {exc}"
            ) from exc
        reloaded = True

    response = ModelRollbackResponse(
        model_name=settings.model_name,
        target_version=rollback_request.target_version,
        alias=settings.model_alias,
        rollback_applied=True,
        reloaded=reloaded,
        reason=rollback_request.reason,
        previous_champion_version=rollback_result.previous_champion_version,
        current_champion_version=rollback_result.current_champion_version,
        timestamp_utc=datetime.now(timezone.utc),
    )

    write_audit_event(
        event_type="MODEL_ROLLBACK_SUCCEEDED",
        actor_key=actor_key,
        route=request.url.path,
        method=request.method,
        status="succeeded",
        reason=rollback_request.reason,
        metadata={
            "target_version": rollback_request.target_version,
            "previous_champion_version": rollback_result.previous_champion_version,
            "current_champion_version": rollback_result.current_champion_version,
            "reloaded": reloaded,
        },
    )
    return response


@router.post(
    "/predictions",
    response_model=PredictionResponse,
    dependencies=[PredictionDependency],
)
def predict(request: BreastCancerPredictionRequest) -> PredictionResponse:
    return routes.predict(request)


@router.post(
    "/predictions/batch",
    response_model=BatchPredictionResponse,
    dependencies=[PredictionDependency],
)
def predict_batch(
    request: Request,
    batch_request: BatchPredictionRequest,
) -> BatchPredictionResponse:
    settings = get_settings()
    row_count = len(batch_request.records)
    if row_count > settings.modelops_max_batch_rows:
        write_audit_event(
            event_type="BATCH_REJECTED",
            actor_key=request.headers.get("x-api-key"),
            route=request.url.path,
            method=request.method,
            status="failed",
            reason="Batch size exceeds configured row limit.",
            metadata={"row_count": row_count, "max_rows": settings.modelops_max_batch_rows},
        )
        raise batch_size_exceeded_error(
            row_count=row_count,
            max_rows=settings.modelops_max_batch_rows,
        )

    return routes.predict_batch(batch_request)


@router.post(
    "/predictions/batch/file",
    response_model=BatchPredictionResponse,
    dependencies=[PredictionDependency],
)
async def predict_batch_file(
    request: Request,
    file: Annotated[bytes, File()],
) -> BatchPredictionResponse:
    settings = get_settings()
    if len(file) > settings.modelops_max_csv_upload_bytes:
        write_audit_event(
            event_type="PAYLOAD_REJECTED",
            actor_key=request.headers.get("x-api-key"),
            route=request.url.path,
            method=request.method,
            status="failed",
            reason="CSV upload exceeds the configured size limit.",
            metadata={
                "payload_bytes": len(file),
                "limit_bytes": settings.modelops_max_csv_upload_bytes,
            },
        )
        raise payload_too_large_error(
            "CSV upload exceeds the configured size limit.",
            limit_bytes=settings.modelops_max_csv_upload_bytes,
        )

    return await routes.predict_batch_file(file)


@router.get(
    "/predictions/batch/history",
    response_model=BatchPredictionHistoryResponse,
    dependencies=[PredictionDependency],
)
def batch_prediction_history() -> BatchPredictionHistoryResponse:
    return routes.batch_prediction_history()


@router.get(
    "/predictions/batch/history/{batch_id}",
    response_model=BatchPredictionReportResponse,
    dependencies=[PredictionDependency],
)
def batch_prediction_report(batch_id: str) -> BatchPredictionReportResponse:
    return routes.batch_prediction_report(batch_id)


@router.get(
    "/monitoring/predictions/summary",
    response_model=PredictionSummaryResponse,
    dependencies=[MonitoringDependency],
)
def prediction_summary() -> PredictionSummaryResponse:
    return routes.prediction_summary()


@router.get(
    "/monitoring/drift/report",
    response_model=DriftReportResponse,
    dependencies=[MonitoringDependency],
)
def drift_report() -> DriftReportResponse:
    return routes.drift_report()


@router.get(
    "/audit/events",
    response_model=AuditEventsResponse,
    dependencies=[AuditReadDependency],
)
def audit_events(limit: Annotated[int, Query(ge=1, le=200)] = 50) -> AuditEventsResponse:
    events = read_recent_audit_events(limit=limit)
    return AuditEventsResponse(
        event_count=len(events),
        events=[AuditEventResponse.model_validate(event) for event in events],
    )
