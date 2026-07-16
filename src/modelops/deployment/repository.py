"""SQLite and PostgreSQL release-history repositories."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any

from modelops.deployment.models import (
    CompatibilityStatus,
    DeploymentRelease,
    ReleaseFingerprint,
    RollbackPlan,
    RollbackPrecondition,
    RollbackResult,
    RollbackScope,
    RollbackStatus,
    RollbackStep,
)
from modelops.persistence.postgres import PostgresConnectionPool


def _release_to_dict(release: DeploymentRelease) -> dict[str, Any]:
    return {
        **release.__dict__,
        "fingerprint": release.fingerprint.to_dict(),
    }


def _release_from_dict(data: dict[str, Any]) -> DeploymentRelease:
    raw_fingerprint = data.pop("fingerprint", {})
    return DeploymentRelease(
        **data,
        fingerprint=ReleaseFingerprint(**raw_fingerprint),
    )


def _plan_to_dict(plan: RollbackPlan) -> dict[str, Any]:
    return {
        **plan.__dict__,
        "status": plan.status.value,
        "compatibility_status": plan.compatibility_status.value,
        "preconditions": [item.__dict__ for item in plan.preconditions],
        "steps": [{**item.__dict__, "scope": item.scope.value} for item in plan.steps],
    }


def _plan_from_dict(data: dict[str, Any]) -> RollbackPlan:
    preconditions = tuple(RollbackPrecondition(**item) for item in data.pop("preconditions", []))
    steps = tuple(
        RollbackStep(**{**item, "scope": RollbackScope(item["scope"])})
        for item in data.pop("steps", [])
    )
    data["status"] = RollbackStatus(data["status"])
    data["compatibility_status"] = CompatibilityStatus(data["compatibility_status"])
    data["preconditions"] = preconditions
    data["steps"] = steps
    return RollbackPlan(**data)


def _result_to_dict(result: RollbackResult) -> dict[str, Any]:
    return {
        **result.__dict__,
        "status": result.status.value,
        "completed_checkpoints": list(result.completed_checkpoints),
        "diagnostics": list(result.diagnostics),
    }


def _result_from_dict(data: dict[str, Any]) -> RollbackResult:
    data["status"] = RollbackStatus(data["status"])
    data["completed_checkpoints"] = tuple(data.get("completed_checkpoints", []))
    data["diagnostics"] = tuple(data.get("diagnostics", []))
    return RollbackResult(**data)


def initialize_release_schema(pool: PostgresConnectionPool) -> None:
    with pool.connection() as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS modelops_state.deployment_releases (
                release_id TEXT PRIMARY KEY,
                deployment_timestamp TIMESTAMPTZ NOT NULL,
                release_json JSONB NOT NULL,
                revision BIGINT NOT NULL DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS modelops_state.rollback_plans (
                rollback_id TEXT PRIMARY KEY,
                created_at TIMESTAMPTZ NOT NULL,
                plan_json JSONB NOT NULL,
                revision BIGINT NOT NULL DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS modelops_state.rollback_results (
                rollback_id TEXT PRIMARY KEY,
                completed_at TIMESTAMPTZ,
                result_json JSONB NOT NULL
            );
            CREATE TABLE IF NOT EXISTS modelops_state.rollback_checkpoints (
                rollback_id TEXT NOT NULL,
                checkpoint TEXT NOT NULL,
                status TEXT NOT NULL,
                detail TEXT NOT NULL DEFAULT '',
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                PRIMARY KEY (rollback_id, checkpoint)
            );
            CREATE INDEX IF NOT EXISTS deployment_releases_created_idx
                ON modelops_state.deployment_releases(deployment_timestamp DESC, release_id DESC);
            """
        )


class SQLiteReleaseRepository:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS deployment_releases (
                    release_id TEXT PRIMARY KEY,
                    deployment_timestamp TEXT NOT NULL,
                    release_json TEXT NOT NULL,
                    revision INTEGER NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS rollback_plans (
                    rollback_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    plan_json TEXT NOT NULL,
                    revision INTEGER NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS rollback_results (
                    rollback_id TEXT PRIMARY KEY,
                    completed_at TEXT,
                    result_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS rollback_checkpoints (
                    rollback_id TEXT NOT NULL,
                    checkpoint TEXT NOT NULL,
                    status TEXT NOT NULL,
                    detail TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (rollback_id, checkpoint)
                );
                CREATE INDEX IF NOT EXISTS deployment_releases_created_idx
                    ON deployment_releases(deployment_timestamp DESC, release_id DESC);
                """
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=30, check_same_thread=False)

    def record_release(self, release: DeploymentRelease) -> DeploymentRelease:
        with self._lock, self._connect() as connection:
            connection.execute(
                "INSERT INTO deployment_releases("
                "release_id, deployment_timestamp, release_json, revision) "
                "VALUES (?, ?, ?, ?)",
                (
                    release.release_id,
                    release.deployment_timestamp,
                    json.dumps(_release_to_dict(release), sort_keys=True),
                    release.revision,
                ),
            )
        return release

    def get_release(self, release_id: str) -> DeploymentRelease | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT release_json FROM deployment_releases WHERE release_id=?", (release_id,)
            ).fetchone()
        return _release_from_dict(json.loads(row[0])) if row else None

    def list_releases(self, *, offset: int = 0, limit: int = 50) -> list[DeploymentRelease]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT release_json FROM deployment_releases "
                "ORDER BY deployment_timestamp DESC, release_id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return [_release_from_dict(json.loads(row[0])) for row in rows]

    def save_plan(self, plan: RollbackPlan) -> RollbackPlan:
        with self._lock, self._connect() as connection:
            connection.execute(
                "INSERT INTO rollback_plans("
                "rollback_id, created_at, plan_json, revision) VALUES (?, ?, ?, ?)",
                (
                    plan.rollback_id,
                    plan.created_at,
                    json.dumps(_plan_to_dict(plan), sort_keys=True),
                    plan.revision,
                ),
            )
        return plan

    def get_plan(self, rollback_id: str) -> RollbackPlan | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT plan_json FROM rollback_plans WHERE rollback_id=?", (rollback_id,)
            ).fetchone()
        return _plan_from_dict(json.loads(row[0])) if row else None

    def update_plan(self, plan: RollbackPlan, *, expected_revision: int) -> RollbackPlan:
        updated = plan.__class__(**{**plan.__dict__, "revision": expected_revision + 1})
        with self._lock, self._connect() as connection:
            cursor = connection.execute(
                "UPDATE rollback_plans SET plan_json=?, revision=? "
                "WHERE rollback_id=? AND revision=?",
                (
                    json.dumps(_plan_to_dict(updated), sort_keys=True),
                    updated.revision,
                    plan.rollback_id,
                    expected_revision,
                ),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("Rollback plan revision is stale.")
        return updated

    def save_result(self, result: RollbackResult) -> RollbackResult:
        with self._lock, self._connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO rollback_results("
                "rollback_id, completed_at, result_json) VALUES (?, ?, ?)",
                (
                    result.rollback_id,
                    result.completed_at,
                    json.dumps(_result_to_dict(result), sort_keys=True),
                ),
            )
        return result

    def get_result(self, rollback_id: str) -> RollbackResult | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT result_json FROM rollback_results WHERE rollback_id=?", (rollback_id,)
            ).fetchone()
        return _result_from_dict(json.loads(row[0])) if row else None

    def save_checkpoint(
        self, rollback_id: str, checkpoint: str, status: str, detail: str = ""
    ) -> None:
        with self._lock, self._connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO rollback_checkpoints("
                "rollback_id, checkpoint, status, detail, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (rollback_id, checkpoint, status, detail, datetime.now(timezone.utc).isoformat()),
            )

    def list_checkpoints(self, rollback_id: str) -> list[dict[str, str]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT checkpoint, status, detail, created_at FROM rollback_checkpoints "
                "WHERE rollback_id=? ORDER BY created_at, checkpoint",
                (rollback_id,),
            ).fetchall()
        return [
            {
                "checkpoint": str(row[0]),
                "status": str(row[1]),
                "detail": str(row[2]),
                "created_at": str(row[3]),
            }
            for row in rows
        ]


class PostgresReleaseRepository:
    """Release repository using the existing shared PostgreSQL state pool."""

    def __init__(self, pool: PostgresConnectionPool) -> None:
        self.pool = pool

    def record_release(self, release: DeploymentRelease) -> DeploymentRelease:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO modelops_state.deployment_releases("
                "release_id, deployment_timestamp, release_json, revision) "
                "VALUES (%s,%s,%s::jsonb,%s)",
                (
                    release.release_id,
                    release.deployment_timestamp,
                    json.dumps(_release_to_dict(release)),
                    release.revision,
                ),
            )
        return release

    def get_release(self, release_id: str) -> DeploymentRelease | None:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT release_json FROM modelops_state.deployment_releases WHERE release_id=%s",
                (release_id,),
            )
            row = cursor.fetchone()
        return _release_from_dict(dict(row[0])) if row else None

    def list_releases(self, *, offset: int = 0, limit: int = 50) -> list[DeploymentRelease]:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT release_json FROM modelops_state.deployment_releases "
                "ORDER BY deployment_timestamp DESC, release_id DESC "
                "LIMIT %s OFFSET %s",
                (limit, offset),
            )
            rows = cursor.fetchall()
        return [_release_from_dict(dict(row[0])) for row in rows]

    def save_plan(self, plan: RollbackPlan) -> RollbackPlan:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO modelops_state.rollback_plans("
                "rollback_id, created_at, plan_json, revision) "
                "VALUES (%s,%s,%s::jsonb,%s)",
                (plan.rollback_id, plan.created_at, json.dumps(_plan_to_dict(plan)), plan.revision),
            )
        return plan

    def get_plan(self, rollback_id: str) -> RollbackPlan | None:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT plan_json FROM modelops_state.rollback_plans WHERE rollback_id=%s",
                (rollback_id,),
            )
            row = cursor.fetchone()
        return _plan_from_dict(dict(row[0])) if row else None

    def update_plan(self, plan: RollbackPlan, *, expected_revision: int) -> RollbackPlan:
        updated = plan.__class__(**{**plan.__dict__, "revision": expected_revision + 1})
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "UPDATE modelops_state.rollback_plans SET plan_json=%s::jsonb, "
                "revision=%s WHERE rollback_id=%s AND revision=%s",
                (
                    json.dumps(_plan_to_dict(updated)),
                    updated.revision,
                    plan.rollback_id,
                    expected_revision,
                ),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("Rollback plan revision is stale.")
        return updated

    def save_result(self, result: RollbackResult) -> RollbackResult:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO modelops_state.rollback_results("
                "rollback_id, completed_at, result_json) VALUES (%s,%s,%s::jsonb) "
                "ON CONFLICT(rollback_id) DO UPDATE SET "
                "completed_at=EXCLUDED.completed_at, result_json=EXCLUDED.result_json",
                (result.rollback_id, result.completed_at, json.dumps(_result_to_dict(result))),
            )
        return result

    def get_result(self, rollback_id: str) -> RollbackResult | None:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT result_json FROM modelops_state.rollback_results WHERE rollback_id=%s",
                (rollback_id,),
            )
            row = cursor.fetchone()
        return _result_from_dict(dict(row[0])) if row else None

    def save_checkpoint(
        self, rollback_id: str, checkpoint: str, status: str, detail: str = ""
    ) -> None:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO modelops_state.rollback_checkpoints("
                "rollback_id, checkpoint, status, detail) VALUES (%s,%s,%s,%s) "
                "ON CONFLICT(rollback_id, checkpoint) DO UPDATE SET "
                "status=EXCLUDED.status, detail=EXCLUDED.detail, created_at=now()",
                (rollback_id, checkpoint, status, detail),
            )

    def list_checkpoints(self, rollback_id: str) -> list[dict[str, str]]:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT checkpoint, status, detail, created_at::text "
                "FROM modelops_state.rollback_checkpoints WHERE rollback_id=%s "
                "ORDER BY created_at, checkpoint",
                (rollback_id,),
            )
            rows = cursor.fetchall()
        return [
            {
                "checkpoint": str(row[0]),
                "status": str(row[1]),
                "detail": str(row[2]),
                "created_at": str(row[3]),
            }
            for row in rows
        ]
