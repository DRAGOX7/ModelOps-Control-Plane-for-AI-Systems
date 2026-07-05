from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Generic, TypeVar

from modelops.monitoring.contracts.errors import UnsupportedMonitoringCapabilityError

ObservationT = TypeVar("ObservationT")
SummaryT = TypeVar("SummaryT")
DriftReportT = TypeVar("DriftReportT")
MetadataT = TypeVar("MetadataT")


class MonitoringCapability(str, Enum):
    PREDICTION_OBSERVATION = "prediction_observation"
    PREDICTION_SUMMARY = "prediction_summary"
    DRIFT_REPORT = "drift_report"


class TaskMonitoringContract(
    ABC,
    Generic[ObservationT, SummaryT, DriftReportT, MetadataT],
):
    """Task-facing monitoring contract for model-specific observations and reports."""

    @property
    @abstractmethod
    def monitoring_name(self) -> str:
        """Stable monitoring contract identifier."""

    @property
    @abstractmethod
    def supported_capabilities(self) -> tuple[MonitoringCapability, ...]:
        """Capabilities implemented by this monitoring contract."""

    def require_capability(self, capability: MonitoringCapability) -> None:
        if capability not in self.supported_capabilities:
            raise UnsupportedMonitoringCapabilityError(
                monitoring_name=self.monitoring_name,
                capability=capability.value,
            )

    @abstractmethod
    def create_observation(self, **kwargs: Any) -> ObservationT:
        """Create a task-specific monitoring observation from serving artifacts."""

    @abstractmethod
    def validate_observation(self, observation: Any) -> ObservationT:
        """Validate a task-specific monitoring observation."""

    @abstractmethod
    def summarize_predictions(self, records: list[dict[str, Any]]) -> SummaryT:
        """Build a task-specific prediction summary from stored observations."""

    @abstractmethod
    def build_drift_report(self, **kwargs: Any) -> DriftReportT:
        """Build a task-specific drift report."""

    @abstractmethod
    def monitoring_metadata(self) -> MetadataT:
        """Return task-specific monitoring metadata."""
