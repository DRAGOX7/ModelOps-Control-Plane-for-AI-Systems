"""Application composition for the process-wide identity service."""

from __future__ import annotations

from threading import Lock

from modelops.security.authorization import AuthorizationService
from modelops.security.service import IdentityService
from modelops.serving.state_composition import get_state_components

_service: AuthorizationService | None = None
_identity_service: IdentityService | None = None
_lock = Lock()


def get_authorization_service() -> AuthorizationService:
    global _service
    with _lock:
        if _service is None:
            _service = AuthorizationService(get_state_components().identity_repository)
        return _service


def get_identity_service() -> IdentityService:
    global _identity_service
    with _lock:
        if _identity_service is None:
            _identity_service = IdentityService(get_state_components().identity_repository)
        return _identity_service


def reset_authorization_service() -> None:
    global _service, _identity_service
    with _lock:
        _service = None
        _identity_service = None
