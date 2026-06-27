from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from mlflow import MlflowClient

from modelops.serving.model_loader import configure_mlflow_serving_environment


class ModelVersionNotFoundError(ValueError):
    def __init__(self, model_name: str, version: str) -> None:
        super().__init__(f"Model version not found: {model_name} version {version}")
        self.model_name = model_name
        self.version = version


class ModelAliasNotFoundError(ValueError):
    def __init__(self, model_name: str, alias: str) -> None:
        super().__init__(f"Model alias not found: {model_name} alias {alias}")
        self.model_name = model_name
        self.alias = alias


@dataclass(frozen=True)
class ModelPromotionResult:
    model_name: str
    alias: str
    target_version: str
    reason: str
    source_alias: str | None = None


def _require_reason(reason: str) -> str:
    cleaned_reason = reason.strip()
    if not cleaned_reason:
        raise ValueError("Promotion reason must not be empty.")
    return cleaned_reason


def _available_versions(client: MlflowClient, model_name: str) -> set[str]:
    versions = client.search_model_versions(f"name = '{model_name}'")
    return {str(version.version) for version in versions}


def _version_for_alias(client: MlflowClient, model_name: str, alias: str) -> str:
    try:
        model_version = client.get_model_version_by_alias(name=model_name, alias=alias)
    except Exception as exc:
        raise ModelAliasNotFoundError(model_name=model_name, alias=alias) from exc
    return str(model_version.version)


def promote_model_version_to_staging(
    *,
    model_name: str,
    staging_alias: str,
    target_version: str,
    reason: str,
) -> ModelPromotionResult:
    cleaned_reason = _require_reason(reason)
    configure_mlflow_serving_environment()
    client = MlflowClient()

    if target_version not in _available_versions(client, model_name):
        raise ModelVersionNotFoundError(model_name=model_name, version=target_version)

    client.set_registered_model_alias(
        name=model_name,
        alias=staging_alias,
        version=target_version,
    )

    return ModelPromotionResult(
        model_name=model_name,
        alias=staging_alias,
        target_version=target_version,
        reason=cleaned_reason,
    )


def promote_staging_to_champion(
    *,
    model_name: str,
    staging_alias: str,
    champion_alias: str,
    reason: str,
) -> ModelPromotionResult:
    cleaned_reason = _require_reason(reason)
    configure_mlflow_serving_environment()
    client = MlflowClient()
    staging_version = _version_for_alias(client, model_name, staging_alias)

    client.set_registered_model_alias(
        name=model_name,
        alias=champion_alias,
        version=staging_version,
    )

    return ModelPromotionResult(
        model_name=model_name,
        alias=champion_alias,
        target_version=staging_version,
        reason=cleaned_reason,
        source_alias=staging_alias,
    )


def get_model_aliases(
    *,
    model_name: str,
    aliases: Iterable[str],
) -> dict[str, str | None]:
    configure_mlflow_serving_environment()
    client = MlflowClient()

    alias_versions: dict[str, str | None] = {}
    for alias in aliases:
        try:
            alias_versions[alias] = _version_for_alias(client, model_name, alias)
        except ModelAliasNotFoundError:
            alias_versions[alias] = None

    return alias_versions
