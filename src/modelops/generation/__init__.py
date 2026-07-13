"""Task-agnostic contracts for future text generation and RAG workloads."""

from modelops.generation.registry import (
    ContractAlreadyRegisteredError,
    ContractNotFoundError,
    GenerationAdapterRegistry,
    PromptContractRegistry,
    RetrieverRegistry,
)

__all__ = [
    "ContractAlreadyRegisteredError",
    "ContractNotFoundError",
    "GenerationAdapterRegistry",
    "PromptContractRegistry",
    "RetrieverRegistry",
]
