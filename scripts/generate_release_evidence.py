"""Generate a redacted, schema-shaped release evidence manifest."""

from __future__ import annotations

import argparse
import json
import platform
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_VERSION = "0.4.0"

sys.path.insert(0, str(ROOT / "src"))

from modelops.release.evidence import (  # noqa: E402
    iso_timestamp,
    read_json,
    relative_artifact,
    runtime_metadata,
    sha256_file,
    status_item,
)
from modelops.release.models import ReleaseEvidence  # noqa: E402


def _git_sha() -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return "0000000"
    value = result.stdout.strip().lower()
    return value if re.fullmatch(r"[0-9a-f]{7,64}", value) else "0000000"


def _version_from_pyproject() -> str:
    for line in (ROOT / "pyproject.toml").read_text(encoding="utf-8").splitlines():
        if line.startswith("version = "):
            return line.split('"', 2)[1]
    return ""


def _verification_summary(version: str) -> dict[str, Any]:
    release_dir = version if version.startswith("v") else f"v{version}"
    path = ROOT / "reports" / "releases" / release_dir / "verification" / "pytest.txt"
    result: dict[str, Any] = {
        "pytest": {"status": "MISSING", "passed": None, "skipped": None, "warnings": None},
        "mypy": {"status": "MISSING", "source_files": None},
    }
    if path.is_file():
        text = path.read_text(encoding="utf-8", errors="replace")
        match = re.search(
            r"(?P<passed>\d+) passed(?:, (?P<skipped>\d+) skipped)?"
            r"(?:, (?P<warnings>\d+) warnings?)?",
            text,
        )
        if match:
            result["pytest"] = {
                "status": "LOCALLY_VERIFIED",
                "passed": int(match["passed"]),
                "skipped": int(match["skipped"] or 0),
                "warnings": int(match["warnings"] or 0),
            }
    mypy_path = path.parent / "mypy.txt" if path.parent.exists() else None
    if mypy_path and mypy_path.is_file():
        text = mypy_path.read_text(encoding="utf-8", errors="replace")
        match = re.search(r"Success: no issues found in (\d+) source files", text)
        if match:
            result["mypy"] = {"status": "LOCALLY_VERIFIED", "source_files": int(match.group(1))}
    return result


def _performance_evidence() -> dict[str, Any]:
    summaries = sorted((ROOT / "reports" / "performance").glob("*/summary.json"))
    latest: dict[str, Any] = {}
    soak: dict[str, Any] = {}
    for path in summaries:
        value = read_json(path)
        if not value:
            continue
        compact = {
            "scenario": value.get("scenario"),
            "pass": value.get("pass"),
            "duration": value.get("duration"),
            "topology": value.get("topology"),
            "metrics": value.get("metrics", {}),
            "artifact": relative_artifact(path, ROOT),
        }
        latest = compact
        if value.get("scenario") == "soak":
            soak = compact
    return {
        "latest_smoke_or_run": latest,
        "historical_soak": soak,
        "status": "LOCALLY_VERIFIED" if latest else "MISSING",
    }


def _security_evidence() -> tuple[dict[str, Any], list[str], list[dict[str, str]]]:
    expected = {
        "trivy_staging_config": "security-reports/trivy-staging-config.json",
        "trivy_filesystem": "security-reports/trivy-filesystem.json",
        "trivy_api_image": "security-reports/trivy-api-image.json",
        "trivy_staging_api_image": "security-reports/trivy-staging-api-image.json",
        "trivy_mlflow_image": "security-reports/trivy-mlflow-image.json",
        "pip_audit": "security-reports/pip-audit-report.json",
        "bandit": "security-reports/bandit-report.json",
        "gitleaks": "security-reports/gitleaks-report.json",
        "api_sbom": "sbom/modelops-api.spdx.json",
        "staging_api_sbom": "sbom/modelops-api-staging.spdx.json",
        "mlflow_sbom": "sbom/modelops-mlflow.spdx.json",
    }
    missing: list[str] = []
    artifacts: list[dict[str, str]] = []
    result: dict[str, Any] = {}
    for name, relative in expected.items():
        path = ROOT / relative
        if path.is_file():
            result[name] = {"status": "LOCALLY_VERIFIED", "artifact": relative}
            artifacts.append({"path": relative, "sha256": sha256_file(path)})
        else:
            result[name] = {"status": "MISSING", "artifact": relative}
            missing.append(name)
    return result, missing, artifacts


def build_evidence(
    *,
    version: str,
    source_date_epoch: int | None,
    allow_missing_remote_staging: bool,
) -> tuple[dict[str, Any], list[str]]:
    openapi_path = ROOT / "docs" / "api" / "openapi.json"
    openapi = read_json(openapi_path) if openapi_path.is_file() else None
    openapi_evidence: dict[str, Any] = {
        "version": openapi.get("info", {}).get("version") if openapi else None,
        "path_count": len(openapi.get("paths", {})) if openapi else None,
        "sha256": sha256_file(openapi_path) if openapi_path.is_file() else None,
        "artifact": relative_artifact(openapi_path, ROOT) if openapi_path.is_file() else None,
    }
    security, security_missing, artifacts = _security_evidence()
    tests = _verification_summary(version)
    missing = list(security_missing)
    if tests["pytest"]["status"] == "MISSING":
        missing.append("pytest_summary")
    if tests["mypy"]["status"] == "MISSING":
        missing.append("mypy_summary")
    if not openapi_path.is_file():
        missing.append("openapi")
    remote_status = "PENDING_EXTERNAL_INFRASTRUCTURE"
    if not allow_missing_remote_staging:
        missing.append("remote_staging")
    checks = {
        "quality_gates": status_item(
            "LOCALLY_VERIFIED" if tests["pytest"]["status"] != "MISSING" else "MISSING",
            "Pytest and mypy summaries collected from the release verification directory.",
        ),
        "security_scans": status_item(
            "LOCALLY_VERIFIED" if not security_missing else "MISSING",
            "Blocking security scan reports collected without weakening severity gates.",
            *security_missing,
        ),
        "template_validation": status_item(
            "LOCALLY_VERIFIED"
            if (ROOT / "docs" / "template-validation.md").is_file()
            else "MISSING",
            "Template validation documentation and generated workload evidence are present.",
        ),
        "infrastructure_validation": status_item(
            "STRUCTURALLY_VALIDATED"
            if (ROOT / "scripts" / "validate_infrastructure_security.py").is_file()
            else "MISSING",
            "Infrastructure validator is available; execution is recorded separately.",
        ),
        "backup_restore": status_item(
            "STRUCTURALLY_VALIDATED"
            if (ROOT / "docs" / "backup-and-restore.md").is_file()
            else "MISSING",
            "Backup, verification, restore, and isolated restore-drill package is documented.",
        ),
        "remote_staging": status_item(
            remote_status,
            "Remote staging host evidence remains pending; no external deployment is claimed.",
        ),
        "image_signing": status_item(
            "NOT_SUPPORTED",
            "SIGNING_NOT_PERFORMED_EXTERNAL_IDENTITY_UNAVAILABLE",
        ),
    }
    evidence = ReleaseEvidence(
        release_version=version,
        git_sha=_git_sha(),
        build_timestamp=iso_timestamp(source_date_epoch),
        runtime={**runtime_metadata(ROOT), "platform": platform.system()},
        openapi=openapi_evidence,
        tests=tests,
        checks=checks,
        performance=_performance_evidence(),
        deployment={
            "compose": {"status": "STRUCTURALLY_VALIDATED", "artifact": "docker-compose.yml"},
            "single_vm_staging_package": {"status": "STRUCTURALLY_VALIDATED"},
            "remote_staging": {"status": remote_status},
            "kubernetes_decision": "KUBERNETES_DEFERRED",
        },
        known_limitations=(
            "Remote staging host validation is pending external infrastructure.",
            "Kubernetes is deferred for the current single-host scope.",
            "Performance results are local Docker Desktop evidence, not capacity certification.",
            "No multi-zone high availability or managed cloud deployment is claimed.",
        ),
        missing_evidence=tuple(sorted(set(missing))),
    ).to_dict()
    evidence["artifact_checksums"] = artifacts
    evidence["security"] = security
    return evidence, missing


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default=DEFAULT_VERSION)
    parser.add_argument("--output", default="reports/releases/v0.4.0/release-evidence.json")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--allow-missing-remote-staging", action="store_true")
    parser.add_argument("--source-date-epoch", type=int)
    args = parser.parse_args()

    if args.version != _version_from_pyproject():
        print("release version does not match pyproject.toml", file=sys.stderr)
        return 1
    evidence, missing = build_evidence(
        version=args.version,
        source_date_epoch=args.source_date_epoch,
        allow_missing_remote_staging=args.allow_missing_remote_staging,
    )
    if args.strict and missing:
        print(
            "Missing mandatory release evidence: " + ", ".join(sorted(set(missing))),
            file=sys.stderr,
        )
        return 1
    output = ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote redacted release evidence to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
