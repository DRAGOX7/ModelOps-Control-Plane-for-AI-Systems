"""Domain models for deterministic reliability evaluation."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class ReliabilityStatus(str, Enum):
    HEALTHY = "healthy"
    AT_RISK = "at_risk"
    BREACHED = "breached"
    INSUFFICIENT_DATA = "insufficient_data"
    ERROR = "error"


class SLOWindow(str, Enum):
    ONE_HOUR = "1h"
    SIX_HOURS = "6h"
    ONE_DAY = "24h"
    SEVEN_DAYS = "7d"
    THIRTY_DAYS = "30d"


@dataclass(frozen=True)
class SLOTarget:
    """A validated target ratio in the inclusive range (0, 1]."""

    value: float

    def __post_init__(self) -> None:
        if not 0 < self.value <= 1:
            raise ValueError("SLO target must be greater than 0 and at most 1.")


@dataclass(frozen=True)
class ServiceLevelIndicator:
    indicator_id: str
    name: str
    description: str
    event_population: str
    exclusions: tuple[str, ...] = ()


@dataclass(frozen=True)
class ServiceLevelObjective:
    slo_id: str
    sli: ServiceLevelIndicator
    target: SLOTarget
    window: SLOWindow
    minimum_events: int
    description: str
    metric_kind: str = "availability"
    latency_threshold_seconds: float | None = None

    def __post_init__(self) -> None:
        if self.minimum_events <= 0:
            raise ValueError("SLO minimum_events must be greater than 0.")
        if self.latency_threshold_seconds is not None and self.latency_threshold_seconds <= 0:
            raise ValueError("Latency threshold must be greater than 0.")


@dataclass(frozen=True)
class ErrorBudget:
    allowed_bad_events: float
    observed_bad_events: float
    remaining_bad_events: float
    consumed_percentage: float
    burn_rate: float


@dataclass(frozen=True)
class BurnRate:
    window: SLOWindow
    value: float | None
    severity: str = "none"
    minimum_events_met: bool = False


@dataclass(frozen=True)
class SLOEvaluation:
    slo_id: str
    sli_id: str
    target: float
    window: SLOWindow
    numerator: float
    denominator: float
    observed_bad_events: float
    ratio: float | None
    status: ReliabilityStatus
    error_budget: ErrorBudget
    p50_seconds: float | None = None
    p95_seconds: float | None = None
    p99_seconds: float | None = None
    details: dict[str, object] = field(default_factory=dict)
