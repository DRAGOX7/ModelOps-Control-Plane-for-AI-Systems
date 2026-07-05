from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from io import BytesIO
from typing import Any

import pandas as pd

from modelops.serving.contracts import ServingCapability, ServingContract
from modelops.tasks.tabular_breast_cancer.adapter import TabularPredictionResult
from modelops.tasks.tabular_breast_cancer.contract import (
    get_breast_cancer_feature_columns,
    require_breast_cancer_feature_columns,
)
from modelops.tasks.tabular_breast_cancer.schemas import (
    BatchPredictionItem,
    BatchPredictionRequest,
    BatchPredictionResponse,
    BreastCancerPredictionRequest,
    PredictionResponse,
)


@dataclass(frozen=True)
class TabularBatchSerialization:
    response: BatchPredictionResponse
    report: dict[str, Any]


class TabularBreastCancerServingContract(
    ServingContract[
        BreastCancerPredictionRequest,
        BatchPredictionRequest,
        list[Mapping[str, float]],
        PredictionResponse,
        TabularBatchSerialization,
    ]
):
    """External API contract for the breast-cancer tabular workload."""

    @property
    def contract_name(self) -> str:
        return "tabular_breast_cancer"

    @property
    def supported_capabilities(self) -> tuple[ServingCapability, ...]:
        return (
            ServingCapability.SINGLE_PREDICTION,
            ServingCapability.JSON_BATCH_PREDICTION,
            ServingCapability.FILE_BATCH_PREDICTION,
        )

    def single_request_to_adapter_input(
        self,
        request: BreastCancerPredictionRequest,
    ) -> list[Mapping[str, float]]:
        self.require_capability(ServingCapability.SINGLE_PREDICTION)
        return [request.to_feature_dict()]

    def batch_request_to_adapter_input(
        self,
        request: BatchPredictionRequest,
    ) -> list[Mapping[str, float]]:
        self.require_capability(ServingCapability.JSON_BATCH_PREDICTION)
        return [record.to_feature_dict() for record in request.records]

    def file_content_to_batch_request(self, content: bytes) -> BatchPredictionRequest:
        self.require_capability(ServingCapability.FILE_BATCH_PREDICTION)
        features = self.load_batch_features_from_csv(content)
        records = features.to_dict(orient="records")
        return BatchPredictionRequest.model_validate({"records": records})

    def load_batch_features_from_csv(self, csv_content: bytes) -> pd.DataFrame:
        if not csv_content:
            raise ValueError("CSV file is empty.")

        try:
            dataframe = pd.read_csv(BytesIO(csv_content))
        except (pd.errors.ParserError, UnicodeDecodeError, ValueError) as exc:
            raise ValueError("Unable to parse CSV file.") from exc

        try:
            features = require_breast_cancer_feature_columns(dataframe)
        except ValueError as exc:
            raise ValueError(
                str(exc).replace(
                    "Missing required breast cancer feature columns",
                    "CSV file is missing required feature columns",
                )
            ) from exc

        if dataframe.empty:
            raise ValueError("CSV file is empty.")

        numeric_features = features.apply(pd.to_numeric, errors="coerce")
        invalid_columns = [
            column
            for column in get_breast_cancer_feature_columns()
            if numeric_features[column].isna().any()
        ]

        if invalid_columns:
            raise ValueError(
                "CSV file contains non-numeric values in required feature columns: "
                + ", ".join(invalid_columns)
            )

        return numeric_features

    def serialize_single_response(self, **kwargs: Any) -> PredictionResponse:
        prediction_result = _prediction_result(kwargs["prediction_result"])
        return PredictionResponse(
            request_id=kwargs["request_id"],
            model_name=kwargs["model_name"],
            model_alias=kwargs["model_alias"],
            model_uri=kwargs["model_uri"],
            prediction=prediction_result.prediction,
            prediction_label=prediction_result.prediction_label,
            probability_class_0=prediction_result.probability_class_0,
            probability_class_1=prediction_result.probability_class_1,
            latency_ms=kwargs["latency_ms"],
        )

    def serialize_batch_response(self, **kwargs: Any) -> TabularBatchSerialization:
        prediction_items = _prediction_items(kwargs["prediction_results"])
        prediction_distribution = {
            str(prediction): count
            for prediction, count in Counter(item.prediction for item in prediction_items).items()
        }

        response = BatchPredictionResponse(
            batch_id=kwargs["batch_id"],
            model_name=kwargs["model_name"],
            model_alias=kwargs["model_alias"],
            model_uri=kwargs["model_uri"],
            row_count=len(prediction_items),
            predictions=prediction_items,
            prediction_distribution=prediction_distribution,
            latency_ms=kwargs["latency_ms"],
            report_path=kwargs.get("report_path", ""),
        )
        report: dict[str, Any] = {
            "batch_id": response.batch_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "input_type": kwargs["input_type"],
            "model_name": response.model_name,
            "model_alias": response.model_alias,
            "model_uri": response.model_uri,
            "row_count": response.row_count,
            "predictions": [prediction_item.model_dump() for prediction_item in prediction_items],
            "prediction_distribution": prediction_distribution,
            "latency_ms": response.latency_ms,
            "report_path": response.report_path,
        }

        return TabularBatchSerialization(response=response, report=report)


def _prediction_result(value: Any) -> TabularPredictionResult:
    if not isinstance(value, TabularPredictionResult):
        raise TypeError("prediction_result must be a TabularPredictionResult.")
    return value


def _prediction_items(
    prediction_results: Sequence[TabularPredictionResult],
) -> list[BatchPredictionItem]:
    return [
        BatchPredictionItem(
            row_index=row_index,
            prediction=prediction_result.prediction,
            prediction_label=prediction_result.prediction_label,
            probability_class_0=prediction_result.probability_class_0,
            probability_class_1=prediction_result.probability_class_1,
        )
        for row_index, prediction_result in enumerate(prediction_results)
    ]
