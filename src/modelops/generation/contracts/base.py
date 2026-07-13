"""Provider-neutral generation adapter contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from typing import Any

from modelops.generation.contracts.errors import (
    GenerationCancelledError,
    UnsupportedGenerationCapabilityError,
)
from modelops.generation.contracts.types import (
    GenerationCapabilities,
    GenerationChunk,
    GenerationRequest,
    GenerationResult,
    GenerationUsage,
)


class GenerationAdapter(ABC):
    """Contract for a model/provider that can generate text."""

    @property
    @abstractmethod
    def adapter_name(self) -> str:
        """Return a stable provider-neutral adapter identifier."""

    @abstractmethod
    def load(self) -> None:
        """Initialize model/provider resources."""

    @abstractmethod
    def validate_request(self, request: GenerationRequest) -> GenerationRequest:
        """Validate and normalize a generation request."""

    @abstractmethod
    def generate(self, request: GenerationRequest) -> GenerationResult:
        """Generate one non-streaming result."""

    def stream(self, request: GenerationRequest) -> Iterator[GenerationChunk]:
        """Stream chunks when the implementation explicitly supports it."""

        if not self.capabilities().streaming:
            raise UnsupportedGenerationCapabilityError("streaming is not supported")
        raise NotImplementedError

    def cancel(self, request_id: str) -> None:
        """Cancel an active generation when supported."""

        if not self.capabilities().cancellation:
            raise GenerationCancelledError("generation cancellation is not supported")
        raise NotImplementedError

    @abstractmethod
    def capabilities(self) -> GenerationCapabilities:
        """Declare supported execution capabilities."""

    @abstractmethod
    def readiness_details(self) -> dict[str, Any]:
        """Return readiness details without exposing secrets or prompt text."""

    def estimate_usage(self, request: GenerationRequest) -> GenerationUsage | None:
        """Estimate token usage when the implementation can do so."""

        del request
        return None
