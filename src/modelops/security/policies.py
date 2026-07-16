"""Explicit permission and resource-scope policy evaluation."""

from modelops.security.identities import (
    AuthorizationDecision,
    AuthorizationRequest,
    ResourceScope,
    RoleAssignment,
)
from modelops.security.permissions import Permission
from modelops.security.roles import BUILTIN_ROLE_MAP


def evaluate_authorization(
    request: AuthorizationRequest,
    assignments: tuple[RoleAssignment, ...],
    *,
    role_lookup: dict[str, frozenset[Permission]] | None = None,
) -> AuthorizationDecision:
    permissions = role_lookup or {key: role.permissions for key, role in BUILTIN_ROLE_MAP.items()}
    has_permission = False
    for assignment in assignments:
        role_permissions = permissions.get(assignment.role_id, frozenset())
        if request.permission not in role_permissions:
            continue
        has_permission = True
        if not assignment.scopes:
            return AuthorizationDecision(
                True, "ALLOWED", request.permission, request.principal.principal_id
            )
        for raw_scope in assignment.scopes:
            try:
                scope = ResourceScope.parse(raw_scope)
            except ValueError:
                continue
            if scope.matches(
                request.resource_type,
                request.resource_id,
                owner_id=request.owner_id,
                principal_id=request.principal.principal_id,
            ):
                return AuthorizationDecision(
                    True, "ALLOWED", request.permission, request.principal.principal_id
                )
    reason = "RESOURCE_SCOPE_DENIED" if has_permission else "PERMISSION_DENIED"
    return AuthorizationDecision(False, reason, request.permission, request.principal.principal_id)
