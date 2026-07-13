"""Deterministic keyword-overlap retriever for the reference corpus."""

from __future__ import annotations

import re
from collections.abc import Sequence
from time import perf_counter
from typing import Any

from modelops.reference_workloads.rag.fixture_corpus import FIXTURE_CORPUS
from modelops.retrieval.contracts import (
    RetrievalQuery,
    RetrievalResult,
    RetrievedDocument,
    Retriever,
)

_WORD_RE = re.compile(r"[a-z0-9]+")


class InMemoryKeywordRetriever(Retriever):
    """Rank fixed documents by normalized keyword overlap with stable tie-breaking."""

    def __init__(self, documents: Sequence[RetrievedDocument] = FIXTURE_CORPUS) -> None:
        if not documents:
            raise ValueError("RAG corpus must contain at least one document.")
        self.documents = tuple(documents)

    @property
    def retriever_name(self) -> str:
        return "in_memory_keyword"

    def validate_query(self, query: RetrievalQuery) -> RetrievalQuery:
        if query.top_k > len(self.documents):
            return RetrievalQuery(text=query.text, top_k=len(self.documents), filters=query.filters)
        return query

    def retrieve(self, query: RetrievalQuery) -> RetrievalResult:
        started = perf_counter()
        query = self.validate_query(query)
        query_terms = _terms(query.text)
        ranked: list[tuple[float, int, RetrievedDocument]] = []
        for position, document in enumerate(self.documents):
            if any(
                key not in document.metadata or document.metadata[key] != value
                for key, value in query.filters.items()
            ):
                continue
            document_terms = _terms(document.text)
            overlap = len(query_terms & document_terms)
            if overlap:
                ranked.append((overlap / max(len(query_terms), 1), position, document))
        ranked.sort(key=lambda item: (-item[0], item[1]))
        documents = tuple(
            RetrievedDocument(
                document_id=document.document_id,
                chunk_id=document.chunk_id,
                text=document.text,
                score=score,
                rank=index,
                source_uri=document.source_uri,
                metadata=document.metadata,
            )
            for index, (score, _, document) in enumerate(ranked[: query.top_k], start=1)
        )
        return RetrievalResult(
            query=query,
            documents=documents,
            latency_ms=(perf_counter() - started) * 1000.0,
        )

    def readiness_details(self) -> dict[str, Any]:
        return {
            "ready": bool(self.documents),
            "retriever": self.retriever_name,
            "document_count": len(self.documents),
            "external_dependency": False,
        }


def _terms(value: str) -> set[str]:
    terms = set(_WORD_RE.findall(value.lower()))
    normalized = set(terms)
    normalized.update(term[:-1] for term in terms if term.endswith("s") and len(term) > 3)
    return normalized
