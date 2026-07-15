from __future__ import annotations

import hmac
from typing import Annotated

from fastapi import Header, HTTPException, Request

from modelops.audit.logger import write_audit_event
from modelops.core.config import get_settings
from modelops.serving.errors import authentication_failed_error, authorization_failed_error
from modelops.serving.rate_limit import rate_limiter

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


def require_api_key(request: Request, x_api_key: ApiKeyHeader = None) -> None:
    settings = get_settings()

    if not _matches_configured_key(x_api_key, settings.modelops_api_key):
        write_audit_event(
            event_type="AUTH_FAILED",
            actor_key=x_api_key,
            actor_key_label=_actor_label(x_api_key),
            route=request.url.path,
            method=request.method,
            status="failed",
            reason="Missing or invalid API key.",
        )
        raise authentication_failed_error()

    assert x_api_key is not None
    _apply_rate_limit(x_api_key, key_scope="api", request=request)


def require_admin_api_key(request: Request, x_api_key: ApiKeyHeader = None) -> None:
    settings = get_settings()

    if not x_api_key:
        write_audit_event(
            event_type="AUTH_FAILED",
            actor_key_label="missing",
            route=request.url.path,
            method=request.method,
            status="failed",
            reason="Missing admin API key.",
        )
        raise authentication_failed_error()

    if _matches_configured_key(x_api_key, settings.modelops_admin_api_key):
        _apply_rate_limit(x_api_key, key_scope="admin", request=request)
        return

    if _matches_configured_key(x_api_key, settings.modelops_api_key):
        raise authorization_failed_error()

    write_audit_event(
        event_type="AUTH_FAILED",
        actor_key=x_api_key,
        route=request.url.path,
        method=request.method,
        status="failed",
        reason="Missing or invalid admin API key.",
    )
    raise authentication_failed_error()


def require_api_key_or_admin(request: Request, x_api_key: ApiKeyHeader = None) -> None:
    """Allow either configured key for shared infrastructure endpoints."""
    settings = get_settings()
    if _matches_configured_key(x_api_key, settings.modelops_api_key):
        assert x_api_key is not None
        _apply_rate_limit(x_api_key, key_scope="api", request=request)
        return
    if _matches_configured_key(x_api_key, settings.modelops_admin_api_key):
        assert x_api_key is not None
        _apply_rate_limit(x_api_key, key_scope="admin", request=request)
        return
    write_audit_event(
        event_type="AUTH_FAILED",
        actor_key=x_api_key,
        actor_key_label=_actor_label(x_api_key),
        route=request.url.path,
        method=request.method,
        status="failed",
        reason="Missing or invalid API key.",
    )
    raise authentication_failed_error()


def is_admin_api_key(provided_key: str | None) -> bool:
    """Return whether a value matches the configured admin key without logging it."""
    return _matches_configured_key(provided_key, get_settings().modelops_admin_api_key)
