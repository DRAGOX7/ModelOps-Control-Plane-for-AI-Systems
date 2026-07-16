"""Exceptions raised while resolving application secrets."""

from __future__ import annotations


class SecretConfigurationError(ValueError):
    """Raised when a required secret source is invalid or ambiguous."""
