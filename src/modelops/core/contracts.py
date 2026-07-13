"""Small task-agnostic values shared across platform contract packages."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Citation:
    """A reference to a retrieved document or chunk."""

    document_id: str
    chunk_id: str | None = None
    quote: str | None = None

    def __post_init__(self) -> None:
        if not self.document_id.strip():
            raise ValueError("Citation document_id must not be empty.")
