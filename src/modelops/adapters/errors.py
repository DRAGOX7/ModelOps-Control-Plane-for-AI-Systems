class AdapterError(Exception):
    """Base exception for adapter contract and registry errors."""


class AdapterNotFoundError(AdapterError):
    """Raised when a requested adapter name is not registered."""


class AdapterAlreadyRegisteredError(AdapterError):
    """Raised when registering an adapter name that already exists."""


class AdapterConfigurationError(AdapterError):
    """Raised when adapter registration or construction is invalid."""
