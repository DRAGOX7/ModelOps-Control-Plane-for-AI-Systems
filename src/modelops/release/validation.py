"""Validation for generated release evidence without external dependencies."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from modelops.release.evidence import sha256_file

HEX64 = re.compile(r"^[a-f0-9]{64}$")
STATUSES = {
    "VERIFIED",
    "LOCALLY_VERIFIED",
    "STRUCTURALLY_VALIDATED",
    "PENDING_EXTERNAL_INFRASTRUCTURE",
    "DEFERRED",
    "NOT_SUPPORTED",
    "MISSING",
}
SECRET_WORDS = ("password=", "secret=", "api_key=", "apikey=", "token=")


def validate_evidence(
    evidence: dict[str, Any],
    *,
    expected_version: str,
    root: Path,
) -> list[str]:
    errors: list[str] = []
    if evidence.get("release_version") != expected_version:
        errors.append("release_version does not match the requested release")
    git_sha = evidence.get("git_sha")
    if not isinstance(git_sha, str) or not re.fullmatch(r"[0-9a-f]{7,64}", git_sha):
        errors.append("git_sha must be a redacted hexadecimal Git SHA")
    if not isinstance(evidence.get("build_timestamp"), str):
        errors.append("build_timestamp must be an ISO timestamp")
    openapi = evidence.get("openapi")
    if not isinstance(openapi, dict):
        errors.append("openapi evidence is required")
    else:
        if openapi.get("version") != expected_version:
            errors.append("OpenAPI version does not match the release")
        if openapi.get("path_count") != 56:
            errors.append("OpenAPI path count must remain 56")
        if not isinstance(openapi.get("sha256"), str) or not HEX64.fullmatch(openapi["sha256"]):
            errors.append("OpenAPI checksum must be a SHA-256 value")
    checks = evidence.get("checks")
    if not isinstance(checks, dict) or not checks:
        errors.append("checks evidence is required")
    else:
        for name, item in checks.items():
            if not isinstance(item, dict) or item.get("status") not in STATUSES:
                errors.append(f"invalid status for check {name}")
    deployment = evidence.get("deployment")
    if not isinstance(deployment, dict):
        errors.append("deployment evidence is required")
    elif deployment.get("kubernetes_decision") != "KUBERNETES_DEFERRED":
        errors.append("Kubernetes decision must be KUBERNETES_DEFERRED")
    limitations = evidence.get("known_limitations")
    if not isinstance(limitations, list) or not limitations:
        errors.append("known limitations are required")
    raw = str(evidence)
    lowered = raw.lower()
    if any(marker in lowered for marker in SECRET_WORDS):
        errors.append("evidence contains a secret assignment marker")
    if str(root.resolve()).lower() in lowered:
        errors.append("evidence contains an unredacted absolute workspace path")
    for artifact in evidence.get("artifact_checksums", []):
        if not isinstance(artifact, dict) or not HEX64.fullmatch(str(artifact.get("sha256", ""))):
            errors.append("artifact checksum is invalid")
    openapi_path = root / "docs" / "api" / "openapi.json"
    if openapi_path.is_file() and isinstance(openapi, dict):
        if sha256_file(openapi_path) != openapi.get("sha256"):
            errors.append("OpenAPI checksum does not match the current file")
    return errors
