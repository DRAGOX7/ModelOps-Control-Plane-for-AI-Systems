"""Immutable identity and authorization value objects."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum

from modelops.security.permissions import Permission


class PrincipalType(str, Enum):
    HUMAN = "human"
    SERVICE = "service"
    SYSTEM = "system"


@dataclass(frozen=True)
class Principal:
    principal_id: str
    display_name: str
    principal_type: PrincipalType
    enabled: bool = True
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    created_by: str | None = None
    revision: int = 1


@dataclass(frozen=True)
class RoleAssignment:
    role_id: str
    scopes: tuple[str, ...] = ()


@dataclass(frozen=True)
class CredentialRecord:
    credential_id: str
    principal_id: str
    secret_hash: str
    hash_algorithm: str
    created_at: str
    expires_at: str | None = None
    last_used_at: str | None = None
    revoked_at: str | None = None
    rotated_from: str | None = None
    description: str | None = None


@dataclass(frozen=True)
class SecurityContext:
    principal: Principal
    credential: CredentialRecord | None
    roles: tuple[RoleAssignment, ...]
    auth_mode: str
    legacy: bool = False

    @property
    def principal_id(self) -> str:
        return self.principal.principal_id

    @property
    def actor_label(self) -> str:
        if self.credential is None:
            return f"principal:{self.principal.principal_id}"
        return f"principal:{self.principal.principal_id};credential:{self.credential.credential_id}"


@dataclass(frozen=True)
class ResourceScope:
    resource_type: str
    resource_id: str

    @classmethod
    def parse(cls, value: str) -> ResourceScope:
        allowed = {"model", "job", "promotion_decision", "audit_log", "system"}
        if not value or value.count(":") != 1:
            raise ValueError("Resource scope must use resource_type:resource_id format.")
        resource_type, resource_id = value.split(":", 1)
        if (
            resource_type not in allowed
            or not resource_id
            or any(character.isspace() for character in resource_id)
        ):
            raise ValueError("Resource scope is malformed or unsupported.")
        if ":" in resource_id or (resource_id == "owned" and resource_type != "job"):
            raise ValueError("Resource scope is malformed or unsupported.")
        return cls(resource_type, resource_id)

    def matches(
        self,
        resource_type: str,
        resource_id: str,
        *,
        owner_id: str | None = None,
        principal_id: str | None = None,
    ) -> bool:
        if self.resource_type != resource_type:
            return False
        if self.resource_id == "*":
            return True
        if self.resource_id == "owned":
            return resource_type == "job" and owner_id is not None and owner_id == principal_id
        return self.resource_id == resource_id


@dataclass(frozen=True)
class AuthorizationRequest:
    principal: Principal
    permission: Permission
    resource_type: str = "system"
    resource_id: str = "*"
    owner_id: str | None = None


@dataclass(frozen=True)
class AuthorizationDecision:
    allowed: bool
    reason_code: str
    permission: Permission
    principal_id: str
