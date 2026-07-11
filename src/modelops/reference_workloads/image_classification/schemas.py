from __future__ import annotations

from pydantic import BaseModel, Field


class ImagePredictionRequest(BaseModel):
    content: bytes
    content_type: str
    filename: str | None = None


class ImagePredictionResponse(BaseModel):
    request_id: str
    prediction: int
    prediction_label: str
    probabilities: dict[str, float]
    top_k: list[dict[str, int | float | str]] | None = None
    model_name: str
    model_alias: str
    model_uri: str
    image_width: int
    image_height: int
    image_mode: str
    latency_ms: float = Field(ge=0)
