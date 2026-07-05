from __future__ import annotations

from collections.abc import Callable
from typing import Any

from modelops.adapters.base import ModelAdapter
from modelops.adapters.errors import (
    AdapterAlreadyRegisteredError,
    AdapterConfigurationError,
    AdapterNotFoundError,
)

AdapterFactory = Callable[..., ModelAdapter[Any, Any, Any, Any, Any]]


class AdapterRegistry:
    """Explicit registry for task-specific model adapter factories."""

    def __init__(self) -> None:
        self._factories: dict[str, AdapterFactory] = {}

    def register(
        self,
        name: str,
        factory: AdapterFactory,
        *,
        replace: bool = False,
    ) -> None:
        """Register an adapter factory under a stable name.

        The registry accepts only explicit callables. It never imports modules
        from strings or executes dynamically resolved code.
        """

        normalized_name = self._validate_name(name)
        if not callable(factory):
            raise AdapterConfigurationError(
                f"Adapter factory for '{normalized_name}' must be callable."
            )
        if normalized_name in self._factories and not replace:
            raise AdapterAlreadyRegisteredError(
                f"Adapter '{normalized_name}' is already registered."
            )

        self._factories[normalized_name] = factory

    def create(
        self,
        name: str,
        *args: Any,
        **kwargs: Any,
    ) -> ModelAdapter[Any, Any, Any, Any, Any]:
        """Create a new adapter instance from a registered factory."""

        normalized_name = self._validate_name(name)
        try:
            factory = self._factories[normalized_name]
        except KeyError as exc:
            raise AdapterNotFoundError(f"unknown adapter: '{normalized_name}'") from exc

        adapter = factory(*args, **kwargs)
        if not isinstance(adapter, ModelAdapter):
            raise AdapterConfigurationError(
                f"Adapter factory for '{normalized_name}' did not return a ModelAdapter."
            )
        return adapter

    def available_adapters(self) -> tuple[str, ...]:
        """Return registered adapter names in deterministic order."""

        return tuple(sorted(self._factories))

    @staticmethod
    def _validate_name(name: str) -> str:
        normalized_name = name.strip()
        if not normalized_name:
            raise AdapterConfigurationError("Adapter name must be a non-empty string.")
        return normalized_name
