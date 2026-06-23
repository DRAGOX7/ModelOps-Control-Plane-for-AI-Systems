from modelops.domain.breast_cancer import (
    BREAST_CANCER_FEATURE_COLUMN_NAMES,
    BREAST_CANCER_FEATURE_FIELD_NAMES,
)
from modelops.serving.schemas import BreastCancerPredictionRequest


def test_breast_cancer_prediction_request_exports_feature_aliases() -> None:
    request = BreastCancerPredictionRequest(
        **{
            "mean radius": 10.0,
            "mean texture": 20.0,
            "mean perimeter": 70.0,
            "mean area": 300.0,
            "mean smoothness": 0.1,
            "mean compactness": 0.2,
            "mean concavity": 0.1,
            "mean concave points": 0.05,
            "mean symmetry": 0.18,
            "mean fractal dimension": 0.06,
            "radius error": 0.3,
            "texture error": 1.0,
            "perimeter error": 2.0,
            "area error": 20.0,
            "smoothness error": 0.005,
            "compactness error": 0.02,
            "concavity error": 0.03,
            "concave points error": 0.01,
            "symmetry error": 0.02,
            "fractal dimension error": 0.003,
            "worst radius": 12.0,
            "worst texture": 25.0,
            "worst perimeter": 80.0,
            "worst area": 400.0,
            "worst smoothness": 0.13,
            "worst compactness": 0.25,
            "worst concavity": 0.2,
            "worst concave points": 0.08,
            "worst symmetry": 0.3,
            "worst fractal dimension": 0.08,
        }
    )

    features = request.to_feature_dict()

    assert list(BreastCancerPredictionRequest.model_fields) == list(
        BREAST_CANCER_FEATURE_FIELD_NAMES
    )
    assert [field.alias for field in BreastCancerPredictionRequest.model_fields.values()] == list(
        BREAST_CANCER_FEATURE_COLUMN_NAMES
    )
    assert list(features) == list(BREAST_CANCER_FEATURE_COLUMN_NAMES)
    assert features["mean radius"] == 10.0
    assert features["worst fractal dimension"] == 0.08
    assert len(features) == 30
