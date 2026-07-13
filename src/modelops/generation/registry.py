"""Explicit registries for generation, prompt, and retrieval implementations."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Generic, TypeVar, cast

from modelops.generation.contracts.base import GenerationAdapter
from modelops.generation.contracts.prompt import PromptContract
from modelops.retrieval.contracts.base import Retriever

T = TypeVar("T")
Factory = Callable[..., T]


class ContractRegistryError(Exception):
    """Base registry error."""


class ContractAlreadyRegisteredError(ContractRegistryError):
    """Raised when a name is registered twice."""


class ContractNotFoundError(ContractRegistryError):
    """Raised when an unknown implementation is requested."""


class _ContractRegistry(Generic[T]):
    def __init__(self, expected_type: type[Any]) -> None:
        self._expected_type = expected_type
        self._factories: dict[str, Factory[T]] = {}

    def register(self, name: str, factory: Factory[T]) -> None:
        normalized = name.strip()
        if not normalized:
            raise ValueError("Registry names must not be empty.")
        if normalized in self._factories:
            raise ContractAlreadyRegisteredError(f"Contract '{normalized}' is already registered.")
        self._factories[normalized] = factory

    def create(self, name: str, *args: Any, **kwargs: Any) -> T:
        normalized = name.strip()
        try:
            factory = self._factories[normalized]
        except KeyError as exc:
            raise ContractNotFoundError(f"Unknown contract: '{normalized}'.") from exc
        value = factory(*args, **kwargs)
        if not isinstance(value, self._expected_type):
            raise TypeError(f"Factory for '{normalized}' returned an invalid contract type.")
        return cast(T, value)

    def available(self) -> tuple[str, ...]:
        return tuple(sorted(self._factories))


class GenerationAdapterRegistry(_ContractRegistry[GenerationAdapter]):
    def __init__(self) -> None:
        super().__init__(GenerationAdapter)


class PromptContractRegistry(_ContractRegistry[PromptContract]):
    def __init__(self) -> None:
        super().__init__(PromptContract)


class RetrieverRegistry(_ContractRegistry[Retriever]):
    def __init__(self) -> None:
        super().__init__(Retriever)
