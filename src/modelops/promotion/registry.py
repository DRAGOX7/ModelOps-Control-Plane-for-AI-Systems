"""Narrow registry gateway used by promotion execution and evidence collection."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from mlflow import MlflowClient

from modelops.promotion.contracts import PromotionPolicyRegistry
from modelops.serving.model_loader import configure_mlflow_serving_environment

__all__ = [
    "MlflowPromotionRegistry",
    "PromotionPolicyRegistry",
    "PromotionRegistry",
    "RegistryAliasState",
]


@dataclass(frozen=True)
class RegistryAliasState:
    model_name: str
    aliases: dict[str, str | None]

    def fingerprint(self) -> str:
        content = json.dumps(self.aliases, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(content.encode("utf-8")).hexdigest()


class PromotionRegistry(Protocol):
    def model_version_exists(self, model_name: str, version: str) -> bool: ...

    def version_metadata(self, model_name: str, version: str) -> Mapping[str, Any]: ...

    def alias_version(self, model_name: str, alias: str) -> str | None: ...

    def alias_state(self, model_name: str, aliases: tuple[str, ...]) -> RegistryAliasState: ...

    def set_alias(self, model_name: str, alias: str, version: str) -> None: ...

    def verify_alias(self, model_name: str, alias: str, version: str) -> None: ...

    def verify_model_readable(self, model_name: str, version: str) -> None: ...


class MlflowPromotionRegistry:
    """MLflow-specific adapter; policy implementations never import MLflow."""

    def __init__(self, client: MlflowClient | None = None) -> None:
        configure_mlflow_serving_environment()
        self.client = client or MlflowClient()

    def model_version_exists(self, model_name: str, version: str) -> bool:
        try:
            self.client.get_model_version(name=model_name, version=version)
        except Exception:
            return False
        return True

    def version_metadata(self, model_name: str, version: str) -> Mapping[str, Any]:
        try:
            model_version = self.client.get_model_version(name=model_name, version=version)
        except Exception as exc:
            raise RuntimeError("Model registry version metadata is unavailable.") from exc
        tags = getattr(model_version, "tags", {}) or {}
        return {
            "run_id": getattr(model_version, "run_id", None),
            "status": getattr(model_version, "status", None),
            "signature_present": str(tags.get("model_signature_logged", "")).lower() == "true",
            "model_checksum": tags.get("model_checksum"),
            "artifact_readable": True,
        }

    def alias_version(self, model_name: str, alias: str) -> str | None:
        try:
            version = self.client.get_model_version_by_alias(name=model_name, alias=alias)
        except Exception:
            return None
        return str(version.version)

    def alias_state(self, model_name: str, aliases: tuple[str, ...]) -> RegistryAliasState:
        return RegistryAliasState(
            model_name=model_name,
            aliases={alias: self.alias_version(model_name, alias) for alias in aliases},
        )

    def set_alias(self, model_name: str, alias: str, version: str) -> None:
        try:
            self.client.set_registered_model_alias(name=model_name, alias=alias, version=version)
        except Exception as exc:
            raise RuntimeError("Model registry alias mutation failed.") from exc

    def verify_alias(self, model_name: str, alias: str, version: str) -> None:
        if self.alias_version(model_name, alias) != version:
            raise RuntimeError("Model registry alias verification failed.")

    def verify_model_readable(self, model_name: str, version: str) -> None:
        try:
            self.client.get_model_version(name=model_name, version=version)
        except Exception as exc:
            raise RuntimeError("Promoted model version is not readable.") from exc
