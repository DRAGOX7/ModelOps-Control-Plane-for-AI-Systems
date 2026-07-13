"""Typed failures for generation and retrieval orchestration."""


class GenerationError(Exception):
    """Base error for generation contract failures."""


class UnsupportedGenerationCapabilityError(GenerationError):
    """Raised when an adapter cannot perform a requested operation."""


class GenerationValidationError(GenerationError):
    """Raised when a generation request or result is invalid."""


class GenerationTimeoutError(GenerationError):
    """Raised when generation exceeds its allowed time."""


class GenerationCancelledError(GenerationError):
    """Raised when generation is cancelled or cancellation is unsupported."""


class PromptContractError(GenerationError):
    """Raised when prompt variables or rendering are invalid."""


class RetrievalError(GenerationError):
    """Base error for retrieval failures."""


class InsufficientRetrievalContextError(RetrievalError):
    """Raised when retrieval cannot provide the required grounding context."""


class CitationValidationError(GenerationError):
    """Raised when generated citations do not reference retrieved documents."""
