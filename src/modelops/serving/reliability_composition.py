"""Application composition for the read-only reliability service."""

from __future__ import annotations

from threading import Lock

from modelops.reliability.service import ReliabilityService

_service: ReliabilityService | None = None
_lock = Lock()


def get_reliability_service() -> ReliabilityService:
    global _service
    with _lock:
        if _service is None:
            from modelops.core.config import get_settings

            _service = ReliabilityService(get_settings())
        return _service


def reset_reliability_service() -> None:
    global _service
    with _lock:
        _service = None
