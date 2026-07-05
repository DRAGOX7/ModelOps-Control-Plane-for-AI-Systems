import json
from pathlib import Path
from unittest.mock import patch

import pytest

from modelops.domain.breast_cancer import BREAST_CANCER_FEATURE_COLUMN_NAMES
from modelops.serving.adapters import clear_prediction_adapter_cache
from modelops.serving.batch_prediction import (
    get_required_feature_columns,
    list_batch_prediction_reports,
    load_batch_features_from_csv,
    predict_breast_cancer_batch,
    predict_breast_cancer_batch_csv,
    read_batch_prediction_report,
    write_batch_prediction_report,
)
from modelops.serving.schemas import BatchPredictionRequest

VALID_RECORD = {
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


class DummyBatchModel:
    def predict(self, features: object) -> list[int]:
        return [0, 1]


class DummyProbabilisticBatchModel:
    def predict(self, features: object) -> list[int]:
        return [0]

    def predict_proba(self, features: object) -> list[list[float]]:
        return [[0.91, 0.09]]


def test_write_batch_prediction_report_writes_json_file(tmp_path: Path) -> None:
    report = {
        "batch_id": "batch-1",
        "row_count": 2,
        "predictions": [],
    }

    output_path = write_batch_prediction_report(report, output_dir=tmp_path)

    assert output_path.exists()
    assert output_path.name == "batch-1.json"


def test_predict_breast_cancer_batch_returns_predictions() -> None:
    request = BatchPredictionRequest.model_validate({"records": [VALID_RECORD, VALID_RECORD]})
    clear_prediction_adapter_cache()

    with (
        patch(
            "modelops.serving.prediction.load_champion_model",
            return_value=DummyBatchModel(),
        ),
        patch(
            "modelops.serving.batch_prediction.write_batch_prediction_report",
            return_value=Path("reports/batch_predictions/batch.json"),
        ),
    ):
        response = predict_breast_cancer_batch(request)
    clear_prediction_adapter_cache()

    assert response.row_count == 2
    assert len(response.predictions) == 2
    assert response.predictions[0].prediction == 0
    assert response.predictions[0].prediction_label == "malignant"
    assert response.predictions[1].prediction == 1
    assert response.predictions[1].prediction_label == "benign"
    assert response.prediction_distribution == {"0": 1, "1": 1}


def test_get_required_feature_columns_returns_model_aliases() -> None:
    required_columns = get_required_feature_columns()

    assert required_columns == list(BREAST_CANCER_FEATURE_COLUMN_NAMES)
    assert "mean radius" in required_columns
    assert "worst fractal dimension" in required_columns
    assert len(required_columns) == 30


def test_load_batch_features_from_csv_reads_required_columns() -> None:
    columns = list(VALID_RECORD.keys())
    values = [str(VALID_RECORD[column]) for column in columns]

    csv_content = (",".join(columns) + "\n" + ",".join(values) + "\n").encode("utf-8")

    dataframe = load_batch_features_from_csv(csv_content)

    assert list(dataframe.columns) == columns
    assert len(dataframe) == 1


def test_load_batch_features_from_csv_ignores_extra_columns() -> None:
    columns = [*VALID_RECORD.keys(), "extra note"]
    values = [*(str(VALID_RECORD[column]) for column in VALID_RECORD), "ignored"]

    csv_content = (",".join(columns) + "\n" + ",".join(values) + "\n").encode("utf-8")

    dataframe = load_batch_features_from_csv(csv_content)

    assert list(dataframe.columns) == list(BREAST_CANCER_FEATURE_COLUMN_NAMES)
    assert "extra note" not in dataframe.columns


def test_load_batch_features_from_csv_rejects_missing_columns() -> None:
    csv_content = b"mean radius,mean texture\n17.99,10.38\n"

    with pytest.raises(ValueError, match="missing required feature columns"):
        load_batch_features_from_csv(csv_content)


def test_load_batch_features_from_csv_rejects_empty_file() -> None:
    with pytest.raises(ValueError, match="CSV file is empty"):
        load_batch_features_from_csv(b"")


def test_load_batch_features_from_csv_rejects_non_numeric_values() -> None:
    record = {**VALID_RECORD, "mean radius": "not-a-number"}
    columns = list(record)
    values = [str(record[column]) for column in columns]
    csv_content = (",".join(columns) + "\n" + ",".join(values) + "\n").encode("utf-8")

    with pytest.raises(ValueError, match="non-numeric values.*mean radius"):
        load_batch_features_from_csv(csv_content)


def test_predict_breast_cancer_batch_csv_report_contains_metadata() -> None:
    captured_report: dict[str, object] = {}
    clear_prediction_adapter_cache()

    def capture_report(report: dict[str, object]) -> Path:
        captured_report.update(report)
        return Path("reports/batch_predictions/batch.json")

    columns = list(VALID_RECORD)
    values = [str(VALID_RECORD[column]) for column in columns]
    csv_content = (",".join(columns) + "\n" + ",".join(values) + "\n").encode("utf-8")

    with (
        patch(
            "modelops.serving.prediction.load_champion_model",
            return_value=DummyProbabilisticBatchModel(),
        ),
        patch(
            "modelops.serving.batch_prediction.write_batch_prediction_report",
            side_effect=capture_report,
        ),
    ):
        response = predict_breast_cancer_batch_csv(csv_content)
    clear_prediction_adapter_cache()

    assert captured_report["batch_id"] == response.batch_id
    assert isinstance(captured_report["created_at"], str)
    assert captured_report["input_type"] == "csv_upload"
    assert captured_report["row_count"] == 1
    assert captured_report["model_name"] == "baseline-classifier"
    assert captured_report["model_alias"] == "champion"
    assert captured_report["model_uri"] == response.model_uri
    assert captured_report["prediction_distribution"] == {"0": 1}
    assert captured_report["report_path"] == ""

    predictions = captured_report["predictions"]
    assert isinstance(predictions, list)
    assert predictions == [
        {
            "row_index": 0,
            "prediction": 0,
            "prediction_label": "malignant",
            "probability_class_0": 0.91,
            "probability_class_1": 0.09,
        }
    ]


def test_list_batch_prediction_reports_returns_history(tmp_path: Path) -> None:
    report = {
        "batch_id": "batch-1",
        "model_name": "baseline-classifier",
        "model_alias": "champion",
        "model_uri": "models:/baseline-classifier@champion",
        "row_count": 2,
        "predictions": [
            {
                "row_index": 0,
                "prediction": 0,
                "prediction_label": "malignant",
                "probability_class_0": None,
                "probability_class_1": None,
            },
            {
                "row_index": 1,
                "prediction": 1,
                "prediction_label": "benign",
                "probability_class_0": None,
                "probability_class_1": None,
            },
        ],
        "prediction_distribution": {"0": 1, "1": 1},
        "latency_ms": 12.5,
    }

    write_batch_prediction_report(report, output_dir=tmp_path)

    history = list_batch_prediction_reports(report_dir=tmp_path)

    assert history.batch_count == 1
    assert history.batches[0].batch_id == "batch-1"
    assert history.batches[0].row_count == 2
    assert history.batches[0].prediction_distribution == {"0": 1, "1": 1}


def test_list_batch_prediction_reports_handles_legacy_report_without_report_path(
    tmp_path: Path,
) -> None:
    report = {
        "batch_id": "legacy-batch",
        "model_name": "baseline-classifier",
        "model_alias": "champion",
        "model_uri": "models:/baseline-classifier@champion",
        "row_count": 1,
        "predictions": [],
        "prediction_distribution": {"0": 1},
        "latency_ms": 10.0,
    }
    report_path = tmp_path / "legacy-batch.json"
    report_path.write_text(json.dumps(report), encoding="utf-8")

    history = list_batch_prediction_reports(report_dir=tmp_path)

    assert history.batch_count == 1
    assert history.batches[0].batch_id == "legacy-batch"
    assert history.batches[0].report_path == str(report_path)


def test_read_batch_prediction_report_returns_full_report(tmp_path: Path) -> None:
    report = {
        "batch_id": "batch-1",
        "model_name": "baseline-classifier",
        "model_alias": "champion",
        "model_uri": "models:/baseline-classifier@champion",
        "row_count": 1,
        "predictions": [
            {
                "row_index": 0,
                "prediction": 0,
                "prediction_label": "malignant",
                "probability_class_0": None,
                "probability_class_1": None,
            }
        ],
        "prediction_distribution": {"0": 1},
        "latency_ms": 10.0,
    }

    write_batch_prediction_report(report, output_dir=tmp_path)

    batch_report = read_batch_prediction_report("batch-1", report_dir=tmp_path)

    assert batch_report.batch_id == "batch-1"
    assert batch_report.row_count == 1
    assert batch_report.predictions[0].prediction_label == "malignant"


def test_read_batch_prediction_report_raises_for_missing_report(
    tmp_path: Path,
) -> None:
    with pytest.raises(FileNotFoundError, match="Batch prediction report not found"):
        read_batch_prediction_report("missing-batch", report_dir=tmp_path)
