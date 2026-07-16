"""Validation and environment loading for local performance runs."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, replace
from pathlib import Path

from modelops.performance.models import (
    SCENARIO_PROFILES,
    PerformanceScenario,
    ScenarioProfile,
)

_DURATION_PATTERN = re.compile(r"^(?P<value>[1-9][0-9]*)(?P<unit>[smh])$")


def duration_seconds(value: str) -> int:
    """Parse the bounded k6 duration forms supported by the runner."""

    match = _DURATION_PATTERN.fullmatch(value.strip())
    if match is None:
        raise ValueError("duration must be a positive integer followed by s, m, or h")
    multiplier = {"s": 1, "m": 60, "h": 3600}[match.group("unit")]
    return int(match.group("value")) * multiplier


def validate_load_values(*, rate: int, max_vus: int, duration: str) -> None:
    """Reject unsafe or meaningless local test settings."""

    if rate <= 0 or rate > 100:
        raise ValueError("rate must be greater than zero and no more than 100 requests/second")
    if max_vus <= 0 or max_vus > 100:
        raise ValueError("max_vus must be greater than zero and no more than 100")
    seconds = duration_seconds(duration)
    if seconds > 8 * 60 * 60:
        raise ValueError("duration must not exceed eight hours")


@dataclass(frozen=True)
class PerformanceSettings:
    """Resolved settings with secrets kept out of report metadata."""

    base_url: str
    secondary_url: str
    duration: str
    rate: int
    max_vus: int
    api_key: str
    admin_api_key: str
    report_dir: Path
    scenario: PerformanceScenario

    def validate(self) -> None:
        if not self.base_url.strip():
            raise ValueError("MODELOPS_LOAD_BASE_URL must not be empty")
        if self.scenario == PerformanceScenario.MULTI_REPLICA and not self.secondary_url.strip():
            raise ValueError("MODELOPS_LOAD_SECONDARY_URL is required for multi-replica runs")
        validate_load_values(rate=self.rate, max_vus=self.max_vus, duration=self.duration)


def load_scenario(
    scenario: str,
    *,
    duration: str | None = None,
    rate: int | None = None,
    max_vus: int | None = None,
) -> ScenarioProfile:
    """Resolve one profile and apply explicit CLI overrides."""

    try:
        selected = PerformanceScenario(scenario)
    except ValueError as exc:
        choices = ", ".join(item.value for item in PerformanceScenario)
        raise ValueError(f"unsupported performance scenario; choose one of: {choices}") from exc
    profile = SCENARIO_PROFILES[selected]
    resolved = replace(
        profile,
        duration=duration or profile.duration,
        rate=rate if rate is not None else profile.rate,
        max_vus=max_vus if max_vus is not None else profile.max_vus,
    )
    validate_load_values(rate=resolved.rate, max_vus=resolved.max_vus, duration=resolved.duration)
    return resolved


def settings_from_environment(
    scenario: PerformanceScenario, profile: ScenarioProfile, *, root: Path
) -> PerformanceSettings:
    """Resolve load-test settings without printing credential values."""

    settings = PerformanceSettings(
        base_url=os.getenv("MODELOPS_LOAD_BASE_URL", "http://localhost:8000"),
        secondary_url=os.getenv("MODELOPS_LOAD_SECONDARY_URL", "http://localhost:8001"),
        duration=os.getenv("MODELOPS_LOAD_DURATION", profile.duration),
        rate=int(os.getenv("MODELOPS_LOAD_RATE", str(profile.rate))),
        max_vus=int(os.getenv("MODELOPS_LOAD_MAX_VUS", str(profile.max_vus))),
        api_key=os.getenv(
            "MODELOPS_LOAD_API_KEY", os.getenv("MODELOPS_API_KEY", "change-me-api-key")
        ),
        admin_api_key=os.getenv(
            "MODELOPS_LOAD_ADMIN_API_KEY",
            os.getenv("MODELOPS_ADMIN_API_KEY", "change-me-admin-key"),
        ),
        report_dir=Path(os.getenv("MODELOPS_LOAD_REPORT_DIR", str(root / "reports/performance"))),
        scenario=scenario,
    )
    settings.validate()
    return settings
