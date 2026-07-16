"""Application wiring for the process-wide deployment service."""

from __future__ import annotations

from threading import Lock

from modelops.core.config import get_settings
from modelops.deployment.service import DeploymentService
from modelops.serving.state_composition import get_state_components

_service: DeploymentService | None = None
_lock = Lock()


def get_deployment_service() -> DeploymentService:
    global _service
    with _lock:
        if _service is None:
            state = get_state_components()
            _service = DeploymentService(
                settings=get_settings(),
                repository=state.release_repository,
                coordination=state.coordination,
            )
        return _service


def reset_deployment_service() -> None:
    global _service
    with _lock:
        _service = None
