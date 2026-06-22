from pydantic import BaseModel, Field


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
    mean_radius: float = Field(alias="mean radius", ge=0)
    mean_texture: float = Field(alias="mean texture", ge=0)
    mean_perimeter: float = Field(alias="mean perimeter", ge=0)
    mean_area: float = Field(alias="mean area", ge=0)
    mean_smoothness: float = Field(alias="mean smoothness", ge=0)
    mean_compactness: float = Field(alias="mean compactness", ge=0)
    mean_concavity: float = Field(alias="mean concavity", ge=0)
    mean_concave_points: float = Field(alias="mean concave points", ge=0)
    mean_symmetry: float = Field(alias="mean symmetry", ge=0)
    mean_fractal_dimension: float = Field(alias="mean fractal dimension", ge=0)

    radius_error: float = Field(alias="radius error", ge=0)
    texture_error: float = Field(alias="texture error", ge=0)
    perimeter_error: float = Field(alias="perimeter error", ge=0)
    area_error: float = Field(alias="area error", ge=0)
    smoothness_error: float = Field(alias="smoothness error", ge=0)
    compactness_error: float = Field(alias="compactness error", ge=0)
    concavity_error: float = Field(alias="concavity error", ge=0)
    concave_points_error: float = Field(alias="concave points error", ge=0)
    symmetry_error: float = Field(alias="symmetry error", ge=0)
    fractal_dimension_error: float = Field(alias="fractal dimension error", ge=0)

    worst_radius: float = Field(alias="worst radius", ge=0)
    worst_texture: float = Field(alias="worst texture", ge=0)
    worst_perimeter: float = Field(alias="worst perimeter", ge=0)
    worst_area: float = Field(alias="worst area", ge=0)
    worst_smoothness: float = Field(alias="worst smoothness", ge=0)
    worst_compactness: float = Field(alias="worst compactness", ge=0)
    worst_concavity: float = Field(alias="worst concavity", ge=0)
    worst_concave_points: float = Field(alias="worst concave points", ge=0)
    worst_symmetry: float = Field(alias="worst symmetry", ge=0)
    worst_fractal_dimension: float = Field(alias="worst fractal dimension", ge=0)

    def to_feature_dict(self) -> dict[str, float]:
        return self.model_dump(by_alias=True)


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
    drift_detected: bool


class DriftReportResponse(BaseModel):
    reference_data_path: str
    inference_record_count: int
    checked_feature_count: int
    drifted_feature_count: int
    drift_detected: bool
    relative_mean_diff_threshold: float
    drifted_features: list[str]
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
