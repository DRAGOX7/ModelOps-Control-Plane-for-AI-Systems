"""Transport-neutral retrieval-augmented generation orchestration."""

from __future__ import annotations

from dataclasses import dataclass, replace
from time import perf_counter

from modelops.generation.contracts.base import GenerationAdapter
from modelops.generation.contracts.errors import (
    CitationValidationError,
    InsufficientRetrievalContextError,
)
from modelops.generation.contracts.prompt import PromptContract
from modelops.generation.contracts.types import GenerationRequest, GenerationResult
from modelops.retrieval.contracts.base import Retriever
from modelops.retrieval.contracts.types import RetrievalQuery


@dataclass(frozen=True)
class RAGRequest:
    query: str
    generation_request: GenerationRequest
    top_k: int = 3
    filters: dict[str, str] | None = None

    def __post_init__(self) -> None:
        if not self.query.strip():
            raise ValueError("RAG query must not be empty.")
        if self.top_k <= 0:
            raise ValueError("RAG top_k must be greater than zero.")


class RAGPipeline:
    """Coordinate retrieval, prompt construction, generation, and citation checks."""

    def __init__(
        self,
        *,
        prompt_contract: PromptContract,
        retriever: Retriever,
        generation_adapter: GenerationAdapter,
        minimum_documents: int = 1,
    ) -> None:
        if minimum_documents <= 0:
            raise ValueError("minimum_documents must be greater than zero.")
        self.prompt_contract = prompt_contract
        self.retriever = retriever
        self.generation_adapter = generation_adapter
        self.minimum_documents = minimum_documents

    def generate(self, request: RAGRequest) -> GenerationResult:
        started = perf_counter()
        query = RetrievalQuery(
            text=request.query,
            top_k=request.top_k,
            filters=request.filters or {},
        )
        retrieval = self.retriever.retrieve(self.retriever.validate_query(query))
        if len(retrieval.documents) < self.minimum_documents:
            raise InsufficientRetrievalContextError(
                f"Expected at least {self.minimum_documents} retrieved document(s)."
            )
        variables = {"query": request.query}
        self.prompt_contract.validate_variables(variables)
        messages = self.prompt_contract.build_messages(variables, retrieval.documents)
        generation_request = replace(
            request.generation_request,
            messages=messages,
            prompt=None,
            metadata={
                **dict(request.generation_request.metadata),
                "prompt_id": self.prompt_contract.prompt_id,
                "prompt_version": self.prompt_contract.prompt_version,
            },
        )
        result = self.generation_adapter.generate(
            self.generation_adapter.validate_request(generation_request)
        )
        valid_documents = {document.document_id for document in retrieval.documents}
        invalid = [
            citation.document_id
            for citation in result.citations
            if citation.document_id not in valid_documents
        ]
        if invalid:
            raise CitationValidationError(
                f"Citations reference documents not returned by retrieval: {invalid}."
            )
        if result.latency_ms is not None:
            return result
        return replace(result, latency_ms=(perf_counter() - started) * 1000.0)
