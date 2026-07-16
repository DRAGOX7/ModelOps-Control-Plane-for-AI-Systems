"""Validate static infrastructure security invariants without changing state."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
STAGING = ROOT / "deploy" / "staging"
COMPOSE = STAGING / "docker-compose.staging.yml"


def _load_compose() -> dict[str, Any]:
    return yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))


def validate() -> list[str]:
    compose = _load_compose()
    services = compose.get("services", {})
    errors: list[str] = []
    expected_networks = {"edge", "application", "state", "observability"}
    if set(compose.get("networks", {})) != expected_networks:
        errors.append(
            "staging Compose must define edge, application, state, and observability networks"
        )
    if "internal" in compose.get("networks", {}):
        errors.append("legacy internal network must not be used")
    for name, service in services.items():
        if "latest" in str(service.get("image", "")):
            errors.append(f"{name} uses a mutable latest image")
        if name != "proxy" and service.get("ports"):
            errors.append(f"internal service {name} publishes host ports")
        security = service.get("security_opt", [])
        if "no-new-privileges:true" not in security:
            errors.append(f"{name} is missing no-new-privileges")
        if "ALL" not in service.get("cap_drop", []):
            errors.append(f"{name} is missing cap_drop ALL")
    secret_names = set(compose.get("secrets", {}))
    for required in {
        "postgres_password",
        "state_database_password",
        "minio_root_user",
        "minio_root_password",
        "api_access_key",
        "api_secret_key",
        "job_artifact_access_key",
        "job_artifact_secret_key",
        "mlflow_access_key",
        "mlflow_secret_key",
        "grafana_admin_password",
    }:
        if required not in secret_names:
            errors.append(f"missing Compose secret definition: {required}")
    forbidden_direct = {
        "POSTGRES_PASSWORD",
        "MINIO_ROOT_PASSWORD",
        "MODELOPS_API_KEY",
        "MODELOPS_ADMIN_API_KEY",
        "AWS_SECRET_ACCESS_KEY",
        "GRAFANA_ADMIN_PASSWORD",
    }
    for name, service in services.items():
        for key in service.get("environment") or {}:
            if key in forbidden_direct:
                errors.append(f"{name} exposes direct secret environment variable {key}")
    for policy_name in (
        "mlflow-artifacts.json",
        "modelops-api.json",
        "backup-reader.json",
        "backup-writer.json",
    ):
        policy_path = STAGING / "minio" / "policies" / policy_name
        if not policy_path.is_file():
            errors.append(f"missing MinIO policy: {policy_name}")
        else:
            try:
                json.loads(policy_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                errors.append(f"invalid MinIO policy JSON: {policy_name}")
    dockerfile = (STAGING / "Dockerfile").read_text(encoding="utf-8")
    if "USER 10001:10001" not in dockerfile:
        errors.append("staging API image is not explicitly non-root")
    if "@sha256:" not in dockerfile:
        errors.append("staging API base image is not pinned by digest")
    forbidden_copies = (".env", "backups", "tests", ".git")
    for marker in forbidden_copies:
        if f"COPY {marker}" in dockerfile:
            errors.append(f"staging image copies forbidden build-context path: {marker}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    errors = validate()
    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        return 1
    print("Infrastructure security static validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
