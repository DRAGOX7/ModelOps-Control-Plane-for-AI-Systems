from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from mlflow import MlflowClient

from modelops.serving.model_loader import configure_mlflow_serving_environment


class ModelVersionNotFoundError(ValueError):
    def __init__(self, model_name: str, version: str) -> None:
        super().__init__(f"Model version not found: {model_name} version {version}")
        self.model_name = model_name
        self.version = version


@dataclass(frozen=True)
class RegistryModelVersion:
    version: str
    creation_timestamp: int | None
    last_updated_timestamp: int | None
    current_stage: str | None
    aliases: list[str]
    run_id: str | None
    status: str | None
    is_champion: bool


@dataclass(frozen=True)
class ModelRollbackResult:
    previous_champion_version: str | None
    current_champion_version: str


def _optional_attr(model_version: Any, name: str) -> Any:
    return getattr(model_version, name, None)


def _version_aliases(model_version: Any) -> list[str]:
    aliases = _optional_attr(model_version, "aliases")
    if aliases is None:
        return []
    return [str(alias) for alias in aliases]


def _current_alias_version(client: MlflowClient, model_name: str, alias: str) -> str | None:
    try:
        model_version = client.get_model_version_by_alias(name=model_name, alias=alias)
    except Exception:
        return None
    return str(model_version.version)


def list_registered_model_versions(
    model_name: str,
    champion_alias: str,
) -> list[RegistryModelVersion]:
    configure_mlflow_serving_environment()
    client = MlflowClient()
    current_champion_version = _current_alias_version(client, model_name, champion_alias)

    versions = client.search_model_versions(f"name = '{model_name}'")
    sorted_versions = sorted(versions, key=lambda version: int(str(version.version)))

    return [
        RegistryModelVersion(
            version=str(version.version),
            creation_timestamp=_optional_attr(version, "creation_timestamp"),
            last_updated_timestamp=_optional_attr(version, "last_updated_timestamp"),
            current_stage=_optional_attr(version, "current_stage"),
            aliases=_version_aliases(version),
            run_id=_optional_attr(version, "run_id"),
            status=_optional_attr(version, "status"),
            is_champion=str(version.version) == current_champion_version
            or champion_alias in _version_aliases(version),
        )
        for version in sorted_versions
    ]


def rollback_registered_model_alias(
    model_name: str,
    alias: str,
    target_version: str,
) -> ModelRollbackResult:
    configure_mlflow_serving_environment()
    client = MlflowClient()
    versions = client.search_model_versions(f"name = '{model_name}'")
    available_versions = {str(version.version) for version in versions}

    if target_version not in available_versions:
        raise ModelVersionNotFoundError(model_name=model_name, version=target_version)

    previous_champion_version = _current_alias_version(client, model_name, alias)
    client.set_registered_model_alias(
        name=model_name,
        alias=alias,
        version=target_version,
    )

    return ModelRollbackResult(
        previous_champion_version=previous_champion_version,
        current_champion_version=target_version,
    )
