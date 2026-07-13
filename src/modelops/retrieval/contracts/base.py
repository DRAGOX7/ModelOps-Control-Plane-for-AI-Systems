"""Provider-neutral retriever contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from modelops.retrieval.contracts.types import RetrievalQuery, RetrievalResult


class Retriever(ABC):
    """Contract for a ranked document retriever."""

    @property
    @abstractmethod
    def retriever_name(self) -> str:
        """Return a stable retriever identifier."""

    @abstractmethod
    def validate_query(self, query: RetrievalQuery) -> RetrievalQuery:
        """Validate and normalize a retrieval query."""

    @abstractmethod
    def retrieve(self, query: RetrievalQuery) -> RetrievalResult:
        """Return ranked documents without changing their order."""

    @abstractmethod
    def readiness_details(self) -> dict[str, Any]:
        """Return readiness details without exposing private corpus content."""
