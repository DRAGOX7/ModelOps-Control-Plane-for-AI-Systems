from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from modelops.core.config import get_settings
from modelops.security.credentials import (
    generate_api_credential,
    parse_api_key,
    verify_api_secret,
)
from modelops.security.errors import FinalAdministratorProtectionError, PermissionDeniedError
from modelops.security.identities import (
    AuthorizationRequest,
    Principal,
    PrincipalType,
    ResourceScope,
    RoleAssignment,
)
from modelops.security.permissions import ALL_PERMISSIONS, Permission
from modelops.security.policies import evaluate_authorization
from modelops.security.repository import SQLiteIdentityRepository
from modelops.security.roles import BUILTIN_ROLES
from modelops.security.service import IdentityService
from modelops.serving.app import app
from modelops.serving.job_composition import shutdown_job_service
from modelops.serving.rate_limit import rate_limiter
from modelops.serving.security_composition import reset_authorization_service
from modelops.serving.state_composition import reset_state_components


def test_permission_registry_and_builtin_roles_are_stable() -> None:
    assert len({permission.value for permission in Permission}) == len(Permission)
    assert {role.role_id for role in BUILTIN_ROLES} == {
        "viewer",
        "operator",
        "model_reviewer",
        "model_approver",
        "administrator",
        "deployment_operator",
        "service_account",
    }
    assert (
        next(role for role in BUILTIN_ROLES if role.role_id == "administrator").permissions
        == ALL_PERMISSIONS
    )
    assert Permission.JOBS_CREATE in next(
        role.permissions for role in BUILTIN_ROLES if role.role_id == "operator"
    )


def test_api_key_is_scrypt_hashed_and_plaintext_is_not_in_record() -> None:
    generated = generate_api_credential("principal-1")
    parsed = parse_api_key(generated.plaintext_key)
    assert parsed is not None
    credential_id, secret = parsed
    assert credential_id == generated.record.credential_id
    assert verify_api_secret(secret, generated.record.secret_hash)
    assert generated.plaintext_key not in generated.record.secret_hash
    assert "sha256" not in generated.record.hash_algorithm


def test_scope_matching_is_explicit_and_malformed_scopes_fail() -> None:
    assert ResourceScope.parse("model:*").matches("model", "baseline-classifier")
    assert ResourceScope.parse("model:baseline-classifier").matches("model", "baseline-classifier")
    assert ResourceScope.parse("job:owned").matches(
        "job", "job-1", owner_id="principal-1", principal_id="principal-1"
    )
    with pytest.raises(ValueError):
        ResourceScope.parse("model")
    with pytest.raises(ValueError):
        ResourceScope.parse("model:bad scope")


def test_default_deny_and_resource_scope_decisions() -> None:
    principal = Principal("p-1", "Operator", PrincipalType.HUMAN)
    decision = evaluate_authorization(
        request=AuthorizationRequest(principal, Permission.JOBS_READ, "job", "job-2", "p-1"),
        assignments=(RoleAssignment("viewer", ("job:owned",)),),
    )
    assert decision.allowed is True
    denied = evaluate_authorization(
        request=AuthorizationRequest(principal, Permission.JOBS_CREATE),
        assignments=(RoleAssignment("viewer"),),
    )
    assert denied.allowed is False
    assert denied.reason_code == "PERMISSION_DENIED"


def test_sqlite_identity_lifecycle_and_final_admin_protection(tmp_path: Path) -> None:
    service = IdentityService(SQLiteIdentityRepository(tmp_path / "identity.sqlite3"))
    generated = service.bootstrap_administrator(display_name="Alice")
    principal = service.repository.get_principal(generated.record.principal_id)
    assert principal is not None
    assert service.repository.count_enabled_administrators() == 1
    with pytest.raises(FinalAdministratorProtectionError):
        service.update_principal(principal.principal_id, enabled=False)

    service_principal = service.create_principal(
        display_name="CI",
        principal_type=PrincipalType.SERVICE,
        created_by=principal.principal_id,
    )
    with pytest.raises(PermissionDeniedError):
        service.assign_role(
            principal_id=service_principal.principal_id,
            role_id="model_approver",
            scopes=(),
            actor_principal_id=principal.principal_id,
        )
    rotated = service.rotate_credential(generated.record.credential_id)
    revoked = service.repository.get_credential(generated.record.credential_id)
    assert revoked is not None
    assert revoked.revoked_at is not None
    assert rotated.plaintext_key != generated.plaintext_key


def test_postgres_identity_repository_uses_shared_qualified_state_schema() -> None:
    source = Path("src/modelops/security/repository.py").read_text(encoding="utf-8")
    assert "modelops_state.security_principals" in source
    assert "modelops_state.security_credentials" in source
    assert "modelops_state.security_role_assignments" in source
    assert "initialize_identity_schema" in source
    assert "%(principal_id)s" in source or "%s" in source
    assert "secret_hash" in source
    assert "plaintext_key" not in source


def test_identity_admin_api_returns_plaintext_key_once_and_hides_it_afterward(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("MODELOPS_AUTH_MODE", "identity")
    monkeypatch.setenv("MODELOPS_IDENTITY_BOOTSTRAP_MODE", "true")
    monkeypatch.setenv("MODELOPS_JOB_STORE_PATH", str(tmp_path / "jobs.sqlite3"))
    monkeypatch.setenv("MODELOPS_PROMOTION_STORE_PATH", str(tmp_path / "promotions.sqlite3"))
    monkeypatch.setenv("MODELOPS_AUDIT_LOG_PATH", str(tmp_path / "audit.jsonl"))
    get_settings.cache_clear()
    reset_authorization_service()
    reset_state_components()
    shutdown_job_service()
    rate_limiter.reset()
    try:
        repository = SQLiteIdentityRepository(tmp_path / "jobs.sqlite3")
        admin = IdentityService(repository).bootstrap_administrator(display_name="Admin")
        with TestClient(app) as client:
            headers = {"X-API-Key": admin.plaintext_key}
            created = client.post(
                "/v1/admin/principals",
                headers=headers,
                json={"display_name": "Operator", "principal_type": "human", "role_id": "operator"},
            )
            assert created.status_code == 200
            principal_id = created.json()["principal_id"]
            issued = client.post(
                f"/v1/admin/principals/{principal_id}/credentials",
                headers=headers,
                json={"description": "test credential"},
            )
            assert issued.status_code == 200
            plaintext = issued.json()["plaintext_key"]
            assert plaintext.startswith("mops_")
            loaded = client.get(f"/v1/admin/principals/{principal_id}", headers=headers)
            assert loaded.status_code == 200
            assert plaintext not in loaded.text
            assert "secret_hash" not in loaded.text
            forbidden = client.get("/v1/admin/roles", headers={"X-API-Key": plaintext})
            assert forbidden.status_code == 403
            assert client.get("/v1/metadata").status_code == 200
    finally:
        shutdown_job_service()
        reset_authorization_service()
        reset_state_components()
        rate_limiter.reset()
        get_settings.cache_clear()
