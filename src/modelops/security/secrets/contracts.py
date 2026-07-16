"""Contracts for provider-neutral secret sources."""

from __future__ import annotations

from typing import Protocol


class SecretSource(Protocol):
    """Read a secret value from a named source."""

    def read(self, name: str) -> str | None:
        """Return the secret value, or ``None`` when it is not configured."""
