"""Application wiring for the process-wide background-job service."""

from __future__ import annotations

from threading import Lock

from modelops.core.config import get_settings
from modelops.jobs.reference import DeterministicBatchInferenceHandler
from modelops.jobs.service import JobService, create_job_service
from modelops.promotion.job import ModelPromotionJobHandler
from modelops.serving.promotion_composition import get_promotion_service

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
                ],
            )
        _service.start()
        return _service


def shutdown_job_service() -> None:
    if _service is not None:
        _service.shutdown()
