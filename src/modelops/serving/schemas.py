from datetime import datetime
from typing import Any

from pydantic import BaseModel, field_validator

from modelops.tasks.tabular_breast_cancer.schemas import (
    BatchPredictionHistoryItem,
    BatchPredictionHistoryResponse,
    BatchPredictionItem,
    BatchPredictionReportResponse,
    BatchPredictionRequest,
    BatchPredictionResponse,
    BreastCancerPredictionRequest,
    PredictionResponse,
)


class HealthResponse(BaseModel):
    status: str


class MetadataResponse(BaseModel):
    app_name: str
    environment: str
    model_name: str
    model_alias: str


class ModelInfoResponse(BaseModel):
    model_name: str
    model_alias: str
    model_uri: str


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    details: dict[str, object] = {}


class PredictionSummaryResponse(BaseModel):
    total_predictions: int
    average_latency_ms: float | None
    prediction_distribution: dict[str, int]
    latest_timestamp_utc: str | None
    model_uri: str | None


class FeatureDriftResponse(BaseModel):
    feature: str
    reference_mean: float
    current_mean: float
    relative_mean_difference: float
    psi: float
    ks_statistic: float | None
    ks_p_value: float | None
    drift_severity: str
    drift_detected: bool


class DriftThresholdsResponse(BaseModel):
    psi_low: float
    psi_high: float
    ks_p_value: float
    min_records: int
    relative_mean_difference: float


class TopDriftedFeatureResponse(BaseModel):
    feature: str
    psi: float
    severity: str


class DriftReportResponse(BaseModel):
    reference_data_path: str
    inference_record_count: int
    checked_feature_count: int
    drifted_feature_count: int
    drift_detected: bool
    drift_severity: str
    insufficient_data: bool
    method: str
    thresholds: DriftThresholdsResponse
    relative_mean_diff_threshold: float
    drifted_features: list[str]
    top_drifted_features: list[TopDriftedFeatureResponse]
    feature_results: list[FeatureDriftResponse]


class CurrentModelResponse(BaseModel):
    model_name: str
    model_alias: str
    model_uri: str


class ModelReloadResponse(BaseModel):
    model_name: str
    model_alias: str
    model_uri: str
    reloaded: bool


class ModelVersionItem(BaseModel):
    version: str
    creation_timestamp: int | None
    last_updated_timestamp: int | None
    current_stage: str | None
    aliases: list[str]
    run_id: str | None
    status: str | None
    is_champion: bool


class ModelVersionsResponse(BaseModel):
    model_name: str
    versions: list[ModelVersionItem]


class ModelRollbackRequest(BaseModel):
    target_version: str
    reason: str
    reload_after_rollback: bool = True

    @field_validator("target_version", mode="before")
    @classmethod
    def coerce_target_version(cls, value: Any) -> str:
        return str(value)

    @field_validator("reason")
    @classmethod
    def reason_must_not_be_empty(cls, value: str) -> str:
        reason = value.strip()
        if not reason:
            raise ValueError("Rollback reason must not be empty.")
        return reason


class ModelRollbackResponse(BaseModel):
    model_name: str
    target_version: str
    alias: str
    rollback_applied: bool
    reloaded: bool
    reason: str
    previous_champion_version: str | None
    current_champion_version: str
    timestamp_utc: datetime


class ModelPromotionToStagingRequest(BaseModel):
    target_version: str
    reason: str
    reload_after_promotion: bool = False

    @field_validator("target_version", mode="before")
    @classmethod
    def coerce_target_version(cls, value: Any) -> str:
        return str(value)

    @field_validator("reason")
    @classmethod
    def promotion_reason_must_not_be_empty(cls, value: str) -> str:
        reason = value.strip()
        if not reason:
            raise ValueError("Promotion reason must not be empty.")
        return reason


class ModelPromotionToChampionRequest(BaseModel):
    reason: str
    reload_after_promotion: bool = True

    @field_validator("reason")
    @classmethod
    def promotion_reason_must_not_be_empty(cls, value: str) -> str:
        reason = value.strip()
        if not reason:
            raise ValueError("Promotion reason must not be empty.")
        return reason


class ModelPromotionResponse(BaseModel):
    model_name: str
    alias: str
    target_version: str
    reason: str
    reloaded: bool
    source_alias: str | None = None
    timestamp_utc: datetime


class ModelAliasesResponse(BaseModel):
    model_name: str
    aliases: dict[str, str | None]


class AuditEventResponse(BaseModel):
    event_id: str
    timestamp_utc: str
    event_type: str
    actor_type: str
    actor_key_hash: str | None
    actor_key_label: str | None
    route: str | None
    method: str | None
    status: str | None
    reason: str | None
    metadata: dict[str, Any]
    request_id: str | None = None
    correlation_id: str | None = None
    trace_id: str | None = None
    span_id: str | None = None
    parent_span_id: str | None = None


class AuditEventsResponse(BaseModel):
    event_count: int
    events: list[AuditEventResponse]


__all__ = [
    "AuditEventResponse",
    "AuditEventsResponse",
    "BatchPredictionHistoryItem",
    "BatchPredictionHistoryResponse",
    "BatchPredictionItem",
    "BatchPredictionReportResponse",
    "BatchPredictionRequest",
    "BatchPredictionResponse",
    "BreastCancerPredictionRequest",
    "CurrentModelResponse",
    "DriftReportResponse",
    "DriftThresholdsResponse",
    "ErrorResponse",
    "FeatureDriftResponse",
    "HealthResponse",
    "MetadataResponse",
    "ModelAliasesResponse",
    "ModelInfoResponse",
    "ModelPromotionResponse",
    "ModelPromotionToChampionRequest",
    "ModelPromotionToStagingRequest",
    "ModelReloadResponse",
    "ModelRollbackRequest",
    "ModelRollbackResponse",
    "ModelVersionItem",
    "ModelVersionsResponse",
    "PredictionResponse",
    "PredictionSummaryResponse",
    "TopDriftedFeatureResponse",
]
