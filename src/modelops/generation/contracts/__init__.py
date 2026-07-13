"""Typed, provider-neutral generation contracts."""

from modelops.generation.contracts.base import GenerationAdapter
from modelops.generation.contracts.errors import (
    CitationValidationError,
    GenerationCancelledError,
    GenerationError,
    GenerationTimeoutError,
    GenerationValidationError,
    InsufficientRetrievalContextError,
    PromptContractError,
    RetrievalError,
    UnsupportedGenerationCapabilityError,
)
from modelops.generation.contracts.prompt import PromptContract
from modelops.generation.contracts.rag import RAGPipeline, RAGRequest
from modelops.generation.contracts.types import (
    Citation,
    GenerationCapabilities,
    GenerationChunk,
    GenerationMessage,
    GenerationMetadata,
    GenerationRequest,
    GenerationResult,
    GenerationRole,
    GenerationStopReason,
    GenerationUsage,
)

__all__ = [
    "Citation",
    "CitationValidationError",
    "GenerationAdapter",
    "GenerationCancelledError",
    "GenerationCapabilities",
    "GenerationChunk",
    "GenerationError",
    "GenerationMessage",
    "GenerationMetadata",
    "GenerationRequest",
    "GenerationResult",
    "GenerationRole",
    "GenerationStopReason",
    "GenerationTimeoutError",
    "GenerationUsage",
    "GenerationValidationError",
    "InsufficientRetrievalContextError",
    "PromptContract",
    "PromptContractError",
    "RAGPipeline",
    "RAGRequest",
    "RetrievalError",
    "UnsupportedGenerationCapabilityError",
]
