"""Identity lifecycle service with safe credential and administrator controls."""

from __future__ import annotations

from uuid import uuid4

from modelops.security.credentials import GeneratedCredential, generate_api_credential
from modelops.security.errors import (
    FinalAdministratorProtectionError,
    IdentityNotFoundError,
    PermissionDeniedError,
)
from modelops.security.identities import (
    CredentialRecord,
    Principal,
    PrincipalType,
    RoleAssignment,
)
from modelops.security.repository import IdentityRepository
from modelops.security.roles import BUILTIN_ROLES, RoleDefinition


class IdentityService:
    def __init__(self, repository: IdentityRepository) -> None:
        self.repository = repository
        for role in BUILTIN_ROLES:
            self.repository.ensure_role(role)

    def create_principal(
        self,
        *,
        display_name: str,
        principal_type: PrincipalType,
        created_by: str | None,
        role_id: str | None = None,
    ) -> Principal:
        normalized_name = display_name.strip()
        if not normalized_name:
            raise ValueError("Principal display name must not be empty.")
        principal = Principal(
            principal_id=uuid4().hex,
            display_name=normalized_name,
            principal_type=principal_type,
            created_by=created_by,
        )
        self.repository.create_principal(principal)
        if role_id:
            self.assign_role(
                principal_id=principal.principal_id,
                role_id=role_id,
                scopes=(),
                actor_principal_id=created_by,
            )
        return principal

    def issue_credential(
        self,
        principal_id: str,
        *,
        description: str | None = None,
        expires_at: str | None = None,
        rotated_from: str | None = None,
    ) -> GeneratedCredential:
        if self.repository.get_principal(principal_id) is None:
            raise IdentityNotFoundError("Principal was not found.")
        generated = generate_api_credential(
            principal_id,
            description=description,
            expires_at=expires_at,
            rotated_from=rotated_from,
        )
        self.repository.create_credential(generated.record)
        return generated

    def rotate_credential(
        self, credential_id: str, *, expires_at: str | None = None
    ) -> GeneratedCredential:
        current = self.repository.get_credential(credential_id)
        if current is None:
            raise IdentityNotFoundError("Credential was not found.")
        generated = self.issue_credential(
            current.principal_id,
            description=current.description,
            expires_at=expires_at,
            rotated_from=current.credential_id,
        )
        self.repository.revoke_credential(credential_id)
        return generated

    def revoke_credential(self, credential_id: str) -> CredentialRecord:
        return self.repository.revoke_credential(credential_id)

    def update_principal(
        self,
        principal_id: str,
        *,
        enabled: bool | None = None,
        display_name: str | None = None,
        expected_revision: int | None = None,
    ) -> Principal:
        current = self.repository.get_principal(principal_id)
        if current is None:
            raise IdentityNotFoundError("Principal was not found.")
        if enabled is False and self._has_administrator_role(principal_id):
            self._protect_final_administrator(principal_id)
        return self.repository.update_principal(
            principal_id,
            enabled=enabled,
            display_name=display_name.strip() if display_name is not None else None,
            expected_revision=expected_revision,
        )

    def assign_role(
        self,
        *,
        principal_id: str,
        role_id: str,
        scopes: tuple[str, ...],
        actor_principal_id: str | None,
    ) -> None:
        if self.repository.get_principal(principal_id) is None:
            raise IdentityNotFoundError("Principal was not found.")
        role = self.repository.get_role(role_id)
        if role is None:
            raise IdentityNotFoundError("Role was not found.")
        from modelops.security.identities import ResourceScope

        for raw_scope in scopes:
            ResourceScope.parse(raw_scope)
        target = self.repository.get_principal(principal_id)
        if (
            target is not None
            and target.principal_type == PrincipalType.SERVICE
            and role_id in {"administrator", "model_approver"}
        ):
            raise PermissionDeniedError(
                "Service accounts cannot receive approval authority by default."
            )
        if actor_principal_id == principal_id and role_id == "administrator":
            raise PermissionDeniedError(
                "Self-assignment of administrator authority is not allowed."
            )
        self.repository.add_role(principal_id, RoleAssignment(role_id, scopes))

    def remove_role(self, *, principal_id: str, role_id: str) -> None:
        if role_id == "administrator" and self._has_administrator_role(principal_id):
            self._protect_final_administrator(principal_id)
        self.repository.remove_role(principal_id, role_id)

    def list_roles(self) -> list[RoleDefinition]:
        return self.repository.list_roles()

    def bootstrap_administrator(
        self, *, display_name: str, created_by: str | None = None
    ) -> GeneratedCredential:
        if self.repository.count_enabled_administrators() > 0:
            raise PermissionDeniedError("An enabled administrator already exists.")
        principal = self.create_principal(
            display_name=display_name,
            principal_type=PrincipalType.HUMAN,
            created_by=created_by,
        )
        self.repository.add_role(principal.principal_id, RoleAssignment("administrator"))
        return self.issue_credential(principal.principal_id, description="bootstrap administrator")

    def _has_administrator_role(self, principal_id: str) -> bool:
        return any(
            assignment.role_id == "administrator"
            for assignment in self.repository.list_role_assignments(principal_id)
        )

    def _protect_final_administrator(self, principal_id: str) -> None:
        if self.repository.count_enabled_administrators() <= 1:
            raise FinalAdministratorProtectionError(
                "The final enabled administrator cannot be disabled or removed."
            )


def safe_credential_metadata(record: CredentialRecord) -> dict[str, str | None]:
    """Return metadata safe for API responses; never include the stored hash."""
    return {
        "credential_id": record.credential_id,
        "principal_id": record.principal_id,
        "hash_algorithm": record.hash_algorithm,
        "created_at": record.created_at,
        "expires_at": record.expires_at,
        "last_used_at": record.last_used_at,
        "revoked_at": record.revoked_at,
        "rotated_from": record.rotated_from,
        "description": record.description,
    }
