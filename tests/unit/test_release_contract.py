from __future__ import annotations

import json
import re
from pathlib import Path

import tomllib
import yaml

import modelops
from modelops.release import VERSION
from modelops.release.validation import validate_evidence
from modelops.serving.app import create_app

ROOT = Path(__file__).resolve().parents[2]


def test_runtime_modules_resolve_to_current_checkout() -> None:
    assert modelops.__file__ is not None
    assert (ROOT / "src") in Path(modelops.__file__).resolve().parents


def test_release_version_surfaces_are_consistent() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    expected_version = pyproject["project"]["version"]
    assert expected_version == "0.4.1"
    assert VERSION == expected_version

    application = create_app()
    assert application.version == expected_version
    assert application.openapi()["info"]["version"] == expected_version

    assert "MODELOPS_VERSION=0.4.1" in (
        ROOT / "deploy" / "staging" / ".env.staging.example"
    ).read_text(encoding="utf-8")


def test_openapi_release_contract_is_current() -> None:
    schema = json.loads((ROOT / "docs" / "api" / "openapi.json").read_text(encoding="utf-8"))
    assert schema["info"]["version"] == "0.4.1"
    assert len(schema["paths"]) == 56
    assert "/v1/health/live" in schema["paths"]
    assert "/v1/health/ready" in schema["paths"]


def test_release_evidence_schema_and_deferred_decision_are_present() -> None:
    schema = json.loads(
        (ROOT / "docs" / "releases" / "release-evidence.schema.json").read_text(encoding="utf-8")
    )
    assert set(schema["required"]) >= {
        "release_version",
        "openapi",
        "checks",
        "known_limitations",
    }
    assessment = (ROOT / "docs" / "kubernetes-readiness-assessment.md").read_text(encoding="utf-8")
    assert "KUBERNETES_DEFERRED" in assessment


def test_release_evidence_validator_rejects_secrets_and_wrong_openapi_count() -> None:
    evidence = {
        "release_version": "0.4.1",
        "git_sha": "a" * 40,
        "build_timestamp": "2026-07-17T00:00:00Z",
        "runtime": {},
        "openapi": {"version": "0.4.1", "path_count": 55, "sha256": "a" * 64},
        "tests": {},
        "checks": {"quality": {"status": "VERIFIED"}},
        "performance": {},
        "deployment": {"kubernetes_decision": "KUBERNETES_DEFERRED"},
        "known_limitations": ["local only"],
        "missing_evidence": [],
        "api_key=secret-value": "should fail",
    }
    errors = validate_evidence(evidence, expected_version="0.4.1", root=ROOT)
    assert any("path count" in error for error in errors)
    assert any("secret" in error for error in errors)


def test_release_workflow_is_manual_and_pinned() -> None:
    workflow = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert "workflow_dispatch:" in workflow
    assert "contents: write" in workflow
    assert "actions/checkout@34e114876b0b11c390a56381ad16ebd13914f8d5" in workflow
    assert "actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065" in workflow
    assert "latest" not in workflow
    assert "${{ inputs.version }}" in workflow
    assert "v0.4.0" not in workflow
    assert 'project_version="$(sed -n' in workflow
    assert "security-reports/trivy-staging-config.json" in workflow
    assert "security-reports/trivy-filesystem.json" in workflow
    assert "security-reports/trivy-api-image.json" in workflow
    assert "security-reports/trivy-staging-api-image.json" in workflow
    assert "security-reports/trivy-mlflow-image.json" in workflow
    assert "sbom/modelops-api.spdx.json" in workflow
    assert "zricethezav/gitleaks@sha256:" in workflow
    assert "scripts/run_pip_audit_gate.py" in workflow
    assert "--ignore-vuln CVE-2025-69872" in workflow
    assert 'git rev-parse "${RELEASE_SHA}^{commit}"' in workflow
    assert "Inventory release artifacts" in workflow
    assert "Verify required release artifacts" in workflow
    assert "if-no-files-found: error" in workflow
    assert "name: Upload partial release debug artifacts" in workflow
    assert "if: failure()" in workflow
    assert "name: modelops-v${{ inputs.version }}-partial-debug-evidence" in workflow
    assert "if-no-files-found: warn" in workflow
    assert "if: ${{ success() }}" in workflow
    assert "name: modelops-v${{ inputs.version }}-release-evidence" in workflow
    assert "needs.validate.result == 'success'" in workflow
    inventory_index = workflow.index("- name: Inventory release artifacts")
    strict_index = workflow.index("- name: Verify required release artifacts")
    partial_index = workflow.index("- name: Upload partial release debug artifacts")
    complete_index = workflow.index("- name: Upload release validation artifacts")
    assert inventory_index < strict_index < partial_index < complete_index
    assert "if: always()" in workflow[inventory_index:strict_index]
    assert "if: ${{ success() }}" in workflow[strict_index:partial_index]
    assert "if: failure()" in workflow[partial_index:complete_index]
    assert "if-no-files-found: warn" in workflow[partial_index:complete_index]
    assert "if: success()" in workflow[complete_index:]
    assert "needs: validate" in workflow
    checkout_index = workflow.index("- name: Checkout release commit")
    source_index = workflow.index("- name: Validate release source ref")
    setup_index = workflow.index("- name: Set up Python")
    install_index = workflow.index("- name: Install release dependencies")
    assert checkout_index < source_index < setup_index < install_index

    source_end = workflow.index("- name: Set up Python", source_index)
    source_block = workflow[source_index:source_end]
    assert 'if [[ -n "$(git status --porcelain)" ]]' in source_block
    post_install = workflow[install_index:]
    assert 'test -z "$(git status --porcelain)"' not in post_install
    assert 'exit-code: "0"' not in workflow
    assert not re.search(r"uses:\s+[^\s@]+@(main|master|v\d+)$", workflow, re.MULTILINE)


def test_release_helper_documents_external_staging_pending() -> None:
    for name in (
        "v0.4.1-release-scope.md",
        "v0.4.1-release-notes.md",
        "v0.4.1-artifact-inventory.md",
        "v0.4.1-release-checklist.md",
        "v0.4.1-github-release.md",
    ):
        text = (ROOT / "docs" / "releases" / name).read_text(encoding="utf-8")
        assert "remote staging" in text.lower() or "remote staging" in text.lower()


def test_release_workflow_bootstraps_patched_setuptools_before_dependencies() -> None:
    workflow = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    bootstrap = 'python -m pip install --upgrade "pip" "setuptools==83.0.0" "wheel>=0.46.2"'

    assert bootstrap in workflow
    assert workflow.index(bootstrap) < workflow.index(
        "python -m pip install -r requirements-api.txt"
    )
    assert "setuptools==79.0.1" not in workflow


def test_release_workflow_writes_pytest_and_mypy_evidence_before_generation() -> None:
    workflow = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    quality_index = workflow.index("- name: Run release quality gates")
    evidence_index = workflow.index("- name: Generate release evidence")
    quality_block = workflow[quality_index:evidence_index]

    assert "set -euo pipefail" in quality_block
    assert 'release_dir="reports/releases/v${RELEASE_VERSION}/verification"' in quality_block
    assert 'pytest 2>&1 | tee "$release_dir/pytest.txt"' in quality_block
    assert 'mypy src tests 2>&1 | tee "$release_dir/mypy.txt"' in quality_block
    assert quality_index < evidence_index


def test_release_filesystem_dependency_lock_uses_patched_pillow() -> None:
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")

    assert "pillow==12.3.0" in requirements
    assert "pillow==12.2.0" not in requirements


def test_documented_full_install_uses_patched_pip_audit_dependencies() -> None:
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")

    assert "aiohttp==3.14.3" in requirements
    assert "aiohttp==3.14.2" not in requirements
    assert "aiohttp==3.14.1" not in requirements

    assert "GitPython==3.1.58" in requirements
    assert "GitPython==3.1.57" not in requirements
    assert "GitPython==3.1.52" not in requirements

    assert "cryptography==49.0.0" in requirements
    assert "cryptography==48.0.1" not in requirements

    assert "mlflow==3.15.1" in requirements
    assert "mlflow-skinny==3.15.1" in requirements
    assert "mlflow-tracing==3.15.1" in requirements

    assert "scipy==1.17.1" in requirements
    assert "scipy==1.18.0" not in requirements

    assert "pyasn1==0.6.4" in requirements
    assert "pyasn1==0.6.3" not in requirements


def test_release_publish_restores_evidence_at_the_workspace_root() -> None:
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "release.yml").read_text())
    publish_steps = workflow["jobs"]["publish"]["steps"]
    download_step = next(
        step for step in publish_steps if step["name"] == "Download release evidence"
    )

    assert download_step["with"] == {"name": "modelops-v${{ inputs.version }}-release-evidence"}


def test_v040_release_records_remain_historical_and_template_version_is_independent() -> None:
    historical_notes = (ROOT / "docs" / "releases" / "v0.4.0-release-notes.md").read_text(
        encoding="utf-8"
    )
    post_release_audit = (ROOT / "docs" / "audits" / "v0.4.0-post-release-audit.md").read_text(
        encoding="utf-8"
    )
    template_root = ROOT / "templates" / "ai-modelops-template"
    template_answers = yaml.safe_load((template_root / "copier.yml").read_text(encoding="utf-8"))
    template_pyproject = (template_root / "project" / "pyproject.toml.jinja").read_text(
        encoding="utf-8"
    )

    assert "v0.4.0" in historical_notes
    assert "v0.4.0" in post_release_audit
    assert template_answers["project_version"]["default"] == "0.1.0"
    assert 'version = "{{ project_version }}"' in template_pyproject
    assert "0.4.0" not in template_pyproject
