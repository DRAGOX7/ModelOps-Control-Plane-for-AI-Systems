"""Protected identity and credential administration endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request
from pydantic import BaseModel, Field

from modelops.audit.logger import write_audit_event
from modelops.security.errors import (
    CredentialAlreadyExistsError,
    FinalAdministratorProtectionError,
    IdentityError,
    IdentityNotFoundError,
    PermissionDeniedError,
)
from modelops.security.identities import (
    CredentialRecord,
    Principal,
    PrincipalType,
    SecurityContext,
)
from modelops.security.permissions import Permission
from modelops.security.service import IdentityService
from modelops.serving.auth import require_permission
from modelops.serving.errors import api_error
from modelops.serving.metrics import record_identity_credential_event
from modelops.serving.security_composition import get_identity_service

router = APIRouter(prefix="/v1/admin")
IdentityReadDependency = Depends(require_permission(Permission.ADMIN_IDENTITY_READ))
IdentityWriteDependency = Depends(require_permission(Permission.ADMIN_IDENTITY_WRITE))
RoleReadDependency = Depends(require_permission(Permission.ADMIN_ROLE_READ))
RoleWriteDependency = Depends(require_permission(Permission.ADMIN_ROLE_WRITE))


class PrincipalCreateRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=200)
    principal_type: PrincipalType = PrincipalType.HUMAN
    role_id: str | None = Field(default=None, min_length=1, max_length=100)


class PrincipalUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=200)
    enabled: bool | None = None
    expected_revision: int | None = Field(default=None, ge=1)


class CredentialCreateRequest(BaseModel):
    description: str | None = Field(default=None, max_length=200)
    expires_at: str | None = None


class RoleAssignmentRequest(BaseModel):
    role_id: str = Field(min_length=1, max_length=100)
    scopes: list[str] = Field(default_factory=list, max_length=20)


class CredentialResponse(BaseModel):
    credential_id: str
    principal_id: str
    hash_algorithm: str
    created_at: str
    expires_at: str | None
    last_used_at: str | None
    revoked_at: str | None
    rotated_from: str | None
    description: str | None
    plaintext_key: str | None = None


class PrincipalResponse(BaseModel):
    principal_id: str
    display_name: str
    principal_type: PrincipalType
    enabled: bool
    created_at: str
    updated_at: str
    created_by: str | None
    revision: int
    roles: list[str]
    credentials: list[CredentialResponse] = Field(default_factory=list)


class PrincipalListResponse(BaseModel):
    principals: list[PrincipalResponse]
    offset: int
    limit: int


class RoleResponse(BaseModel):
    role_id: str
    display_name: str
    permissions: list[str]
    version: int
    builtin: bool


class RoleListResponse(BaseModel):
    roles: list[RoleResponse]


def _service() -> IdentityService:
    return get_identity_service()


def _actor(request: Request) -> str | None:
    context = getattr(request.state, "security_context", None)
    return context.principal_id if isinstance(context, SecurityContext) else None


def _credential_response(
    record: CredentialRecord,
    *,
    plaintext_key: str | None = None,
) -> CredentialResponse:
    return CredentialResponse(
        credential_id=record.credential_id,
        principal_id=record.principal_id,
        hash_algorithm=record.hash_algorithm,
        created_at=record.created_at,
        expires_at=record.expires_at,
        last_used_at=record.last_used_at,
        revoked_at=record.revoked_at,
        rotated_from=record.rotated_from,
        description=record.description,
        plaintext_key=plaintext_key,
    )


def _principal_response(
    principal: Principal,
    *,
    service: IdentityService,
    plaintext_key: str | None = None,
) -> PrincipalResponse:
    credentials = [
        _credential_response(record)
        for record in service.repository.list_credentials(principal.principal_id)
    ]
    if plaintext_key is not None and credentials:
        credentials[-1] = credentials[-1].model_copy(update={"plaintext_key": plaintext_key})
    return PrincipalResponse(
        principal_id=principal.principal_id,
        display_name=principal.display_name,
        principal_type=principal.principal_type,
        enabled=principal.enabled,
        created_at=principal.created_at,
        updated_at=principal.updated_at,
        created_by=principal.created_by,
        revision=principal.revision,
        roles=[
            assignment.role_id
            for assignment in service.repository.list_role_assignments(principal.principal_id)
        ],
        credentials=credentials,
    )


@router.post(
    "/principals", response_model=PrincipalResponse, dependencies=[IdentityWriteDependency]
)
def create_principal(request: Request, body: PrincipalCreateRequest) -> PrincipalResponse:
    service = _service()
    try:
        principal = service.create_principal(
            display_name=body.display_name,
            principal_type=body.principal_type,
            created_by=_actor(request),
            role_id=body.role_id,
        )
    except IdentityError as exc:
        raise api_error(409, "IDENTITY_OPERATION_FAILED", str(exc)) from exc
    write_audit_event(
        event_type="PRINCIPAL_CREATED",
        actor_key_label=f"principal:{_actor(request)}",
        status="succeeded",
        metadata={
            "principal_id": principal.principal_id,
            "principal_type": principal.principal_type.value,
        },
    )
    return _principal_response(principal, service=service)


@router.get(
    "/principals", response_model=PrincipalListResponse, dependencies=[IdentityReadDependency]
)
def list_principals(
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> PrincipalListResponse:
    service = _service()
    principals = service.repository.list_principals(offset=offset, limit=limit)
    return PrincipalListResponse(
        principals=[_principal_response(principal, service=service) for principal in principals],
        offset=offset,
        limit=limit,
    )


@router.get(
    "/principals/{principal_id}",
    response_model=PrincipalResponse,
    dependencies=[IdentityReadDependency],
)
def get_principal(principal_id: str = Path(min_length=1, max_length=100)) -> PrincipalResponse:
    service = _service()
    principal = service.repository.get_principal(principal_id)
    if principal is None:
        raise api_error(404, "IDENTITY_NOT_FOUND", "Principal was not found.")
    return _principal_response(principal, service=service)


@router.patch(
    "/principals/{principal_id}",
    response_model=PrincipalResponse,
    dependencies=[IdentityWriteDependency],
)
def update_principal(
    principal_id: str,
    body: PrincipalUpdateRequest,
) -> PrincipalResponse:
    service = _service()
    try:
        principal = service.update_principal(
            principal_id,
            enabled=body.enabled,
            display_name=body.display_name,
            expected_revision=body.expected_revision,
        )
    except FinalAdministratorProtectionError as exc:
        raise api_error(409, "FINAL_ADMIN_PROTECTION", str(exc)) from exc
    except IdentityError as exc:
        raise api_error(409, "IDENTITY_OPERATION_FAILED", str(exc)) from exc
    return _principal_response(principal, service=service)


@router.post(
    "/principals/{principal_id}/credentials",
    response_model=CredentialResponse,
    dependencies=[IdentityWriteDependency],
)
def create_credential(
    principal_id: str,
    body: CredentialCreateRequest,
) -> CredentialResponse:
    service = _service()
    try:
        generated = service.issue_credential(
            principal_id,
            description=body.description,
            expires_at=body.expires_at,
        )
    except (IdentityError, CredentialAlreadyExistsError) as exc:
        raise api_error(409, "IDENTITY_OPERATION_FAILED", str(exc)) from exc
    write_audit_event(
        event_type="CREDENTIAL_CREATED",
        actor_key_label="identity-admin",
        status="succeeded",
        metadata={"credential_id": generated.record.credential_id, "principal_id": principal_id},
    )
    record_identity_credential_event("created")
    return _credential_response(generated.record, plaintext_key=generated.plaintext_key)


@router.post(
    "/credentials/{credential_id}/revoke",
    response_model=CredentialResponse,
    dependencies=[IdentityWriteDependency],
)
def revoke_credential(credential_id: str) -> CredentialResponse:
    try:
        record = _service().revoke_credential(credential_id)
    except IdentityNotFoundError as exc:
        raise api_error(404, "IDENTITY_NOT_FOUND", str(exc)) from exc
    write_audit_event(
        event_type="CREDENTIAL_REVOKED",
        actor_key_label="identity-admin",
        status="succeeded",
        metadata={"credential_id": credential_id},
    )
    record_identity_credential_event("revoked")
    return _credential_response(record)


@router.post(
    "/credentials/{credential_id}/rotate",
    response_model=CredentialResponse,
    dependencies=[IdentityWriteDependency],
)
def rotate_credential(credential_id: str) -> CredentialResponse:
    try:
        generated = _service().rotate_credential(credential_id)
    except IdentityNotFoundError as exc:
        raise api_error(404, "IDENTITY_NOT_FOUND", str(exc)) from exc
    write_audit_event(
        event_type="CREDENTIAL_ROTATED",
        actor_key_label="identity-admin",
        status="succeeded",
        metadata={
            "credential_id": generated.record.credential_id,
            "rotated_from": credential_id,
            "principal_id": generated.record.principal_id,
        },
    )
    write_audit_event(
        event_type="CREDENTIAL_REVOKED",
        actor_key_label="identity-admin",
        status="succeeded",
        metadata={"credential_id": credential_id, "rotated_by": generated.record.credential_id},
    )
    record_identity_credential_event("rotated")
    record_identity_credential_event("revoked")
    return _credential_response(generated.record, plaintext_key=generated.plaintext_key)


@router.post("/principals/{principal_id}/roles", dependencies=[RoleWriteDependency])
def assign_role(
    request: Request, principal_id: str, body: RoleAssignmentRequest
) -> dict[str, object]:
    try:
        _service().assign_role(
            principal_id=principal_id,
            role_id=body.role_id,
            scopes=tuple(body.scopes),
            actor_principal_id=_actor(request),
        )
    except PermissionDeniedError as exc:
        raise api_error(403, "PERMISSION_DENIED", str(exc)) from exc
    except IdentityError as exc:
        raise api_error(409, "IDENTITY_OPERATION_FAILED", str(exc)) from exc
    write_audit_event(
        event_type="ROLE_ASSIGNED",
        actor_key_label="identity-admin",
        status="succeeded",
        metadata={"principal_id": principal_id, "role_id": body.role_id},
    )
    record_identity_credential_event("role_assigned")
    return {"principal_id": principal_id, "role_id": body.role_id, "scopes": body.scopes}


@router.delete("/principals/{principal_id}/roles/{role_id}", dependencies=[RoleWriteDependency])
def remove_role(principal_id: str, role_id: str) -> dict[str, object]:
    try:
        _service().remove_role(principal_id=principal_id, role_id=role_id)
    except FinalAdministratorProtectionError as exc:
        raise api_error(409, "FINAL_ADMIN_PROTECTION", str(exc)) from exc
    except IdentityError as exc:
        raise api_error(409, "IDENTITY_OPERATION_FAILED", str(exc)) from exc
    write_audit_event(
        event_type="ROLE_REMOVED",
        actor_key_label="identity-admin",
        status="succeeded",
        metadata={"principal_id": principal_id, "role_id": role_id},
    )
    record_identity_credential_event("role_removed")
    return {"principal_id": principal_id, "role_id": role_id, "removed": True}


@router.get("/roles", response_model=RoleListResponse, dependencies=[RoleReadDependency])
def list_roles() -> RoleListResponse:
    roles = _service().list_roles()
    return RoleListResponse(
        roles=[
            RoleResponse(
                role_id=role.role_id,
                display_name=role.display_name,
                permissions=sorted(permission.value for permission in role.permissions),
                version=role.version,
                builtin=role.builtin,
            )
            for role in roles
        ]
    )
