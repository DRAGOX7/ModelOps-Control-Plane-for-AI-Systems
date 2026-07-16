"""Provider-neutral secret resolution for application settings."""

from __future__ import annotations

from dataclasses import dataclass

from modelops.security.secrets.environment import EnvironmentSecretSource
from modelops.security.secrets.errors import SecretConfigurationError
from modelops.security.secrets.files import FileSecretSource


@dataclass(frozen=True)
class SecretService:
    """Resolve a logical secret from file, explicit environment, or safe default."""

    environment: EnvironmentSecretSource = EnvironmentSecretSource()
    files: FileSecretSource = FileSecretSource()

    def resolve(
        self,
        logical_name: str,
        *,
        direct_env_name: str,
        file_env_name: str,
        file_path: str | None,
        direct_value: str | None,
        direct_explicit: bool,
        default: str | None = None,
        required: bool = False,
    ) -> str | None:
        if file_path and direct_explicit:
            raise SecretConfigurationError(
                f"{logical_name} has conflicting {file_env_name} and {direct_env_name} "
                "sources; configure only one"
            )
        if file_path:
            return self._validate(logical_name, self.files.read(file_path), required=True)
        if direct_value is not None:
            return self._validate(logical_name, direct_value, required=required)
        return self._validate(logical_name, default, required=required)

    @staticmethod
    def _validate(logical_name: str, value: str | None, *, required: bool) -> str | None:
        if value is None:
            if required:
                raise SecretConfigurationError(f"{logical_name} is missing")
            return None
        if not value.strip():
            raise SecretConfigurationError(f"{logical_name} is blank")
        return value.strip()
