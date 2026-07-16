"""SQLite and PostgreSQL repositories for identity state."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from modelops.persistence.postgres import PostgresConnectionPool
from modelops.security.errors import (
    CredentialAlreadyExistsError,
    IdentityNotFoundError,
    OptimisticConcurrencyError,
)
from modelops.security.identities import CredentialRecord, Principal, PrincipalType, RoleAssignment
from modelops.security.roles import RoleDefinition


class IdentityRepository(Protocol):
    def ensure_role(self, role: RoleDefinition) -> None: ...

    def get_role(self, role_id: str) -> RoleDefinition | None: ...

    def list_roles(self) -> list[RoleDefinition]: ...

    def create_principal(self, principal: Principal) -> Principal: ...

    def get_principal(self, principal_id: str) -> Principal | None: ...

    def list_principals(self, *, offset: int = 0, limit: int = 50) -> list[Principal]: ...

    def update_principal(
        self,
        principal_id: str,
        *,
        enabled: bool | None = None,
        display_name: str | None = None,
        expected_revision: int | None = None,
    ) -> Principal: ...

    def get_credential(self, credential_id: str) -> CredentialRecord | None: ...

    def list_credentials(self, principal_id: str) -> list[CredentialRecord]: ...

    def create_credential(self, credential: CredentialRecord) -> CredentialRecord: ...

    def touch_credential(self, credential_id: str) -> None: ...

    def revoke_credential(self, credential_id: str) -> CredentialRecord: ...

    def add_role(self, principal_id: str, assignment: RoleAssignment) -> None: ...

    def remove_role(self, principal_id: str, role_id: str) -> None: ...

    def list_role_assignments(self, principal_id: str) -> list[RoleAssignment]: ...

    def count_enabled_administrators(self) -> int: ...

    def healthcheck(self) -> bool: ...


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _principal_from_row(row: Any) -> Principal:
    return Principal(
        principal_id=str(row[0]),
        display_name=str(row[1]),
        principal_type=PrincipalType(str(row[2])),
        enabled=bool(row[3]),
        created_at=_text(row[4]) or "",
        updated_at=_text(row[5]) or "",
        created_by=row[6],
        revision=int(row[7]),
    )


def _credential_from_row(row: Any) -> CredentialRecord:
    return CredentialRecord(
        credential_id=str(row[0]),
        principal_id=str(row[1]),
        secret_hash=str(row[2]),
        hash_algorithm=str(row[3]),
        created_at=_text(row[4]) or "",
        expires_at=_text(row[5]),
        last_used_at=_text(row[6]),
        revoked_at=_text(row[7]),
        rotated_from=_text(row[8]),
        description=_text(row[9]),
    )


def _role_from_row(row: Any) -> RoleDefinition:
    from modelops.security.permissions import Permission

    raw_permissions = row[2] if isinstance(row[2], list) else json.loads(row[2])
    return RoleDefinition(
        role_id=str(row[0]),
        display_name=str(row[1]),
        permissions=frozenset(Permission(item) for item in raw_permissions),
        version=int(row[3]),
        builtin=bool(row[4]),
    )


class SQLiteIdentityRepository:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS security_schema_version (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS security_principals (
                    principal_id TEXT PRIMARY KEY,
                    display_name TEXT NOT NULL,
                    principal_type TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    created_by TEXT,
                    revision INTEGER NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS security_credentials (
                    credential_id TEXT PRIMARY KEY,
                    principal_id TEXT NOT NULL REFERENCES security_principals(principal_id),
                    secret_hash TEXT NOT NULL,
                    hash_algorithm TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT,
                    last_used_at TEXT,
                    revoked_at TEXT,
                    rotated_from TEXT,
                    description TEXT
                );
                CREATE TABLE IF NOT EXISTS security_roles (
                    role_id TEXT PRIMARY KEY,
                    display_name TEXT NOT NULL,
                    permissions TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    builtin INTEGER NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS security_role_assignments (
                    principal_id TEXT NOT NULL REFERENCES security_principals(principal_id),
                    role_id TEXT NOT NULL REFERENCES security_roles(role_id),
                    scopes TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    PRIMARY KEY(principal_id, role_id)
                );
                CREATE INDEX IF NOT EXISTS security_credentials_principal_idx
                    ON security_credentials(principal_id);
                CREATE INDEX IF NOT EXISTS security_credentials_active_idx
                    ON security_credentials(revoked_at, expires_at);
                CREATE INDEX IF NOT EXISTS security_principals_enabled_idx
                    ON security_principals(enabled);
                CREATE INDEX IF NOT EXISTS security_role_assignments_role_idx
                    ON security_role_assignments(role_id, principal_id);
                INSERT OR IGNORE INTO security_schema_version(version, applied_at)
                    VALUES (1, datetime('now'));
                """
            )

    def ensure_role(self, role: RoleDefinition) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO security_roles"
                " (role_id, display_name, permissions, version, builtin) VALUES (?, ?, ?, ?, ?)"
                " ON CONFLICT(role_id) DO UPDATE SET"
                " display_name=excluded.display_name, permissions=excluded.permissions,"
                " version=excluded.version, builtin=excluded.builtin"
                " WHERE security_roles.builtin=1 AND excluded.builtin=1",
                (
                    role.role_id,
                    role.display_name,
                    json.dumps(sorted(permission.value for permission in role.permissions)),
                    role.version,
                    int(role.builtin),
                ),
            )

    def get_role(self, role_id: str) -> RoleDefinition | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT role_id, display_name, permissions, version, builtin "
                "FROM security_roles WHERE role_id=?",
                (role_id,),
            ).fetchone()
        return _role_from_row(row) if row else None

    def list_roles(self) -> list[RoleDefinition]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT role_id, display_name, permissions, version, builtin "
                "FROM security_roles ORDER BY role_id"
            ).fetchall()
        return [_role_from_row(row) for row in rows]

    def create_principal(self, principal: Principal) -> Principal:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO security_principals"
                " (principal_id, display_name, principal_type, enabled, created_at, updated_at, "
                "created_by, revision)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    principal.principal_id,
                    principal.display_name,
                    principal.principal_type.value,
                    int(principal.enabled),
                    principal.created_at,
                    principal.updated_at,
                    principal.created_by,
                    principal.revision,
                ),
            )
        return principal

    def get_principal(self, principal_id: str) -> Principal | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT principal_id, display_name, principal_type, enabled, created_at, "
                "updated_at, created_by, revision "
                "FROM security_principals WHERE principal_id=?",
                (principal_id,),
            ).fetchone()
        return _principal_from_row(row) if row else None

    def list_principals(self, *, offset: int = 0, limit: int = 50) -> list[Principal]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT principal_id, display_name, principal_type, enabled, created_at, "
                "updated_at, created_by, revision "
                "FROM security_principals ORDER BY created_at, principal_id LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return [_principal_from_row(row) for row in rows]

    def update_principal(
        self,
        principal_id: str,
        *,
        enabled: bool | None = None,
        display_name: str | None = None,
        expected_revision: int | None = None,
    ) -> Principal:
        current = self.get_principal(principal_id)
        if current is None:
            raise IdentityNotFoundError("Principal was not found.")
        revision = expected_revision if expected_revision is not None else current.revision
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE security_principals SET display_name=?, enabled=?, updated_at=?, "
                "revision=revision+1 "
                "WHERE principal_id=? AND revision=?",
                (
                    display_name if display_name is not None else current.display_name,
                    int(enabled if enabled is not None else current.enabled),
                    _now(),
                    principal_id,
                    revision,
                ),
            )
            if cursor.rowcount != 1:
                raise OptimisticConcurrencyError("Principal changed; retry with a fresh revision.")
        result = self.get_principal(principal_id)
        if result is None:
            raise IdentityNotFoundError("Principal was not found.")
        return result

    def get_credential(self, credential_id: str) -> CredentialRecord | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT credential_id, principal_id, secret_hash, hash_algorithm, created_at, "
                "expires_at, last_used_at, revoked_at, rotated_from, description "
                "FROM security_credentials WHERE credential_id=?",
                (credential_id,),
            ).fetchone()
        return _credential_from_row(row) if row else None

    def list_credentials(self, principal_id: str) -> list[CredentialRecord]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT credential_id, principal_id, secret_hash, hash_algorithm, created_at, "
                "expires_at, last_used_at, revoked_at, rotated_from, description "
                "FROM security_credentials WHERE principal_id=? ORDER BY created_at, credential_id",
                (principal_id,),
            ).fetchall()
        return [_credential_from_row(row) for row in rows]

    def create_credential(self, credential: CredentialRecord) -> CredentialRecord:
        try:
            with self._connect() as connection:
                connection.execute(
                    "INSERT INTO security_credentials"
                    " (credential_id, principal_id, secret_hash, hash_algorithm, created_at, "
                    "expires_at, last_used_at, revoked_at, rotated_from, description)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        credential.credential_id,
                        credential.principal_id,
                        credential.secret_hash,
                        credential.hash_algorithm,
                        credential.created_at,
                        credential.expires_at,
                        credential.last_used_at,
                        credential.revoked_at,
                        credential.rotated_from,
                        credential.description,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise CredentialAlreadyExistsError("Credential could not be created.") from exc
        return credential

    def touch_credential(self, credential_id: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE security_credentials SET last_used_at=? WHERE credential_id=?",
                (_now(), credential_id),
            )

    def revoke_credential(self, credential_id: str) -> CredentialRecord:
        current = self.get_credential(credential_id)
        if current is None:
            raise IdentityNotFoundError("Credential was not found.")
        with self._connect() as connection:
            connection.execute(
                "UPDATE security_credentials SET revoked_at=COALESCE(revoked_at, ?) "
                "WHERE credential_id=?",
                (_now(), credential_id),
            )
        result = self.get_credential(credential_id)
        if result is None:
            raise IdentityNotFoundError("Credential was not found.")
        return result

    def add_role(self, principal_id: str, assignment: RoleAssignment) -> None:
        if self.get_principal(principal_id) is None:
            raise IdentityNotFoundError("Principal was not found.")
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO security_role_assignments(principal_id, role_id, scopes, created_at) "
                "VALUES (?, ?, ?, ?) ON CONFLICT(principal_id, role_id) "
                "DO UPDATE SET scopes=excluded.scopes",
                (principal_id, assignment.role_id, json.dumps(list(assignment.scopes)), _now()),
            )

    def remove_role(self, principal_id: str, role_id: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM security_role_assignments WHERE principal_id=? AND role_id=?",
                (principal_id, role_id),
            )

    def list_role_assignments(self, principal_id: str) -> list[RoleAssignment]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT role_id, scopes FROM security_role_assignments "
                "WHERE principal_id=? ORDER BY role_id",
                (principal_id,),
            ).fetchall()
        return [RoleAssignment(str(row[0]), tuple(json.loads(row[1]))) for row in rows]

    def count_enabled_administrators(self) -> int:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) FROM security_principals p JOIN security_role_assignments a "
                "ON a.principal_id=p.principal_id WHERE p.enabled=1 AND a.role_id='administrator'"
            ).fetchone()
        return int(row[0]) if row else 0

    def healthcheck(self) -> bool:
        with self._connect() as connection:
            connection.execute("SELECT 1").fetchone()
        return True


class PostgresIdentityRepository:
    def __init__(self, pool: PostgresConnectionPool) -> None:
        self.pool = pool

    def ensure_role(self, role: RoleDefinition) -> None:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO modelops_state.security_roles"
                " (role_id, display_name, permissions, version, builtin) "
                "VALUES (%s,%s,%s::jsonb,%s,%s)"
                " ON CONFLICT(role_id) DO UPDATE SET"
                " display_name=EXCLUDED.display_name, permissions=EXCLUDED.permissions,"
                " version=EXCLUDED.version, builtin=EXCLUDED.builtin"
                " WHERE modelops_state.security_roles.builtin=true"
                " AND EXCLUDED.builtin=true",
                (
                    role.role_id,
                    role.display_name,
                    json.dumps(sorted(permission.value for permission in role.permissions)),
                    role.version,
                    role.builtin,
                ),
            )

    def get_role(self, role_id: str) -> RoleDefinition | None:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT role_id, display_name, permissions, version, builtin "
                "FROM modelops_state.security_roles WHERE role_id=%s",
                (role_id,),
            )
            row = cursor.fetchone()
        return _role_from_row(row) if row else None

    def list_roles(self) -> list[RoleDefinition]:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT role_id, display_name, permissions, version, builtin "
                "FROM modelops_state.security_roles ORDER BY role_id"
            )
            rows = cursor.fetchall()
        return [_role_from_row(row) for row in rows]

    def create_principal(self, principal: Principal) -> Principal:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO modelops_state.security_principals"
                " (principal_id, display_name, principal_type, enabled, created_at, "
                "updated_at, created_by, revision)"
                " VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                (
                    principal.principal_id,
                    principal.display_name,
                    principal.principal_type.value,
                    principal.enabled,
                    principal.created_at,
                    principal.updated_at,
                    principal.created_by,
                    principal.revision,
                ),
            )
        return principal

    def get_principal(self, principal_id: str) -> Principal | None:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT principal_id, display_name, principal_type, enabled, created_at, "
                "updated_at, created_by, revision "
                "FROM modelops_state.security_principals WHERE principal_id=%s",
                (principal_id,),
            )
            row = cursor.fetchone()
        return _principal_from_row(row) if row else None

    def list_principals(self, *, offset: int = 0, limit: int = 50) -> list[Principal]:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT principal_id, display_name, principal_type, enabled, created_at, "
                "updated_at, created_by, revision "
                "FROM modelops_state.security_principals ORDER BY created_at, principal_id "
                "LIMIT %s OFFSET %s",
                (limit, offset),
            )
            rows = cursor.fetchall()
        return [_principal_from_row(row) for row in rows]

    def update_principal(
        self,
        principal_id: str,
        *,
        enabled: bool | None = None,
        display_name: str | None = None,
        expected_revision: int | None = None,
    ) -> Principal:
        current = self.get_principal(principal_id)
        if current is None:
            raise IdentityNotFoundError("Principal was not found.")
        revision = expected_revision if expected_revision is not None else current.revision
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "UPDATE modelops_state.security_principals SET display_name=%s, enabled=%s, "
                "updated_at=%s, revision=revision+1 "
                "WHERE principal_id=%s AND revision=%s",
                (
                    display_name if display_name is not None else current.display_name,
                    enabled if enabled is not None else current.enabled,
                    _now(),
                    principal_id,
                    revision,
                ),
            )
            if cursor.rowcount != 1:
                raise OptimisticConcurrencyError("Principal changed; retry with a fresh revision.")
        result = self.get_principal(principal_id)
        if result is None:
            raise IdentityNotFoundError("Principal was not found.")
        return result

    def get_credential(self, credential_id: str) -> CredentialRecord | None:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT credential_id, principal_id, secret_hash, hash_algorithm, created_at, "
                "expires_at, last_used_at, revoked_at, rotated_from, description "
                "FROM modelops_state.security_credentials WHERE credential_id=%s",
                (credential_id,),
            )
            row = cursor.fetchone()
        return _credential_from_row(row) if row else None

    def list_credentials(self, principal_id: str) -> list[CredentialRecord]:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT credential_id, principal_id, secret_hash, hash_algorithm, created_at, "
                "expires_at, last_used_at, revoked_at, rotated_from, description "
                "FROM modelops_state.security_credentials WHERE principal_id=%s "
                "ORDER BY created_at, credential_id",
                (principal_id,),
            )
            rows = cursor.fetchall()
        return [_credential_from_row(row) for row in rows]

    def create_credential(self, credential: CredentialRecord) -> CredentialRecord:
        try:
            with self.pool.connection() as connection, connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO modelops_state.security_credentials"
                    " (credential_id, principal_id, secret_hash, hash_algorithm, created_at, "
                    "expires_at, last_used_at, revoked_at, rotated_from, description)"
                    " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (
                        credential.credential_id,
                        credential.principal_id,
                        credential.secret_hash,
                        credential.hash_algorithm,
                        credential.created_at,
                        credential.expires_at,
                        credential.last_used_at,
                        credential.revoked_at,
                        credential.rotated_from,
                        credential.description,
                    ),
                )
        except Exception as exc:
            raise CredentialAlreadyExistsError("Credential could not be created.") from exc
        return credential

    def touch_credential(self, credential_id: str) -> None:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "UPDATE modelops_state.security_credentials SET last_used_at=%s "
                "WHERE credential_id=%s",
                (_now(), credential_id),
            )

    def revoke_credential(self, credential_id: str) -> CredentialRecord:
        current = self.get_credential(credential_id)
        if current is None:
            raise IdentityNotFoundError("Credential was not found.")
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "UPDATE modelops_state.security_credentials SET revoked_at=COALESCE(revoked_at,%s) "
                "WHERE credential_id=%s",
                (_now(), credential_id),
            )
        result = self.get_credential(credential_id)
        if result is None:
            raise IdentityNotFoundError("Credential was not found.")
        return result

    def add_role(self, principal_id: str, assignment: RoleAssignment) -> None:
        if self.get_principal(principal_id) is None:
            raise IdentityNotFoundError("Principal was not found.")
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO modelops_state.security_role_assignments"
                "(principal_id, role_id, scopes, created_at) "
                "VALUES (%s,%s,%s::jsonb,%s) ON CONFLICT(principal_id, role_id) "
                "DO UPDATE SET scopes=excluded.scopes",
                (principal_id, assignment.role_id, json.dumps(list(assignment.scopes)), _now()),
            )

    def remove_role(self, principal_id: str, role_id: str) -> None:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM modelops_state.security_role_assignments "
                "WHERE principal_id=%s AND role_id=%s",
                (principal_id, role_id),
            )

    def list_role_assignments(self, principal_id: str) -> list[RoleAssignment]:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT role_id, scopes FROM modelops_state.security_role_assignments "
                "WHERE principal_id=%s ORDER BY role_id",
                (principal_id,),
            )
            rows = cursor.fetchall()
        return [RoleAssignment(str(row[0]), tuple(row[1] or [])) for row in rows]

    def count_enabled_administrators(self) -> int:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) FROM modelops_state.security_principals p "
                "JOIN modelops_state.security_role_assignments a "
                "ON a.principal_id=p.principal_id WHERE p.enabled=true "
                "AND a.role_id='administrator'"
            )
            row = cursor.fetchone()
        return int(row[0]) if row else 0

    def healthcheck(self) -> bool:
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return True


def initialize_identity_schema(pool: PostgresConnectionPool) -> None:
    with pool.connection() as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS modelops_state.security_schema_version (
                version INTEGER PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE TABLE IF NOT EXISTS modelops_state.security_principals (
                principal_id TEXT PRIMARY KEY, display_name TEXT NOT NULL,
                principal_type TEXT NOT NULL,
                enabled BOOLEAN NOT NULL DEFAULT true, created_at TIMESTAMPTZ NOT NULL,
                updated_at TIMESTAMPTZ NOT NULL, created_by TEXT, revision BIGINT NOT NULL DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS modelops_state.security_credentials (
                credential_id TEXT PRIMARY KEY, principal_id TEXT NOT NULL
                REFERENCES modelops_state.security_principals(principal_id),
                secret_hash TEXT NOT NULL, hash_algorithm TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL,
                expires_at TIMESTAMPTZ, last_used_at TIMESTAMPTZ, revoked_at TIMESTAMPTZ,
                rotated_from TEXT, description TEXT
            );
            CREATE TABLE IF NOT EXISTS modelops_state.security_roles (
                role_id TEXT PRIMARY KEY, display_name TEXT NOT NULL, permissions JSONB NOT NULL,
                version INTEGER NOT NULL, builtin BOOLEAN NOT NULL DEFAULT true
            );
            CREATE TABLE IF NOT EXISTS modelops_state.security_role_assignments (
                principal_id TEXT NOT NULL
                REFERENCES modelops_state.security_principals(principal_id),
                role_id TEXT NOT NULL REFERENCES modelops_state.security_roles(role_id),
                scopes JSONB NOT NULL DEFAULT '[]'::jsonb, created_at TIMESTAMPTZ NOT NULL,
                PRIMARY KEY(principal_id, role_id)
            );
            CREATE INDEX IF NOT EXISTS security_credentials_principal_idx
                ON modelops_state.security_credentials(principal_id);
            CREATE INDEX IF NOT EXISTS security_credentials_active_idx
                ON modelops_state.security_credentials(revoked_at, expires_at);
            CREATE INDEX IF NOT EXISTS security_principals_enabled_idx
                ON modelops_state.security_principals(enabled);
            CREATE INDEX IF NOT EXISTS security_role_assignments_role_idx
                ON modelops_state.security_role_assignments(role_id, principal_id);
            INSERT INTO modelops_state.security_schema_version(version) VALUES (1)
                ON CONFLICT DO NOTHING;
            """
        )
