from __future__ import annotations

import json
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import Any, cast

import yaml

ROOT = Path(__file__).resolve().parents[2]
STAGING = ROOT / "deploy" / "staging"


def test_static_infrastructure_security_contract_passes() -> None:
    spec = spec_from_file_location(
        "modelops_infrastructure_validator",
        ROOT / "scripts/validate_infrastructure_security.py",
    )
    assert spec is not None and spec.loader is not None
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    validate = cast(Any, module).validate
    assert validate() == []


def test_minio_policies_do_not_grant_admin_or_wildcard_access() -> None:
    for path in (STAGING / "minio/policies").glob("*.json"):
        policy = json.loads(path.read_text(encoding="utf-8"))
        actions = [
            action for statement in policy["Statement"] for action in statement.get("Action", [])
        ]
        assert "s3:*" not in actions
        assert "admin" not in actions


def test_staging_network_membership_keeps_postgres_and_minio_off_edge() -> None:
    compose = yaml.safe_load((STAGING / "docker-compose.staging.yml").read_text(encoding="utf-8"))

    assert "edge" not in compose["services"]["postgres"]["networks"]
    assert "edge" not in compose["services"]["minio"]["networks"]
    assert "application" in compose["services"]["api"]["networks"]
    assert "observability" in compose["services"]["grafana"]["networks"]
    assert (
        compose["services"]["api"]["environment"]["AWS_ACCESS_KEY_ID_FILE"]
        == "/run/secrets/job_artifact_access_key"
    )


def test_staging_scripts_support_redacted_secret_validation_and_encryption() -> None:
    generator = (STAGING / "scripts/generate-secrets.sh").read_text(encoding="utf-8")
    validator = (STAGING / "scripts/validate-secrets.sh").read_text(encoding="utf-8")
    backup = (STAGING / "scripts/backup.sh").read_text(encoding="utf-8")
    diagnostics = (STAGING / "scripts/collect-diagnostics.sh").read_text(encoding="utf-8")

    assert "mktemp" in generator
    assert "chmod 600" in generator
    assert "--rotate" in generator
    assert "--encrypt" in backup
    assert "age -r" in backup
    assert "--require-signature" not in generator
    assert "secret values" not in validator.lower()
    assert "forbidden secret or key path" in diagnostics
