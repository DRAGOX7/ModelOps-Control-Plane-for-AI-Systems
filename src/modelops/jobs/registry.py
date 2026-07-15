"""Explicit, task-agnostic job handler registry."""

from __future__ import annotations

from collections.abc import Iterable

from modelops.jobs.contracts import JobCapabilities, JobHandler
from modelops.jobs.errors import JobError, UnknownJobTypeError


class JobRegistry:
    def __init__(self, handlers: Iterable[JobHandler] = ()) -> None:
        self._handlers: dict[str, JobHandler] = {}
        for handler in handlers:
            self.register(handler)

    def register(self, handler: JobHandler) -> None:
        if handler.job_type in self._handlers:
            raise JobError(f"Job handler already registered: {handler.job_type}")
        self._handlers[handler.job_type] = handler

    def get(self, job_type: str) -> JobHandler:
        try:
            return self._handlers[job_type]
        except KeyError as exc:
            raise UnknownJobTypeError(f"Unknown job type: {job_type}") from exc

    def list_types(self) -> tuple[str, ...]:
        return tuple(sorted(self._handlers))

    def capabilities(self) -> dict[str, JobCapabilities]:
        return {job_type: handler.capabilities for job_type, handler in self._handlers.items()}
