from __future__ import annotations

import hmac
from typing import Annotated

from fastapi import Header

from modelops.core.config import get_settings
from modelops.serving.errors import authentication_failed_error, authorization_failed_error
from modelops.serving.rate_limit import rate_limiter

ApiKeyHeader = Annotated[str | None, Header(alias="X-API-Key")]


def _matches_configured_key(provided_key: str | None, expected_key: str | None) -> bool:
    if not provided_key or not expected_key:
        return False

    return hmac.compare_digest(provided_key, expected_key)


def _apply_rate_limit(api_key: str, *, key_scope: str) -> None:
    settings = get_settings()

    if not settings.modelops_rate_limit_enabled:
        return

    rate_limiter.check(
        f"{key_scope}:{api_key}",
        limit=settings.modelops_rate_limit_requests,
        window_seconds=settings.modelops_rate_limit_window_seconds,
    )


def require_api_key(x_api_key: ApiKeyHeader = None) -> None:
    settings = get_settings()

    if not _matches_configured_key(x_api_key, settings.modelops_api_key):
        raise authentication_failed_error()

    assert x_api_key is not None
    _apply_rate_limit(x_api_key, key_scope="api")


def require_admin_api_key(x_api_key: ApiKeyHeader = None) -> None:
    settings = get_settings()

    if not x_api_key:
        raise authentication_failed_error()

    if _matches_configured_key(x_api_key, settings.modelops_admin_api_key):
        _apply_rate_limit(x_api_key, key_scope="admin")
        return

    if _matches_configured_key(x_api_key, settings.modelops_api_key):
        raise authorization_failed_error()

    raise authentication_failed_error()
