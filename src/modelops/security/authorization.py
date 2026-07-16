"""Central authentication and authorization service."""

from __future__ import annotations

from datetime import datetime, timezone

from modelops.security.credentials import parse_api_key, verify_api_secret
from modelops.security.errors import InvalidCredentialError
from modelops.security.identities import (
    AuthorizationDecision,
    AuthorizationRequest,
    Principal,
    PrincipalType,
    RoleAssignment,
    SecurityContext,
)
from modelops.security.permissions import Permission
from modelops.security.policies import evaluate_authorization
from modelops.security.repository import IdentityRepository
from modelops.security.roles import BUILTIN_ROLES


class AuthorizationService:
    def __init__(self, repository: IdentityRepository) -> None:
        self.repository = repository
        for role in BUILTIN_ROLES:
            self.repository.ensure_role(role)

    def authenticate(self, api_key: str | None, *, auth_mode: str) -> SecurityContext:
        parsed = parse_api_key(api_key)
        if parsed is None:
            raise InvalidCredentialError("Credential format is invalid.")
        credential_id, secret = parsed
        credential = self.repository.get_credential(credential_id)
        if credential is None or credential.revoked_at is not None:
            raise InvalidCredentialError("Credential is invalid.")
        if credential.expires_at and _is_expired(credential.expires_at):
            raise InvalidCredentialError("Credential is expired.")
        if not verify_api_secret(secret, credential.secret_hash):
            raise InvalidCredentialError("Credential is invalid.")
        principal = self.repository.get_principal(credential.principal_id)
        if principal is None or not principal.enabled:
            raise InvalidCredentialError("Credential is invalid.")
        self.repository.touch_credential(credential_id)
        return SecurityContext(
            principal=principal,
            credential=credential,
            roles=tuple(self.repository.list_role_assignments(principal.principal_id)),
            auth_mode=auth_mode,
        )

    def decide(
        self,
        context: SecurityContext,
        permission: Permission,
        *,
        resource_type: str = "system",
        resource_id: str = "*",
        owner_id: str | None = None,
    ) -> AuthorizationDecision:
        role_lookup = {role.role_id: role.permissions for role in self.repository.list_roles()}
        return evaluate_authorization(
            AuthorizationRequest(
                principal=context.principal,
                permission=permission,
                resource_type=resource_type,
                resource_id=resource_id,
                owner_id=owner_id,
            ),
            context.roles,
            role_lookup=role_lookup,
        )


def _is_expired(value: str) -> bool:
    try:
        parsed = datetime.fromisoformat(value).astimezone(timezone.utc)
    except ValueError:
        return True
    return parsed <= datetime.now(timezone.utc)


def legacy_context(kind: str, *, auth_mode: str) -> SecurityContext:
    role_id = "administrator" if kind == "admin" else "operator"
    principal = Principal(
        principal_id=f"legacy-{kind}",
        display_name=f"Legacy {kind} key",
        principal_type=PrincipalType.SERVICE,
    )
    return SecurityContext(
        principal=principal,
        credential=None,
        roles=(RoleAssignment(role_id=role_id),),
        auth_mode=auth_mode,
        legacy=True,
    )
