from __future__ import annotations

from typing import Any

from modelops.reference_workloads.text_classification.adapter import TextClassificationPrediction
from modelops.reference_workloads.text_classification.contract import (
    DEFAULT_MAX_BATCH_SIZE,
    DEFAULT_MAX_CHARACTERS,
    TEXT_ADAPTER_NAME,
    TextAdapterInput,
)
from modelops.reference_workloads.text_classification.schemas import (
    TextBatchPredictionRequest,
    TextBatchPredictionResponse,
    TextPredictionRequest,
    TextPredictionResponse,
)
from modelops.serving.contracts import ServingCapability, ServingContract


class TextClassificationServingContract(
    ServingContract[
        TextPredictionRequest,
        TextBatchPredictionRequest,
        list[str],
        TextPredictionResponse,
        TextBatchPredictionResponse,
    ]
):
    def __init__(
        self,
        *,
        max_characters: int = DEFAULT_MAX_CHARACTERS,
        max_batch_size: int = DEFAULT_MAX_BATCH_SIZE,
    ) -> None:
        self.max_characters = max_characters
        self.max_batch_size = max_batch_size

    @property
    def contract_name(self) -> str:
        return TEXT_ADAPTER_NAME

    @property
    def supported_capabilities(self) -> tuple[ServingCapability, ...]:
        return (
            ServingCapability.SINGLE_PREDICTION,
            ServingCapability.JSON_BATCH_PREDICTION,
        )

    def single_request_to_adapter_input(self, request: TextPredictionRequest) -> list[str]:
        self._validate_text(request.text)
        return [request.text]

    def batch_request_to_adapter_input(self, request: TextBatchPredictionRequest) -> list[str]:
        self.require_capability(ServingCapability.JSON_BATCH_PREDICTION)
        if len(request.records) > self.max_batch_size:
            raise ValueError("Text batch exceeds the maximum batch size.")
        for record in request.records:
            self._validate_text(record.text)
        return [record.text for record in request.records]

    def file_content_to_batch_request(self, content: bytes) -> TextBatchPredictionRequest:
        raise NotImplementedError("File batch is not supported for text classification.")

    def serialize_single_response(self, **kwargs: Any) -> TextPredictionResponse:
        result = kwargs["prediction_result"]
        text_input = kwargs["text_input"]
        if not isinstance(result, TextClassificationPrediction) or not isinstance(
            text_input, TextAdapterInput
        ):
            raise TypeError("Invalid text prediction serialization inputs.")
        return TextPredictionResponse(
            request_id=str(kwargs["request_id"]),
            prediction=result.prediction,
            label=result.label,
            confidence=result.confidence,
            probabilities=result.probabilities,
            model_name=str(kwargs["model_name"]),
            model_alias=str(kwargs["model_alias"]),
            model_uri=str(kwargs["model_uri"]),
            input_length=text_input.character_count,
            token_count=text_input.token_count,
            truncated=text_input.truncated,
            unknown_token_count=text_input.unknown_token_count,
            tokenizer_version=text_input.tokenizer_version,
            latency_ms=float(kwargs["latency_ms"]),
        )

    def serialize_batch_response(self, **kwargs: Any) -> TextBatchPredictionResponse:
        responses = kwargs["responses"]
        if not isinstance(responses, list):
            raise TypeError("responses must be a list.")
        return TextBatchPredictionResponse(
            request_id=str(kwargs["request_id"]),
            predictions=responses,
            row_count=len(responses),
        )

    def _validate_text(self, text: str) -> None:
        if not text.strip():
            raise ValueError("Text input must not be empty or whitespace-only.")
        if len(text) > self.max_characters:
            raise ValueError("Text input exceeds the maximum character count.")
