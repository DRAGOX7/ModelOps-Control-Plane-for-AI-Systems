from __future__ import annotations

import json
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
STAGING_ROOT = REPO_ROOT / "deploy" / "staging"


def test_staging_package_contains_required_operator_files() -> None:
    required = (
        ".env.staging.example",
        "Dockerfile",
        "README.md",
        "docker-compose.staging.yml",
        "deployment-manifest.schema.json",
        "nginx/nginx.conf",
        "nginx/conf.d/modelops.conf",
        "systemd/modelops-staging.service",
        "scripts/bootstrap-host.sh",
        "scripts/generate-secrets.sh",
        "scripts/validate-secrets.sh",
        "scripts/rotate-secrets.sh",
        "scripts/verify-image.sh",
        "scripts/configure-firewall.sh",
        "scripts/deploy.sh",
        "scripts/verify.sh",
        "scripts/rollback.sh",
        "scripts/plan-rollback.sh",
        "scripts/execute-rollback.sh",
        "scripts/verify-release.sh",
        "scripts/list-releases.sh",
        "scripts/backup.sh",
        "scripts/restore-check.sh",
        "scripts/collect-diagnostics.sh",
        "scripts/external-check.sh",
        "data/prediction.json",
        "postgres/init-roles.sh",
        "postgres/01-modelops-roles.sql",
        "minio/policies/mlflow-artifacts.json",
        "minio/policies/modelops-api.json",
        "minio/policies/backup-reader.json",
        "minio/policies/backup-writer.json",
    )

    for relative_path in required:
        assert (STAGING_ROOT / relative_path).is_file(), relative_path


def test_staging_compose_has_pinned_images_and_only_edge_ports() -> None:
    compose = yaml.safe_load(
        (STAGING_ROOT / "docker-compose.staging.yml").read_text(encoding="utf-8")
    )

    services = compose["services"]
    assert "latest" not in (STAGING_ROOT / "docker-compose.staging.yml").read_text(encoding="utf-8")
    assert services["proxy"]["ports"] == ["80:80", "443:443"]
    for name, service in services.items():
        if name != "proxy":
            assert "ports" not in service
    assert set(compose["networks"]) == {"edge", "application", "state", "observability"}
    assert "POSTGRES_PASSWORD_FILE" in services["postgres"]["environment"]
    assert "MINIO_ROOT_PASSWORD_FILE" in services["minio"]["environment"]
    assert "MODELOPS_API_KEY_FILE" in services["api"]["environment"]
    assert "MODELOPS_ADMIN_API_KEY_FILE" in services["api"]["environment"]
    assert "GF_SECURITY_ADMIN_PASSWORD__FILE" in services["grafana"]["environment"]


def test_staging_security_and_no_destructive_volume_commands() -> None:
    dockerfile = (STAGING_ROOT / "Dockerfile").read_text(encoding="utf-8")
    nginx = (STAGING_ROOT / "nginx/conf.d/modelops.conf").read_text(encoding="utf-8")
    deploy_script = (STAGING_ROOT / "scripts/deploy.sh").read_text(encoding="utf-8")
    scripts = "\n".join(
        path.read_text(encoding="utf-8") for path in (STAGING_ROOT / "scripts").glob("*.sh")
    )

    assert "USER 10001:10001" in dockerfile
    assert "--reload" not in scripts
    assert "docker compose down -v" not in scripts
    assert "X-API-Key" in nginx
    assert "location = /metrics" in nginx
    assert "client_max_body_size 1m" in nginx
    assert "listen 443 ssl" in nginx
    assert 'echo "$MODELOPS_API_KEY"' not in scripts
    assert 'release_version = os.environ["MODELOPS_VERSION"]' in deploy_script
    assert '"application_version": "0.3.0"' not in deploy_script
    assert '"openapi_version": "0.3.0"' not in deploy_script


def test_staging_env_is_placeholder_only_and_manifest_schema_is_typed() -> None:
    env_text = (STAGING_ROOT / ".env.staging.example").read_text(encoding="utf-8")
    assert "MODELOPS_AUTH_MODE=identity" in env_text
    assert "MODELOPS_STATE_BACKEND=postgres" in env_text
    assert "MODELOPS_SECRET_DIR=/opt/modelops/secrets" in env_text
    assert "MODELOPS_API_KEY=" not in env_text
    assert "MODELOPS_ADMIN_API_KEY=" not in env_text
    assert "POSTGRES_PASSWORD=" not in env_text
    assert "MINIO_ROOT_PASSWORD=" not in env_text
    assert "GRAFANA_ADMIN_PASSWORD=" not in env_text
    assert "modelops123" not in env_text

    schema = json.loads(
        (STAGING_ROOT / "deployment-manifest.schema.json").read_text(encoding="utf-8")
    )
    assert schema["type"] == "object"
    assert "compose_checksum" in schema["required"]
    assert {"passed", "failed"}.issubset(schema["properties"]["verification_result"]["enum"])


def test_manual_staging_workflow_is_not_push_triggered_and_uses_secrets() -> None:
    workflow_text = (REPO_ROOT / ".github/workflows/deploy-staging.yml").read_text(encoding="utf-8")

    assert "workflow_dispatch:" in workflow_text
    assert "push:" not in workflow_text
    assert "secrets.STAGING_SSH_KEY" in workflow_text
    assert "secrets.STAGING_HOST" in workflow_text
    assert "environment: staging" in workflow_text
    assert "timeout-minutes: 30" in workflow_text
    assert "actions/checkout@34e114876b0b11c390a56381ad16ebd13914f8d5" in workflow_text
    assert "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02" in workflow_text
    assert "echo $STAGING_SSH_KEY" not in workflow_text


def test_rollback_workflow_is_manual_and_pinned() -> None:
    workflow_text = (REPO_ROOT / ".github/workflows/rollback-staging.yml").read_text(
        encoding="utf-8"
    )
    assert "workflow_dispatch:" in workflow_text
    assert "push:" not in workflow_text
    assert "environment: staging" in workflow_text
    assert "actions/checkout@34e114876b0b11c390a56381ad16ebd13914f8d5" in workflow_text
    assert "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02" in workflow_text
    assert "StrictHostKeyChecking=yes" in workflow_text
    assert "docker compose down -v" not in workflow_text
