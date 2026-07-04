from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

import pandas as pd


@dataclass(frozen=True)
class BreastCancerFeature:
    field_name: str
    column_name: str


MEAN_RADIUS_COLUMN: Final = "mean radius"
MEAN_TEXTURE_COLUMN: Final = "mean texture"
MEAN_PERIMETER_COLUMN: Final = "mean perimeter"
MEAN_AREA_COLUMN: Final = "mean area"
MEAN_SMOOTHNESS_COLUMN: Final = "mean smoothness"
MEAN_COMPACTNESS_COLUMN: Final = "mean compactness"
MEAN_CONCAVITY_COLUMN: Final = "mean concavity"
MEAN_CONCAVE_POINTS_COLUMN: Final = "mean concave points"
MEAN_SYMMETRY_COLUMN: Final = "mean symmetry"
MEAN_FRACTAL_DIMENSION_COLUMN: Final = "mean fractal dimension"
RADIUS_ERROR_COLUMN: Final = "radius error"
TEXTURE_ERROR_COLUMN: Final = "texture error"
PERIMETER_ERROR_COLUMN: Final = "perimeter error"
AREA_ERROR_COLUMN: Final = "area error"
SMOOTHNESS_ERROR_COLUMN: Final = "smoothness error"
COMPACTNESS_ERROR_COLUMN: Final = "compactness error"
CONCAVITY_ERROR_COLUMN: Final = "concavity error"
CONCAVE_POINTS_ERROR_COLUMN: Final = "concave points error"
SYMMETRY_ERROR_COLUMN: Final = "symmetry error"
FRACTAL_DIMENSION_ERROR_COLUMN: Final = "fractal dimension error"
WORST_RADIUS_COLUMN: Final = "worst radius"
WORST_TEXTURE_COLUMN: Final = "worst texture"
WORST_PERIMETER_COLUMN: Final = "worst perimeter"
WORST_AREA_COLUMN: Final = "worst area"
WORST_SMOOTHNESS_COLUMN: Final = "worst smoothness"
WORST_COMPACTNESS_COLUMN: Final = "worst compactness"
WORST_CONCAVITY_COLUMN: Final = "worst concavity"
WORST_CONCAVE_POINTS_COLUMN: Final = "worst concave points"
WORST_SYMMETRY_COLUMN: Final = "worst symmetry"
WORST_FRACTAL_DIMENSION_COLUMN: Final = "worst fractal dimension"


BREAST_CANCER_FEATURES: tuple[BreastCancerFeature, ...] = (
    BreastCancerFeature("mean_radius", MEAN_RADIUS_COLUMN),
    BreastCancerFeature("mean_texture", MEAN_TEXTURE_COLUMN),
    BreastCancerFeature("mean_perimeter", MEAN_PERIMETER_COLUMN),
    BreastCancerFeature("mean_area", MEAN_AREA_COLUMN),
    BreastCancerFeature("mean_smoothness", MEAN_SMOOTHNESS_COLUMN),
    BreastCancerFeature("mean_compactness", MEAN_COMPACTNESS_COLUMN),
    BreastCancerFeature("mean_concavity", MEAN_CONCAVITY_COLUMN),
    BreastCancerFeature("mean_concave_points", MEAN_CONCAVE_POINTS_COLUMN),
    BreastCancerFeature("mean_symmetry", MEAN_SYMMETRY_COLUMN),
    BreastCancerFeature("mean_fractal_dimension", MEAN_FRACTAL_DIMENSION_COLUMN),
    BreastCancerFeature("radius_error", RADIUS_ERROR_COLUMN),
    BreastCancerFeature("texture_error", TEXTURE_ERROR_COLUMN),
    BreastCancerFeature("perimeter_error", PERIMETER_ERROR_COLUMN),
    BreastCancerFeature("area_error", AREA_ERROR_COLUMN),
    BreastCancerFeature("smoothness_error", SMOOTHNESS_ERROR_COLUMN),
    BreastCancerFeature("compactness_error", COMPACTNESS_ERROR_COLUMN),
    BreastCancerFeature("concavity_error", CONCAVITY_ERROR_COLUMN),
    BreastCancerFeature("concave_points_error", CONCAVE_POINTS_ERROR_COLUMN),
    BreastCancerFeature("symmetry_error", SYMMETRY_ERROR_COLUMN),
    BreastCancerFeature("fractal_dimension_error", FRACTAL_DIMENSION_ERROR_COLUMN),
    BreastCancerFeature("worst_radius", WORST_RADIUS_COLUMN),
    BreastCancerFeature("worst_texture", WORST_TEXTURE_COLUMN),
    BreastCancerFeature("worst_perimeter", WORST_PERIMETER_COLUMN),
    BreastCancerFeature("worst_area", WORST_AREA_COLUMN),
    BreastCancerFeature("worst_smoothness", WORST_SMOOTHNESS_COLUMN),
    BreastCancerFeature("worst_compactness", WORST_COMPACTNESS_COLUMN),
    BreastCancerFeature("worst_concavity", WORST_CONCAVITY_COLUMN),
    BreastCancerFeature("worst_concave_points", WORST_CONCAVE_POINTS_COLUMN),
    BreastCancerFeature("worst_symmetry", WORST_SYMMETRY_COLUMN),
    BreastCancerFeature("worst_fractal_dimension", WORST_FRACTAL_DIMENSION_COLUMN),
)

BREAST_CANCER_FEATURE_FIELD_NAMES: tuple[str, ...] = tuple(
    feature.field_name for feature in BREAST_CANCER_FEATURES
)
BREAST_CANCER_FEATURE_COLUMN_NAMES: tuple[str, ...] = tuple(
    feature.column_name for feature in BREAST_CANCER_FEATURES
)


def get_breast_cancer_feature_columns() -> list[str]:
    return list(BREAST_CANCER_FEATURE_COLUMN_NAMES)


def require_breast_cancer_feature_columns(dataframe: pd.DataFrame) -> pd.DataFrame:
    missing_columns = [
        column for column in BREAST_CANCER_FEATURE_COLUMN_NAMES if column not in dataframe.columns
    ]

    if missing_columns:
        raise ValueError(
            "Missing required breast cancer feature columns: " + ", ".join(missing_columns)
        )

    return dataframe.loc[:, get_breast_cancer_feature_columns()]


def build_breast_cancer_feature_frame(
    records: Sequence[Mapping[str, float]],
) -> pd.DataFrame:
    if not records:
        return pd.DataFrame(columns=get_breast_cancer_feature_columns())

    dataframe = pd.DataFrame.from_records(records)
    return require_breast_cancer_feature_columns(dataframe)


BREAST_CANCER_CLASS_LABELS: Final[dict[int, str]] = {
    0: "malignant",
    1: "benign",
}
