"""Task-agnostic handler contracts for background work."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from modelops.jobs.models import JobResult


@dataclass(frozen=True)
class JobCapabilities:
    """Recovery semantics declared by each job handler."""

    idempotent: bool = False
    retry_on_worker_loss: bool = False
    max_attempts: int = 1


@dataclass
class JobExecutionContext:
    job_id: str
    attempt_number: int
    artifact_directory: Path
    _update_progress: Any
    _is_cancel_requested: Any
    logger: Any

    def update_progress(self, progress: float) -> None:
        if not 0 <= progress <= 1:
            raise ValueError("Job progress must be between 0 and 1.")
        self._update_progress(progress)

    def is_cancel_requested(self) -> bool:
        return bool(self._is_cancel_requested())

    def raise_if_cancelled(self) -> None:
        if self.is_cancel_requested():
            from modelops.jobs.errors import JobCancellationError

            raise JobCancellationError("Job cancellation was requested.")


class JobHandler(ABC):
    """Explicit contract implemented by one concrete background job type."""

    job_type: str
    capabilities = JobCapabilities()

    @abstractmethod
    def validate_payload(self, payload: Mapping[str, Any]) -> Mapping[str, Any]:
        """Validate and normalize an incoming job payload."""

    @abstractmethod
    def execute(self, payload: Mapping[str, Any], context: JobExecutionContext) -> JobResult:
        """Execute the job without depending on HTTP or FastAPI."""
