"""Typed retrieval values and provider-neutral retriever contract."""

from modelops.retrieval.contracts.base import Retriever
from modelops.retrieval.contracts.types import (
    Citation,
    RetrievalQuery,
    RetrievalResult,
    RetrievedDocument,
)

__all__ = ["Citation", "Retriever", "RetrievalQuery", "RetrievalResult", "RetrievedDocument"]
