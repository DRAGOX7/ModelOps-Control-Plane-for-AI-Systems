"""Explicit file-backed secret source with conservative file checks."""

from __future__ import annotations

import os
from pathlib import Path

from modelops.security.secrets.errors import SecretConfigurationError


class FileSecretSource:
    """Read one explicitly configured secret file at a time.

    On POSIX systems, group/world-readable permission bits are rejected. Windows
    ACLs are not inspected here; deployment validation must enforce equivalent
    ACLs on that platform.
    """

    def read(self, path_value: str) -> str:
        path = Path(path_value).expanduser()
        if path.is_symlink():
            raise SecretConfigurationError(
                f"secret file {path} is invalid: symlinks are not allowed"
            )
        if not path.is_file():
            raise SecretConfigurationError(f"secret file {path} is missing or not a regular file")
        if os.name != "nt" and path.stat().st_mode & 0o077:
            raise SecretConfigurationError(
                f"secret file {path} has invalid permissions; group/world access is not allowed"
            )
        try:
            value = path.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeError) as exc:
            raise SecretConfigurationError(
                f"secret file {path} could not be read: {type(exc).__name__}"
            ) from exc
        if not value:
            raise SecretConfigurationError(f"secret file {path} is blank")
        return value
