"""Task-agnostic retrieval contracts for future RAG workloads."""

from modelops.retrieval.contracts.base import Retriever
from modelops.retrieval.contracts.types import (
    Citation,
    RetrievalQuery,
    RetrievalResult,
    RetrievedDocument,
)

__all__ = ["Citation", "Retriever", "RetrievalQuery", "RetrievalResult", "RetrievedDocument"]
