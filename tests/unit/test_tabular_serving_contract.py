from __future__ import annotations

import pytest

from modelops.serving.contracts import ServingCapability
from modelops.serving.schemas import (
    BatchPredictionRequest as LegacyBatchPredictionRequest,
)
from modelops.serving.schemas import (
    BreastCancerPredictionRequest as LegacyBreastCancerPredictionRequest,
)
from modelops.tasks.tabular_breast_cancer.adapter import TabularPredictionResult
from modelops.tasks.tabular_breast_cancer.api_contract import (
    TabularBreastCancerServingContract,
)
from modelops.tasks.tabular_breast_cancer.contract import (
    BREAST_CANCER_CLASS_LABELS,
    BREAST_CANCER_FEATURE_COLUMN_NAMES,
)
from modelops.tasks.tabular_breast_cancer.schemas import (
    BatchPredictionRequest,
    BreastCancerPredictionRequest,
)

VALID_FEATURES: dict[str, float] = {
    "mean radius": 17.99,
    "mean texture": 10.38,
    "mean perimeter": 122.8,
    "mean area": 1001.0,
    "mean smoothness": 0.1184,
    "mean compactness": 0.2776,
    "mean concavity": 0.3001,
    "mean concave points": 0.1471,
    "mean symmetry": 0.2419,
    "mean fractal dimension": 0.07871,
    "radius error": 1.095,
    "texture error": 0.9053,
    "perimeter error": 8.589,
    "area error": 153.4,
    "smoothness error": 0.006399,
    "compactness error": 0.04904,
    "concavity error": 0.05373,
    "concave points error": 0.01587,
    "symmetry error": 0.03003,
    "fractal dimension error": 0.006193,
    "worst radius": 25.38,
    "worst texture": 17.33,
    "worst perimeter": 184.6,
    "worst area": 2019.0,
    "worst smoothness": 0.1622,
    "worst compactness": 0.6656,
    "worst concavity": 0.7119,
    "worst concave points": 0.2654,
    "worst symmetry": 0.4601,
    "worst fractal dimension": 0.1189,
}


def test_legacy_schema_imports_reexport_task_schemas() -> None:
    assert LegacyBreastCancerPredictionRequest is BreastCancerPredictionRequest
    assert LegacyBatchPredictionRequest is BatchPredictionRequest


def test_contract_capabilities_are_deterministic() -> None:
    contract = TabularBreastCancerServingContract()

    assert contract.contract_name == "tabular_breast_cancer"
    assert contract.supported_capabilities == (
        ServingCapability.SINGLE_PREDICTION,
        ServingCapability.JSON_BATCH_PREDICTION,
        ServingCapability.FILE_BATCH_PREDICTION,
    )


def test_single_request_conversion_preserves_feature_order() -> None:
    contract = TabularBreastCancerServingContract()
    request = BreastCancerPredictionRequest.model_validate(VALID_FEATURES)

    adapter_input = contract.single_request_to_adapter_input(request)

    assert len(adapter_input) == 1
    assert list(adapter_input[0]) == list(BREAST_CANCER_FEATURE_COLUMN_NAMES)


def test_json_batch_conversion_preserves_row_order() -> None:
    contract = TabularBreastCancerServingContract()
    second_record = {**VALID_FEATURES, "mean radius": 13.37}
    request = BatchPredictionRequest.model_validate(
        {"records": [VALID_FEATURES, second_record]},
    )

    adapter_input = contract.batch_request_to_adapter_input(request)

    assert [row["mean radius"] for row in adapter_input] == [17.99, 13.37]


def test_csv_conversion_preserves_current_validation_behavior() -> None:
    contract = TabularBreastCancerServingContract()
    columns = list(VALID_FEATURES)
    values = [str(VALID_FEATURES[column]) for column in columns]
    csv_content = (",".join(columns) + "\n" + ",".join(values) + "\n").encode("utf-8")

    request = contract.file_content_to_batch_request(csv_content)

    assert isinstance(request, BatchPredictionRequest)
    assert len(request.records) == 1

    missing_column_csv = (",".join(columns[1:]) + "\n" + ",".join(values[1:]) + "\n").encode(
        "utf-8"
    )
    with pytest.raises(ValueError, match="CSV file is missing required feature columns"):
        contract.file_content_to_batch_request(missing_column_csv)

    with pytest.raises(ValueError, match="CSV file is empty"):
        contract.file_content_to_batch_request(b"")

    invalid_values = values.copy()
    invalid_values[0] = "not-a-number"
    invalid_csv = (",".join(columns) + "\n" + ",".join(invalid_values) + "\n").encode("utf-8")
    with pytest.raises(ValueError, match="non-numeric values"):
        contract.file_content_to_batch_request(invalid_csv)


def test_single_response_serialization_preserves_contract() -> None:
    contract = TabularBreastCancerServingContract()
    response = contract.serialize_single_response(
        request_id="request-1",
        model_name="baseline-classifier",
        model_alias="champion",
        model_uri="models:/baseline-classifier@champion",
        prediction_result=TabularPredictionResult(
            prediction=0,
            prediction_label=BREAST_CANCER_CLASS_LABELS[0],
            probability_class_0=0.9843,
            probability_class_1=0.0157,
        ),
        latency_ms=12.5,
    )

    assert response.model_dump() == {
        "request_id": "request-1",
        "model_name": "baseline-classifier",
        "model_alias": "champion",
        "model_uri": "models:/baseline-classifier@champion",
        "prediction": 0,
        "prediction_label": "malignant",
        "probability_class_0": 0.9843,
        "probability_class_1": 0.0157,
        "latency_ms": 12.5,
    }


def test_batch_response_and_report_serialization_preserve_contract() -> None:
    contract = TabularBreastCancerServingContract()
    serialization = contract.serialize_batch_response(
        batch_id="batch-1",
        input_type="csv_upload",
        model_name="baseline-classifier",
        model_alias="champion",
        model_uri="models:/baseline-classifier@champion",
        prediction_results=[
            TabularPredictionResult(0, "malignant", 0.9843, 0.0157),
            TabularPredictionResult(1, "benign", 0.1234, 0.8766),
        ],
        latency_ms=20.0,
    )

    assert serialization.response.row_count == 2
    assert serialization.response.prediction_distribution == {"0": 1, "1": 1}
    assert serialization.response.report_path == ""
    assert serialization.report["input_type"] == "csv_upload"
    assert serialization.report["row_count"] == 2
    assert serialization.report["prediction_distribution"] == {"0": 1, "1": 1}
    assert serialization.report["report_path"] == ""
    assert [prediction["prediction"] for prediction in serialization.report["predictions"]] == [
        0,
        1,
    ]
