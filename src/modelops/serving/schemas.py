from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

from modelops.tasks.tabular_breast_cancer import contract as breast_cancer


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


class BreastCancerPredictionRequest(BaseModel):
    mean_radius: float = Field(alias=breast_cancer.MEAN_RADIUS_COLUMN, ge=0)
    mean_texture: float = Field(alias=breast_cancer.MEAN_TEXTURE_COLUMN, ge=0)
    mean_perimeter: float = Field(alias=breast_cancer.MEAN_PERIMETER_COLUMN, ge=0)
    mean_area: float = Field(alias=breast_cancer.MEAN_AREA_COLUMN, ge=0)
    mean_smoothness: float = Field(alias=breast_cancer.MEAN_SMOOTHNESS_COLUMN, ge=0)
    mean_compactness: float = Field(alias=breast_cancer.MEAN_COMPACTNESS_COLUMN, ge=0)
    mean_concavity: float = Field(alias=breast_cancer.MEAN_CONCAVITY_COLUMN, ge=0)
    mean_concave_points: float = Field(alias=breast_cancer.MEAN_CONCAVE_POINTS_COLUMN, ge=0)
    mean_symmetry: float = Field(alias=breast_cancer.MEAN_SYMMETRY_COLUMN, ge=0)
    mean_fractal_dimension: float = Field(alias=breast_cancer.MEAN_FRACTAL_DIMENSION_COLUMN, ge=0)

    radius_error: float = Field(alias=breast_cancer.RADIUS_ERROR_COLUMN, ge=0)
    texture_error: float = Field(alias=breast_cancer.TEXTURE_ERROR_COLUMN, ge=0)
    perimeter_error: float = Field(alias=breast_cancer.PERIMETER_ERROR_COLUMN, ge=0)
    area_error: float = Field(alias=breast_cancer.AREA_ERROR_COLUMN, ge=0)
    smoothness_error: float = Field(alias=breast_cancer.SMOOTHNESS_ERROR_COLUMN, ge=0)
    compactness_error: float = Field(alias=breast_cancer.COMPACTNESS_ERROR_COLUMN, ge=0)
    concavity_error: float = Field(alias=breast_cancer.CONCAVITY_ERROR_COLUMN, ge=0)
    concave_points_error: float = Field(alias=breast_cancer.CONCAVE_POINTS_ERROR_COLUMN, ge=0)
    symmetry_error: float = Field(alias=breast_cancer.SYMMETRY_ERROR_COLUMN, ge=0)
    fractal_dimension_error: float = Field(alias=breast_cancer.FRACTAL_DIMENSION_ERROR_COLUMN, ge=0)

    worst_radius: float = Field(alias=breast_cancer.WORST_RADIUS_COLUMN, ge=0)
    worst_texture: float = Field(alias=breast_cancer.WORST_TEXTURE_COLUMN, ge=0)
    worst_perimeter: float = Field(alias=breast_cancer.WORST_PERIMETER_COLUMN, ge=0)
    worst_area: float = Field(alias=breast_cancer.WORST_AREA_COLUMN, ge=0)
    worst_smoothness: float = Field(alias=breast_cancer.WORST_SMOOTHNESS_COLUMN, ge=0)
    worst_compactness: float = Field(alias=breast_cancer.WORST_COMPACTNESS_COLUMN, ge=0)
    worst_concavity: float = Field(alias=breast_cancer.WORST_CONCAVITY_COLUMN, ge=0)
    worst_concave_points: float = Field(alias=breast_cancer.WORST_CONCAVE_POINTS_COLUMN, ge=0)
    worst_symmetry: float = Field(alias=breast_cancer.WORST_SYMMETRY_COLUMN, ge=0)
    worst_fractal_dimension: float = Field(alias=breast_cancer.WORST_FRACTAL_DIMENSION_COLUMN, ge=0)

    def to_feature_dict(self) -> dict[str, float]:
        features = self.model_dump(by_alias=True)
        return {
            column: features[column] for column in breast_cancer.BREAST_CANCER_FEATURE_COLUMN_NAMES
        }


class PredictionResponse(BaseModel):
    request_id: str
    model_name: str
    model_alias: str
    model_uri: str
    prediction: int
    prediction_label: str
    probability_class_0: float | None
    probability_class_1: float | None
    latency_ms: float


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


class AuditEventsResponse(BaseModel):
    event_count: int
    events: list[AuditEventResponse]


class BatchPredictionRequest(BaseModel):
    records: list[BreastCancerPredictionRequest]


class BatchPredictionItem(BaseModel):
    row_index: int
    prediction: int
    prediction_label: str
    probability_class_0: float | None
    probability_class_1: float | None


class BatchPredictionHistoryItem(BaseModel):
    batch_id: str
    model_name: str
    model_alias: str
    model_uri: str
    row_count: int
    prediction_distribution: dict[str, int]
    latency_ms: float
    report_path: str


class BatchPredictionHistoryResponse(BaseModel):
    batch_count: int
    batches: list[BatchPredictionHistoryItem]


class BatchPredictionReportResponse(BaseModel):
    batch_id: str
    model_name: str
    model_alias: str
    model_uri: str
    row_count: int
    predictions: list[BatchPredictionItem]
    prediction_distribution: dict[str, int]
    latency_ms: float
    report_path: str


class BatchPredictionResponse(BaseModel):
    batch_id: str
    model_name: str
    model_alias: str
    model_uri: str
    row_count: int
    predictions: list[BatchPredictionItem]
    prediction_distribution: dict[str, int]
    latency_ms: float
    report_path: str
