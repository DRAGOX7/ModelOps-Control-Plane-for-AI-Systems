"""Transport schemas for a future generated RAG endpoint."""

from pydantic import BaseModel, Field


class RAGPredictionRequest(BaseModel):
    question: str = Field(min_length=1)
    top_k: int | None = Field(default=None, ge=1, le=5)


class RAGCitationResponse(BaseModel):
    document_id: str
    chunk_id: str | None = None


class RAGPredictionResponse(BaseModel):
    request_id: str
    answer: str
    citations: list[RAGCitationResponse]
    retrieved_documents: list[str]
    model_name: str
    model_alias: str
    model_uri: str
    prompt_id: str
    prompt_version: str
    retrieval_latency_ms: float
    generation_latency_ms: float
    total_latency_ms: float
    usage: dict[str, int]
    stop_reason: str
