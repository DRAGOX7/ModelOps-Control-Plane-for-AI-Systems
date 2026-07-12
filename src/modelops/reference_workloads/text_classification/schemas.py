from __future__ import annotations

from pydantic import BaseModel, Field


class TextPredictionRequest(BaseModel):
    text: str = Field(min_length=1)


class TextBatchPredictionRequest(BaseModel):
    records: list[TextPredictionRequest] = Field(min_length=1)


class TextPredictionResponse(BaseModel):
    request_id: str
    prediction: int
    label: str
    confidence: float = Field(ge=0, le=1)
    probabilities: dict[str, float]
    model_name: str
    model_alias: str
    model_uri: str
    input_length: int
    token_count: int
    truncated: bool
    unknown_token_count: int
    tokenizer_version: str
    latency_ms: float = Field(ge=0)


class TextBatchPredictionResponse(BaseModel):
    request_id: str
    predictions: list[TextPredictionResponse]
    row_count: int
