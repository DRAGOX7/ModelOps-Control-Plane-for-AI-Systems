"""Typed structures used by release evidence tooling."""

from dataclasses import dataclass, field
from typing import Literal

EvidenceStatus = Literal[
    "VERIFIED",
    "LOCALLY_VERIFIED",
    "STRUCTURALLY_VALIDATED",
    "PENDING_EXTERNAL_INFRASTRUCTURE",
    "DEFERRED",
    "NOT_SUPPORTED",
    "MISSING",
]


@dataclass(frozen=True)
class EvidenceItem:
    """One redacted, status-bearing release evidence entry."""

    status: EvidenceStatus
    summary: str
    artifacts: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "summary": self.summary,
            "artifacts": list(self.artifacts),
        }


@dataclass(frozen=True)
class ReleaseEvidence:
    """Top-level release evidence contract."""

    release_version: str
    git_sha: str
    build_timestamp: str
    runtime: dict[str, str]
    openapi: dict[str, object]
    tests: dict[str, object]
    checks: dict[str, EvidenceItem]
    performance: dict[str, object]
    deployment: dict[str, object]
    known_limitations: tuple[str, ...]
    missing_evidence: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "release_version": self.release_version,
            "git_sha": self.git_sha,
            "build_timestamp": self.build_timestamp,
            "runtime": self.runtime,
            "openapi": self.openapi,
            "tests": self.tests,
            "checks": {name: item.to_dict() for name, item in self.checks.items()},
            "performance": self.performance,
            "deployment": self.deployment,
            "known_limitations": list(self.known_limitations),
            "missing_evidence": list(self.missing_evidence),
        }
