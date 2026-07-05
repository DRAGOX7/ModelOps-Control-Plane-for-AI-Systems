"""Task-agnostic model adapter contracts and registry helpers."""

from modelops.adapters.base import ModelAdapter
from modelops.adapters.errors import (
    AdapterAlreadyRegisteredError,
    AdapterConfigurationError,
    AdapterError,
    AdapterNotFoundError,
)
from modelops.adapters.factory import AdapterRegistry

__all__ = [
    "AdapterAlreadyRegisteredError",
    "AdapterConfigurationError",
    "AdapterError",
    "AdapterNotFoundError",
    "AdapterRegistry",
    "ModelAdapter",
]
