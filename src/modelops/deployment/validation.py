"""Pure validation and compatibility checks for rollback planning."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from modelops.deployment.errors import RollbackBlockedError
from modelops.deployment.models import CompatibilityStatus, DeploymentRelease


def validate_operational_path(variable_name: str, value: str) -> None:
    if not value.strip() or "\x00" in value:
        raise ValueError(f"{variable_name} is invalid: expected a non-empty safe path.")
    if any(part == ".." for part in Path(value).parts):
        raise ValueError(f"{variable_name} is invalid: parent traversal is not allowed.")


def assess_compatibility(
    current: DeploymentRelease,
    target: DeploymentRelease,
    *,
    current_environment_keys: set[str] | None = None,
    target_environment_keys: set[str] | None = None,
    available_secret_references: set[str] | None = None,
    target_secret_references: set[str] | None = None,
) -> tuple[CompatibilityStatus, tuple[str, ...]]:
    """Assess rollback compatibility without reading or storing secret values."""

    reasons: list[str] = []
    if current.database_schema_version != target.database_schema_version:
        reasons.append("database schema versions differ")
    if current.identity_schema_version != target.identity_schema_version:
        reasons.append("identity schema versions differ")
    if current.state_schema_version != target.state_schema_version:
        reasons.append("state schema versions differ")
    if current.openapi_version != target.openapi_version:
        reasons.append("OpenAPI versions differ")
    if target_environment_keys is not None and current_environment_keys is not None:
        missing = sorted(target_environment_keys - current_environment_keys)
        if missing:
            reasons.append(f"target requires missing environment keys: {', '.join(missing)}")
    if target_secret_references is not None and available_secret_references is not None:
        missing_secrets = sorted(target_secret_references - available_secret_references)
        if missing_secrets:
            reasons.append(
                "target requires missing secret references: " + ", ".join(missing_secrets)
            )
    if reasons:
        return CompatibilityStatus.INCOMPATIBLE, tuple(reasons)
    if current.compose_checksum != target.compose_checksum:
        return CompatibilityStatus.CONDITIONALLY_COMPATIBLE, (
            "Compose configuration differs and requires syntax and smoke verification.",
        )
    return CompatibilityStatus.COMPATIBLE, ()


def require_automated_compatibility(
    status: CompatibilityStatus,
    reasons: tuple[str, ...],
    *,
    allow_unknown: bool = False,
) -> None:
    if status is CompatibilityStatus.UNKNOWN and not allow_unknown:
        raise RollbackBlockedError("Rollback compatibility is unknown; manual review is required.")
    if status is CompatibilityStatus.INCOMPATIBLE:
        detail = "; ".join(reasons) or "target is incompatible with current state"
        raise RollbackBlockedError(f"Rollback is incompatible: {detail}")


def metadata_fingerprint(metadata: dict[str, Any]) -> str:
    """Return a stable digest of non-secret deployment metadata."""

    import hashlib
    import json

    safe = {key: metadata[key] for key in sorted(metadata) if "secret" not in key.lower()}
    return hashlib.sha256(
        json.dumps(safe, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    ).hexdigest()
