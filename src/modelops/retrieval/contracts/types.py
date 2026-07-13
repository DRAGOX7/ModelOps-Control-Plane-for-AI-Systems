"""Immutable retrieval domain values."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from modelops.core.contracts import Citation
from modelops.generation.contracts.errors import RetrievalError

__all__ = ["Citation", "RetrievalQuery", "RetrievalResult", "RetrievedDocument"]


@dataclass(frozen=True)
class RetrievalQuery:
    text: str
    top_k: int = 5
    filters: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.text.strip():
            raise RetrievalError("Retrieval query text must not be empty.")
        if not 1 <= self.top_k <= 100:
            raise RetrievalError("top_k must be between 1 and 100.")
        object.__setattr__(self, "filters", MappingProxyType(dict(self.filters)))


@dataclass(frozen=True)
class RetrievedDocument:
    document_id: str
    chunk_id: str
    text: str
    score: float
    rank: int
    source_uri: str | None = None
    metadata: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.document_id.strip() or not self.chunk_id.strip():
            raise RetrievalError("Retrieved document and chunk IDs must not be empty.")
        if self.rank <= 0:
            raise RetrievalError("Retrieved document rank must be positive.")
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))


@dataclass(frozen=True)
class RetrievalResult:
    query: RetrievalQuery
    documents: tuple[RetrievedDocument, ...]
    latency_ms: float | None = None

    def __post_init__(self) -> None:
        if self.latency_ms is not None and self.latency_ms < 0:
            raise RetrievalError("Retrieval latency must be non-negative.")
        ranks = [document.rank for document in self.documents]
        if ranks != sorted(ranks):
            raise RetrievalError("Retrieved documents must preserve ascending rank order.")
