import pandas as pd
import pytest

from modelops.domain.breast_cancer import (
    BREAST_CANCER_FEATURE_COLUMN_NAMES,
    BREAST_CANCER_FEATURE_FIELD_NAMES,
    build_breast_cancer_feature_frame,
    get_breast_cancer_feature_columns,
    require_breast_cancer_feature_columns,
)


def test_breast_cancer_feature_order_is_stable() -> None:
    assert get_breast_cancer_feature_columns() == [
        "mean radius",
        "mean texture",
        "mean perimeter",
        "mean area",
        "mean smoothness",
        "mean compactness",
        "mean concavity",
        "mean concave points",
        "mean symmetry",
        "mean fractal dimension",
        "radius error",
        "texture error",
        "perimeter error",
        "area error",
        "smoothness error",
        "compactness error",
        "concavity error",
        "concave points error",
        "symmetry error",
        "fractal dimension error",
        "worst radius",
        "worst texture",
        "worst perimeter",
        "worst area",
        "worst smoothness",
        "worst compactness",
        "worst concavity",
        "worst concave points",
        "worst symmetry",
        "worst fractal dimension",
    ]
    assert BREAST_CANCER_FEATURE_FIELD_NAMES == (
        "mean_radius",
        "mean_texture",
        "mean_perimeter",
        "mean_area",
        "mean_smoothness",
        "mean_compactness",
        "mean_concavity",
        "mean_concave_points",
        "mean_symmetry",
        "mean_fractal_dimension",
        "radius_error",
        "texture_error",
        "perimeter_error",
        "area_error",
        "smoothness_error",
        "compactness_error",
        "concavity_error",
        "concave_points_error",
        "symmetry_error",
        "fractal_dimension_error",
        "worst_radius",
        "worst_texture",
        "worst_perimeter",
        "worst_area",
        "worst_smoothness",
        "worst_compactness",
        "worst_concavity",
        "worst_concave_points",
        "worst_symmetry",
        "worst_fractal_dimension",
    )


def test_build_breast_cancer_feature_frame_uses_canonical_order() -> None:
    record = {
        column: float(index)
        for index, column in enumerate(reversed(BREAST_CANCER_FEATURE_COLUMN_NAMES))
    }

    dataframe = build_breast_cancer_feature_frame([record])

    assert list(dataframe.columns) == list(BREAST_CANCER_FEATURE_COLUMN_NAMES)
    assert dataframe.shape == (1, 30)


def test_require_breast_cancer_feature_columns_rejects_missing_columns() -> None:
    dataframe = pd.DataFrame({"mean radius": [17.99]})

    with pytest.raises(ValueError, match="Missing required breast cancer feature columns"):
        require_breast_cancer_feature_columns(dataframe)
