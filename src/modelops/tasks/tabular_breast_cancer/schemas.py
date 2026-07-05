from __future__ import annotations

from pydantic import BaseModel, Field

from modelops.tasks.tabular_breast_cancer import contract as breast_cancer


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
