"""Application wiring for the process-wide background-job service."""

from __future__ import annotations

from threading import Lock

from modelops.core.config import get_settings
from modelops.deployment.job import DeploymentRollbackJobHandler
from modelops.jobs.reference import DeterministicBatchInferenceHandler
from modelops.jobs.service import JobService, create_job_service
from modelops.promotion.job import ModelPromotionJobHandler
from modelops.serving.deployment_composition import get_deployment_service
from modelops.serving.promotion_composition import get_promotion_service
from modelops.serving.state_composition import get_state_components

_service: JobService | None = None
_lock = Lock()


def get_job_service() -> JobService:
    global _service
    with _lock:
        if _service is None:
            _service = create_job_service(
                get_settings(),
                [
                    DeterministicBatchInferenceHandler(),
                    ModelPromotionJobHandler(get_promotion_service()),
                    DeploymentRollbackJobHandler(get_deployment_service()),
                ],
                repository=get_state_components().job_repository,
                artifact_store=get_state_components().artifact_store,
                distributed=get_state_components().distributed,
            )
        _service.start()
        return _service


def shutdown_job_service() -> None:
    global _service
    if _service is not None:
        _service.shutdown()
        _service = None
