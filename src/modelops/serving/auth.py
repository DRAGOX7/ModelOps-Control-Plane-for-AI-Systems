from __future__ import annotations

import hmac
from typing import Annotated

from fastapi import Header

from modelops.core.config import get_settings
from modelops.serving.errors import authentication_failed_error, authorization_failed_error

ApiKeyHeader = Annotated[str | None, Header(alias="X-API-Key")]


def _matches_configured_key(provided_key: str | None, expected_key: str | None) -> bool:
    if not provided_key or not expected_key:
        return False

    return hmac.compare_digest(provided_key, expected_key)


def require_api_key(x_api_key: ApiKeyHeader = None) -> None:
    settings = get_settings()

    if not _matches_configured_key(x_api_key, settings.modelops_api_key):
        raise authentication_failed_error()


def require_admin_api_key(x_api_key: ApiKeyHeader = None) -> None:
    settings = get_settings()

    if not x_api_key:
        raise authentication_failed_error()

    if _matches_configured_key(x_api_key, settings.modelops_admin_api_key):
        return

    if _matches_configured_key(x_api_key, settings.modelops_api_key):
        raise authorization_failed_error()

    raise authentication_failed_error()
