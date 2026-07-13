"""Serving boundary for generated RAG applications."""

from __future__ import annotations

from uuid import uuid4

from modelops.generation.contracts import GenerationRequest, RAGRequest
from modelops.reference_workloads.rag.contract import RAG_DEFAULT_TOP_K, RAG_MAX_TOP_K
from modelops.reference_workloads.rag.schemas import RAGPredictionRequest


class DeterministicRAGServingContract:
    contract_name = "deterministic_rag"

    def __init__(
        self,
        *,
        default_top_k: int = RAG_DEFAULT_TOP_K,
        max_top_k: int = RAG_MAX_TOP_K,
    ) -> None:
        self.default_top_k = default_top_k
        self.max_top_k = max_top_k

    def to_pipeline_request(self, request: RAGPredictionRequest) -> RAGRequest:
        question = request.question
        if not question.strip():
            raise ValueError("question must not be empty or whitespace-only.")
        top_k = request.top_k or self.default_top_k
        if top_k > self.max_top_k:
            raise ValueError("top_k exceeds the configured maximum.")
        request_id = str(uuid4())
        return RAGRequest(
            query=question,
            top_k=top_k,
            generation_request=GenerationRequest(
                model_identifier="deterministic-rag",
                prompt=question,
                metadata={"request_id": request_id, "trace_id": request_id},
            ),
        )
