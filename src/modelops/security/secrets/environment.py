"""Environment-backed secret source."""

from __future__ import annotations

import os


class EnvironmentSecretSource:
    """Read exact environment variable names without scanning the environment."""

    def read(self, name: str) -> str | None:
        return os.environ.get(name)
