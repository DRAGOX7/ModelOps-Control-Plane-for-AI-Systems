"""Typed models for bounded local performance scenarios."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class PerformanceScenario(str, Enum):
    SMOKE = "smoke"
    BASELINE = "baseline"
    LOAD = "load"
    STRESS = "stress"
    SPIKE = "spike"
    SOAK = "soak"
    RECOVERY = "recovery"
    MULTI_REPLICA = "multi-replica"
    JOBS = "jobs"
    AUTH = "auth"
    MIXED_API = "mixed-api"


@dataclass(frozen=True)
class Thresholds:
    """Initial engineering thresholds, not production capacity guarantees."""

    general_p95_ms: float = 500.0
    prediction_p95_ms: float = 1000.0
    job_submission_p95_ms: float = 500.0
    error_rate: float = 0.01
    timeout_rate: float = 0.005


@dataclass(frozen=True)
class ScenarioProfile:
    """A reproducible scenario definition."""

    scenario: PerformanceScenario
    purpose: str
    duration: str
    rate: int
    max_vus: int
    endpoints: tuple[str, ...]
    dataset: str
    traffic_profile: str
    topology: str = "single"
    thresholds: Thresholds = Thresholds()


SCENARIO_PROFILES: dict[PerformanceScenario, ScenarioProfile] = {
    PerformanceScenario.SMOKE: ScenarioProfile(
        PerformanceScenario.SMOKE,
        "Validate the harness and serving path with very small traffic.",
        "10s",
        1,
        2,
        ("/v1/health", "/v1/metadata", "/v1/models/current", "/v1/predictions"),
        "performance/data/tabular_prediction.json",
        "single prediction plus health and metadata",
    ),
    PerformanceScenario.BASELINE: ScenarioProfile(
        PerformanceScenario.BASELINE,
        "Establish low-load latency, throughput, and resource baselines.",
        "5m",
        3,
        20,
        ("/v1/predictions", "/v1/predictions/batch", "/v1/monitoring/predictions/summary"),
        "performance/data/tabular_prediction.json",
        "70% single predictions, 15% batches, 10% monitoring, 5% readiness",
    ),
    PerformanceScenario.LOAD: ScenarioProfile(
        PerformanceScenario.LOAD,
        "Measure expected sustained prediction traffic.",
        "5m",
        20,
        100,
        ("/v1/predictions",),
        "performance/data/tabular_prediction.json",
        "prediction-heavy constant arrival rate",
    ),
    PerformanceScenario.STRESS: ScenarioProfile(
        PerformanceScenario.STRESS,
        "Find a bounded first failing subsystem without harming the host.",
        "2m",
        40,
        100,
        ("/v1/predictions",),
        "performance/data/tabular_prediction.json",
        "bounded ramp from 5 to 40 requests per second",
    ),
    PerformanceScenario.SPIKE: ScenarioProfile(
        PerformanceScenario.SPIKE,
        "Measure response and recovery after a sudden traffic increase.",
        "3m",
        5,
        100,
        ("/v1/predictions", "/v1/health/ready"),
        "performance/data/tabular_prediction.json",
        "5 RPS baseline, bounded spike, return to baseline",
    ),
    PerformanceScenario.SOAK: ScenarioProfile(
        PerformanceScenario.SOAK,
        "Look for gradual queue, memory, connection, or log growth.",
        "30m",
        5,
        30,
        ("/v1/predictions", "/v1/health/ready"),
        "performance/data/tabular_prediction.json",
        "stable low-rate arrival over an extended window",
    ),
    PerformanceScenario.RECOVERY: ScenarioProfile(
        PerformanceScenario.RECOVERY,
        "Verify serving health and latency after a manually induced interruption.",
        "3m",
        5,
        20,
        ("/v1/health/ready", "/v1/predictions"),
        "performance/data/tabular_prediction.json",
        "stable traffic with readiness checks before and after recovery",
    ),
    PerformanceScenario.MULTI_REPLICA: ScenarioProfile(
        PerformanceScenario.MULTI_REPLICA,
        "Measure explicit harness distribution across two API replicas.",
        "5m",
        10,
        50,
        ("/v1/predictions", "/v1/health/ready"),
        "performance/data/tabular_prediction.json",
        "round-robin split between ports 8000 and 8001",
        topology="multi-replica",
    ),
    PerformanceScenario.JOBS: ScenarioProfile(
        PerformanceScenario.JOBS,
        "Measure bounded deterministic job submission, polling, and artifacts.",
        "5m",
        2,
        20,
        ("/v1/jobs", "/v1/jobs/{job_id}", "/v1/jobs/{job_id}/result"),
        "performance/data/deterministic_job.json",
        "deterministic submissions with status and result polling",
    ),
    PerformanceScenario.AUTH: ScenarioProfile(
        PerformanceScenario.AUTH,
        "Measure valid and safely bounded authorization decisions.",
        "5m",
        5,
        20,
        ("/v1/models/current", "/v1/models/aliases", "/v1/predictions"),
        "performance/data/tabular_prediction.json",
        "valid credentials, permission denials, and revoked-key responses",
    ),
    PerformanceScenario.MIXED_API: ScenarioProfile(
        PerformanceScenario.MIXED_API,
        "Exercise control-plane reads, jobs, and optional dry-run evaluation.",
        "5m",
        5,
        30,
        ("/v1/predictions", "/v1/jobs", "/v1/reliability/slos"),
        "performance/data/deterministic_job.json",
        "40% predictions, 20% monitoring/reliability, 15% jobs, 10% polling, "
        "5% dry-run evaluation, 5% identity reads, 5% audit reads",
    ),
}
