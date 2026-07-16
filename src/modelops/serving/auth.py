from __future__ import annotations

import hmac
from collections.abc import Callable
from typing import Annotated

from fastapi import Header, HTTPException, Request

from modelops.audit.logger import write_audit_event
from modelops.core.config import get_settings
from modelops.security.authorization import legacy_context
from modelops.security.errors import InvalidCredentialError
from modelops.security.identities import SecurityContext
from modelops.security.permissions import Permission
from modelops.serving.errors import (
    authentication_failed_error,
    authentication_required_error,
    authorization_failed_error,
    invalid_credential_error,
    permission_denied_error,
)
from modelops.serving.metrics import (
    record_authentication_attempt,
    record_authorization_decision,
    record_legacy_auth_usage,
)
from modelops.serving.rate_limit import rate_limiter
from modelops.serving.security_composition import get_authorization_service

ApiKeyHeader = Annotated[str | None, Header(alias="X-API-Key")]


def _matches_configured_key(provided_key: str | None, expected_key: str | None) -> bool:
    if not provided_key or not expected_key:
        return False

    return hmac.compare_digest(provided_key, expected_key)


def _actor_label(api_key: str | None) -> str | None:
    return "missing" if not api_key else None


def _apply_rate_limit(api_key: str, *, key_scope: str, request: Request) -> None:
    settings = get_settings()

    if not settings.modelops_rate_limit_enabled:
        return

    try:
        rate_limiter.check(
            f"{key_scope}:{api_key}",
            limit=settings.modelops_rate_limit_requests,
            window_seconds=settings.modelops_rate_limit_window_seconds,
        )
    except HTTPException:
        write_audit_event(
            event_type="RATE_LIMIT_EXCEEDED",
            actor_key=api_key,
            route=request.url.path,
            method=request.method,
            status="failed",
            reason="API key exceeded configured rate limit.",
            metadata={
                "limit": settings.modelops_rate_limit_requests,
                "window_seconds": settings.modelops_rate_limit_window_seconds,
            },
        )
        raise


def _set_context(request: Request, context: SecurityContext) -> SecurityContext:
    request.state.security_context = context
    return context


def _legacy_kind(api_key: str | None) -> str | None:
    settings = get_settings()
    if _matches_configured_key(api_key, settings.modelops_admin_api_key):
        return "admin"
    if _matches_configured_key(api_key, settings.modelops_api_key):
        return "api"
    return None


def _authenticate(request: Request, api_key: str | None) -> SecurityContext:
    settings = get_settings()
    kind = _legacy_kind(api_key)
    if settings.modelops_auth_mode in {"legacy", "hybrid"} and kind is not None:
        assert api_key is not None
        _apply_rate_limit(api_key, key_scope=kind, request=request)
        if settings.modelops_auth_mode == "hybrid":
            record_legacy_auth_usage(kind)
            write_audit_event(
                event_type="LEGACY_AUTH_USED",
                actor_key=api_key,
                actor_key_label=f"legacy-{kind}",
                route=request.url.path,
                method=request.method,
                status="accepted",
            )
        record_authentication_attempt("success", settings.modelops_auth_mode, "service")
        return _set_context(request, legacy_context(kind, auth_mode=settings.modelops_auth_mode))

    if settings.modelops_auth_mode == "legacy":
        write_audit_event(
            event_type="AUTH_FAILED",
            actor_key=api_key,
            actor_key_label=_actor_label(api_key),
            route=request.url.path,
            method=request.method,
            status="failed",
            reason="Missing or invalid API key.",
        )
        raise authentication_failed_error()

    try:
        context = get_authorization_service().authenticate(
            api_key,
            auth_mode=settings.modelops_auth_mode,
        )
    except InvalidCredentialError as exc:
        write_audit_event(
            event_type="AUTHENTICATION_FAILED",
            actor_key=api_key,
            actor_key_label="identity",
            route=request.url.path,
            method=request.method,
            status="failed",
            reason="Credential authentication failed.",
        )
        if not api_key:
            record_authentication_attempt("missing", settings.modelops_auth_mode)
            raise authentication_required_error() from exc
        record_authentication_attempt("invalid", settings.modelops_auth_mode)
        raise invalid_credential_error() from exc
    record_authentication_attempt(
        "success",
        settings.modelops_auth_mode,
        context.principal.principal_type.value,
    )
    _apply_rate_limit(context.actor_label, key_scope="identity", request=request)
    return _set_context(request, context)


def _authorize(
    request: Request,
    context: SecurityContext,
    permission: Permission,
    *,
    resource_type: str = "system",
    resource_id: str = "*",
    owner_id: str | None = None,
) -> SecurityContext:
    decision = get_authorization_service().decide(
        context,
        permission,
        resource_type=resource_type,
        resource_id=resource_id,
        owner_id=owner_id,
    )
    if not decision.allowed:
        record_authorization_decision("denied", permission.value)
        write_audit_event(
            event_type="AUTHORIZATION_DENIED",
            actor_key_label=context.actor_label,
            route=request.url.path,
            method=request.method,
            status="denied",
            reason=decision.reason_code,
            metadata={"permission": permission.value},
        )
        if context.legacy:
            raise authorization_failed_error()
        if decision.reason_code == "RESOURCE_SCOPE_DENIED":
            raise permission_denied_error("Resource scope does not allow this operation.")
        raise permission_denied_error("Required permission is not assigned.")
    record_authorization_decision("granted", permission.value)
    return context


def require_permission(
    permission: Permission,
    *,
    resource_type: str = "system",
    resource_id: str = "*",
) -> Callable[..., SecurityContext]:
    def dependency(request: Request, x_api_key: ApiKeyHeader = None) -> SecurityContext:
        context = _authenticate(request, x_api_key)
        return _authorize(
            request,
            context,
            permission,
            resource_type=resource_type,
            resource_id=resource_id,
        )

    return dependency


def require_api_key(request: Request, x_api_key: ApiKeyHeader = None) -> SecurityContext:
    """Compatibility dependency: authenticate a regular or identity-backed caller."""
    return _authenticate(request, x_api_key)


def require_admin_api_key(request: Request, x_api_key: ApiKeyHeader = None) -> SecurityContext:
    settings = get_settings()

    context = _authenticate(request, x_api_key)
    if settings.modelops_auth_mode == "legacy":
        if _matches_configured_key(x_api_key, settings.modelops_api_key):
            raise authorization_failed_error()
        return context
    return _authorize(request, context, Permission.ADMIN_IDENTITY_WRITE)


def require_api_key_or_admin(request: Request, x_api_key: ApiKeyHeader = None) -> SecurityContext:
    """Allow either configured key for shared infrastructure endpoints."""
    return _authenticate(request, x_api_key)


def is_admin_api_key(provided_key: str | None) -> bool:
    """Return whether a value matches the configured admin key without logging it."""
    return _matches_configured_key(provided_key, get_settings().modelops_admin_api_key)
