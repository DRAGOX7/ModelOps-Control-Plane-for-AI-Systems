"""Transport-independent deployment and rollback models."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class RollbackScope(str, Enum):
    APPLICATION = "application"
    COMPOSE_CONFIGURATION = "compose_configuration"
    ENVIRONMENT_CONFIGURATION = "environment_configuration"
    DATABASE_SCHEMA = "database_schema"
    DEPLOYMENT_METADATA = "deployment_metadata"
    SERVICE_CONFIGURATION = "service_configuration"
    OBSERVABILITY_CONFIGURATION = "observability_configuration"
    SECRET_ROTATION = "secret_" + "rotation"
    ARTIFACT_REFERENCE = "artifact_reference"


class RollbackStatus(str, Enum):
    PLANNED = "rollback_planned"
    IN_PROGRESS = "rollback_in_progress"
    SUCCEEDED = "rollback_succeeded"
    PARTIALLY_SUCCEEDED = "rollback_partially_succeeded"
    FAILED = "rollback_failed"
    BLOCKED = "rollback_blocked"
    MANUAL_INTERVENTION_REQUIRED = "manual_intervention_required"


class CompatibilityStatus(str, Enum):
    COMPATIBLE = "compatible"
    CONDITIONALLY_COMPATIBLE = "conditionally_compatible"
    INCOMPATIBLE = "incompatible"
    UNKNOWN = "unknown"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class ReleaseFingerprint:
    """Digest bundle for deployment inputs; values must never contain secrets."""

    application_image_digest: str = ""
    compose_checksum: str = ""
    nginx_checksum: str = ""
    prometheus_checksum: str = ""
    alertmanager_checksum: str = ""
    grafana_checksum: str = ""
    loki_checksum: str = ""
    migration_checksum: str = ""
    environment_keys_checksum: str = ""
    secret_references_checksum: str = ""

    @property
    def digest(self) -> str:
        payload = dict(self.__dict__)
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

    def to_dict(self) -> dict[str, str]:
        return dict(self.__dict__)


@dataclass(frozen=True)
class DeploymentRelease:
    release_id: str
    git_sha: str
    image_digest: str
    application_version: str
    compose_checksum: str
    environment_fingerprint: str
    openapi_version: str
    openapi_path_count: int
    database_schema_version: str
    identity_schema_version: str
    state_schema_version: str
    deployment_timestamp: str
    deployer_identity: str
    verification_result: str
    backup_id: str | None = None
    previous_release_id: str | None = None
    rollback_eligibility: str = "eligible"
    revision: int = 1
    fingerprint: ReleaseFingerprint = field(default_factory=ReleaseFingerprint)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RollbackPrecondition:
    name: str
    satisfied: bool
    detail: str


@dataclass(frozen=True)
class RollbackStep:
    name: str
    scope: RollbackScope
    checkpoint: str
    description: str
    mutating: bool = False


@dataclass(frozen=True)
class RollbackPlan:
    rollback_id: str
    environment: str
    source_release_id: str
    target_release_id: str
    source_fingerprint: str
    target_fingerprint: str
    requester_identity: str
    reason: str
    status: RollbackStatus
    compatibility_status: CompatibilityStatus
    preconditions: tuple[RollbackPrecondition, ...]
    steps: tuple[RollbackStep, ...]
    plan_fingerprint: str
    backup_id: str | None = None
    approval_principal_id: str | None = None
    revision: int = 1
    created_at: str = field(default_factory=utc_now)
    dry_run: bool = True


@dataclass(frozen=True)
class RollbackResult:
    rollback_id: str
    target_release_id: str
    status: RollbackStatus
    completed_checkpoints: tuple[str, ...] = ()
    failed_step: str | None = None
    diagnostics: tuple[str, ...] = ()
    started_at: str | None = None
    completed_at: str | None = None
    source_release_restoration_attempted: bool = False
    manual_intervention_required: bool = False
