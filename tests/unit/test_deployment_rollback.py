from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from modelops.deployment.errors import DeploymentStateStaleError, RollbackBlockedError
from modelops.deployment.executor import DeploymentExecutor
from modelops.deployment.maintenance import (
    enter_maintenance,
    exit_maintenance,
    is_maintenance_enabled,
)
from modelops.deployment.models import (
    CompatibilityStatus,
    DeploymentRelease,
    RollbackPlan,
    RollbackStatus,
)
from modelops.deployment.planner import RollbackPlanner, build_release_fingerprint
from modelops.deployment.repository import SQLiteReleaseRepository
from modelops.persistence.sqlite import SQLiteCoordinationRepository


def release(release_id: str, *, compose: str = "compose-a") -> DeploymentRelease:
    fingerprint = build_release_fingerprint(
        application_image_digest=f"repo/api@sha256:{release_id}",
        compose_checksum=compose,
        environment_keys={"APP_ENV", "MODEL_NAME"},
        secret_reference_names={"api_access_key"},
    )
    return DeploymentRelease(
        release_id=release_id,
        git_sha=f"git-{release_id}",
        image_digest=f"repo/api@sha256:{release_id}",
        application_version="0.3.0",
        compose_checksum=compose,
        environment_fingerprint="env-fingerprint",
        openapi_version="0.3.0",
        openapi_path_count=56,
        database_schema_version="1",
        identity_schema_version="1",
        state_schema_version="1",
        deployment_timestamp=f"2026-07-16T00:00:0{release_id[-1]}+00:00",
        deployer_identity="operator-1",
        verification_result="passed",
        fingerprint=fingerprint,
    )


def planned(tmp_path: Path) -> RollbackPlan:
    return RollbackPlanner().plan(
        environment="staging",
        current_release=release("a1"),
        target_release=release("b2"),
        reason="Restore the known-good release",
        requester_identity="operator-1",
        compatibility_status=CompatibilityStatus.COMPATIBLE,
        backup_available=True,
        require_backup=True,
        require_signature=True,
        dry_run=True,
    )


def test_fingerprint_is_deterministic_and_excludes_secret_values() -> None:
    first = build_release_fingerprint(
        application_image_digest="api@sha256:abc",
        compose_checksum="compose",
        environment_keys=["MODEL_NAME", "APP_ENV"],
        secret_reference_names=["api_access_key"],
    )
    second = build_release_fingerprint(
        application_image_digest="api@sha256:abc",
        compose_checksum="compose",
        environment_keys=["APP_ENV", "MODEL_NAME"],
        secret_reference_names=["api_access_key"],
    )
    assert first.digest == second.digest
    assert "secret-value" not in first.digest


def test_release_repository_supports_deterministic_pagination_and_revision(tmp_path: Path) -> None:
    repository = SQLiteReleaseRepository(tmp_path / "releases.sqlite3")
    repository.record_release(release("a1"))
    repository.record_release(release("b2"))

    assert [item.release_id for item in repository.list_releases(limit=2)] == ["b2", "a1"]
    plan = planned(tmp_path)
    repository.save_plan(plan)
    updated = repository.update_plan(plan, expected_revision=1)
    assert updated.revision == 2
    with pytest.raises(RuntimeError, match="stale"):
        repository.update_plan(updated, expected_revision=1)


def test_planner_orders_steps_and_rejects_stale_state(tmp_path: Path) -> None:
    plan = planned(tmp_path)
    assert plan.status is RollbackStatus.PLANNED
    assert [step.checkpoint for step in plan.steps] == [
        "plan_created",
        "target_image_verified",
        "preconditions_verified",
        "backup_verified",
        "traffic_drained",
        "configuration_switched",
        "services_started",
        "health_verified",
        "smoke_verified",
        "metadata_finalized",
    ]
    with pytest.raises(DeploymentStateStaleError):
        RollbackPlanner().plan(
            environment="staging",
            current_release=release("a1"),
            target_release=release("b2"),
            reason="stale plan",
            requester_identity="operator-1",
            compatibility_status=CompatibilityStatus.COMPATIBLE,
            backup_available=True,
            expected_source_fingerprint="wrong",
        )


def test_planner_blocks_unknown_compatibility_and_missing_backup() -> None:
    with pytest.raises(RollbackBlockedError, match="backup"):
        RollbackPlanner().plan(
            environment="staging",
            current_release=release("a1"),
            target_release=release("b2"),
            reason="missing backup",
            requester_identity="operator-1",
            compatibility_status=CompatibilityStatus.COMPATIBLE,
            backup_available=False,
        )
    with pytest.raises(RollbackBlockedError, match="unknown"):
        RollbackPlanner().plan(
            environment="staging",
            current_release=release("a1"),
            target_release=release("b2"),
            reason="unknown compatibility",
            requester_identity="operator-1",
            compatibility_status=CompatibilityStatus.UNKNOWN,
            backup_available=True,
        )


def test_executor_dry_run_persists_checkpoints_without_mutation(tmp_path: Path) -> None:
    repository = SQLiteReleaseRepository(tmp_path / "releases.sqlite3")
    plan = planned(tmp_path)
    repository.save_plan(plan)
    coordination = SQLiteCoordinationRepository(tmp_path / "state.sqlite3")
    executor = DeploymentExecutor(
        repository=repository,
        coordination=coordination,
        environment="staging",
        owner_id="instance-a",
        lock_seconds=60,
    )

    result = executor.execute(plan)

    assert result.status is RollbackStatus.SUCCEEDED
    assert len(repository.list_checkpoints(plan.rollback_id)) == len(plan.steps)
    assert not (tmp_path / "maintenance.flag").exists()


def test_executor_enters_and_clears_maintenance_for_mutating_run(tmp_path: Path) -> None:
    repository = SQLiteReleaseRepository(tmp_path / "releases.sqlite3")
    plan = replace(planned(tmp_path), dry_run=False)
    repository.save_plan(plan)
    coordination = SQLiteCoordinationRepository(tmp_path / "state.sqlite3")
    maintenance_path = tmp_path / "maintenance.flag"
    executor = DeploymentExecutor(
        repository=repository,
        coordination=coordination,
        environment="staging",
        owner_id="instance-a",
        lock_seconds=60,
        maintenance_path=str(maintenance_path),
    )

    observed = []

    def apply_step(name: str, mutating: bool) -> bool:
        observed.append((name, mutating, maintenance_path.exists()))
        return True

    result = executor.execute(plan, apply_step=apply_step)

    assert result.status is RollbackStatus.SUCCEEDED
    assert observed
    assert all(is_enabled for _, _, is_enabled in observed)
    assert not maintenance_path.exists()


def test_maintenance_mode_is_atomic_and_removable(tmp_path: Path) -> None:
    path = tmp_path / "maintenance.flag"
    assert not is_maintenance_enabled(path)
    enter_maintenance(path, rollback_id="rollback-1")
    assert is_maintenance_enabled(path)
    assert path.read_text(encoding="utf-8") == "rollback_id=rollback-1\n"
    exit_maintenance(path)
    assert not is_maintenance_enabled(path)
