"""Deterministic rollback planner; it never mutates infrastructure."""

from __future__ import annotations

import json
from collections.abc import Iterable
from hashlib import sha256
from uuid import uuid4

from modelops.deployment.errors import DeploymentStateStaleError, RollbackBlockedError
from modelops.deployment.models import (
    CompatibilityStatus,
    DeploymentRelease,
    ReleaseFingerprint,
    RollbackPlan,
    RollbackPrecondition,
    RollbackScope,
    RollbackStatus,
    RollbackStep,
    utc_now,
)
from modelops.deployment.validation import require_automated_compatibility


def build_release_fingerprint(
    *,
    application_image_digest: str,
    compose_checksum: str,
    nginx_checksum: str = "",
    prometheus_checksum: str = "",
    alertmanager_checksum: str = "",
    grafana_checksum: str = "",
    loki_checksum: str = "",
    migration_checksum: str = "",
    environment_keys: Iterable[str] = (),
    secret_reference_names: Iterable[str] = (),
) -> ReleaseFingerprint:
    """Create a deterministic fingerprint from references and checksums only."""

    def digest(values: Iterable[str]) -> str:
        payload = "\n".join(sorted(set(values))).encode("utf-8")
        return sha256(payload).hexdigest()

    return ReleaseFingerprint(
        application_image_digest=application_image_digest,
        compose_checksum=compose_checksum,
        nginx_checksum=nginx_checksum,
        prometheus_checksum=prometheus_checksum,
        alertmanager_checksum=alertmanager_checksum,
        grafana_checksum=grafana_checksum,
        loki_checksum=loki_checksum,
        migration_checksum=migration_checksum,
        environment_keys_checksum=digest(environment_keys),
        secret_references_checksum=digest(secret_reference_names),
    )


class RollbackPlanner:
    def plan(
        self,
        *,
        environment: str,
        current_release: DeploymentRelease,
        target_release: DeploymentRelease,
        reason: str,
        requester_identity: str,
        compatibility_status: CompatibilityStatus = CompatibilityStatus.UNKNOWN,
        compatibility_reasons: tuple[str, ...] = (),
        backup_id: str | None = None,
        backup_available: bool = False,
        image_available: bool = True,
        signature_verified: bool = True,
        require_backup: bool = True,
        require_signature: bool = True,
        expected_source_release_id: str | None = None,
        expected_source_fingerprint: str | None = None,
        dry_run: bool = True,
    ) -> RollbackPlan:
        if not reason.strip():
            raise ValueError("Rollback reason must be non-empty.")
        if expected_source_release_id and expected_source_release_id != current_release.release_id:
            raise DeploymentStateStaleError("Current release no longer matches the rollback plan.")
        if (
            expected_source_fingerprint
            and expected_source_fingerprint != current_release.fingerprint.digest
        ):
            raise DeploymentStateStaleError("Current deployment fingerprint is stale.")
        if not image_available:
            raise RollbackBlockedError("Target image is unavailable.")
        if require_signature and not signature_verified:
            raise RollbackBlockedError("Target image signature verification failed.")
        if require_backup and not backup_available:
            raise RollbackBlockedError("A verified pre-rollback backup is required.")
        require_automated_compatibility(compatibility_status, compatibility_reasons)

        preconditions = (
            RollbackPrecondition("target_release", True, "Target release exists."),
            RollbackPrecondition("image_available", image_available, "Target image is available."),
            RollbackPrecondition(
                "image_signature", signature_verified, "Image signature verified."
            ),
            RollbackPrecondition("backup_verified", backup_available, "Backup is verified."),
            RollbackPrecondition(
                "schema_compatibility",
                compatibility_status is not CompatibilityStatus.UNKNOWN,
                compatibility_status.value,
            ),
        )
        steps = (
            RollbackStep(
                "validate_target",
                RollbackScope.DEPLOYMENT_METADATA,
                "plan_created",
                "Validate target release metadata.",
            ),
            RollbackStep(
                "verify_image",
                RollbackScope.APPLICATION,
                "target_image_verified",
                "Verify target image digest and signature.",
            ),
            RollbackStep(
                "verify_schema",
                RollbackScope.DATABASE_SCHEMA,
                "preconditions_verified",
                "Verify backward-compatible schema state.",
            ),
            RollbackStep(
                "verify_backup",
                RollbackScope.ARTIFACT_REFERENCE,
                "backup_verified",
                "Verify the pre-rollback backup.",
            ),
            RollbackStep(
                "drain_traffic",
                RollbackScope.SERVICE_CONFIGURATION,
                "traffic_drained",
                "Enter maintenance mode before mutation.",
                True,
            ),
            RollbackStep(
                "switch_configuration",
                RollbackScope.COMPOSE_CONFIGURATION,
                "configuration_switched",
                "Apply the target deployment bundle.",
                True,
            ),
            RollbackStep(
                "start_services",
                RollbackScope.SERVICE_CONFIGURATION,
                "services_started",
                "Start affected services.",
                True,
            ),
            RollbackStep(
                "verify_health",
                RollbackScope.SERVICE_CONFIGURATION,
                "health_verified",
                "Verify liveness and readiness.",
            ),
            RollbackStep(
                "verify_smoke",
                RollbackScope.DEPLOYMENT_METADATA,
                "smoke_verified",
                "Run the operational smoke checks.",
            ),
            RollbackStep(
                "finalize_metadata",
                RollbackScope.DEPLOYMENT_METADATA,
                "metadata_finalized",
                "Persist the resulting release metadata.",
            ),
        )
        plan_payload = {
            "environment": environment,
            "source_release_id": current_release.release_id,
            "target_release_id": target_release.release_id,
            "source_fingerprint": current_release.fingerprint.digest,
            "target_fingerprint": target_release.fingerprint.digest,
            "reason": reason.strip(),
            "steps": [step.checkpoint for step in steps],
        }
        plan_fingerprint = sha256(
            json.dumps(plan_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        return RollbackPlan(
            rollback_id=str(uuid4()),
            environment=environment,
            source_release_id=current_release.release_id,
            target_release_id=target_release.release_id,
            source_fingerprint=current_release.fingerprint.digest,
            target_fingerprint=target_release.fingerprint.digest,
            requester_identity=requester_identity,
            reason=reason.strip(),
            status=RollbackStatus.PLANNED,
            compatibility_status=compatibility_status,
            preconditions=preconditions,
            steps=steps,
            plan_fingerprint=plan_fingerprint,
            backup_id=backup_id,
            created_at=utc_now(),
            dry_run=dry_run,
        )
