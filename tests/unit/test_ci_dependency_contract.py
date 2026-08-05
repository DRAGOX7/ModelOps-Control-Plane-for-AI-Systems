from __future__ import annotations

import json
import re
from pathlib import Path

import tomllib
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_dev_dependencies_include_copier_for_template_tests() -> None:
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    dev_dependencies = pyproject["project"]["optional-dependencies"]["dev"]

    assert any(dependency.startswith("copier>=9.16,<10") for dependency in dev_dependencies)


def test_quality_gate_ci_installs_dev_dependencies_and_checks_copier() -> None:
    workflow = yaml.safe_load((REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text())
    quality_steps = workflow["jobs"]["quality-gates"]["steps"]
    run_commands = "\n".join(str(step.get("run", "")) for step in quality_steps)

    assert 'pip install -e ".[test,dev]"' in run_commands
    assert "python -m copier --version" in run_commands


def test_generated_project_runtime_ci_uses_an_isolated_workload_matrix() -> None:
    workflow = yaml.safe_load((REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text())
    job = workflow["jobs"]["generated-project-runtime"]
    steps = job["steps"]
    run_commands = "\n".join(str(step.get("run", "")) for step in steps)

    assert job["needs"] == "quality-gates"
    assert job["strategy"]["fail-fast"] is False
    assert job["strategy"]["matrix"]["include"] == [
        {"workload": "tabular", "port": 8121},
        {"workload": "image", "port": 8122},
        {"workload": "text", "port": 8123},
        {"workload": "rag", "port": 8124},
    ]
    assert 'pip install -e ".[test,dev]"' in run_commands
    assert "python -m copier --version" in run_commands
    assert "scripts/validate_generated_runtime.py" in run_commands
    assert "--workload ${{ matrix.workload }}" in run_commands


def test_security_ci_uses_supported_gitleaks_configuration() -> None:
    workflow_path = REPO_ROOT / ".github" / "workflows" / "ci.yml"
    workflow_text = workflow_path.read_text(encoding="utf-8")
    workflow = yaml.safe_load(workflow_text)

    assert workflow["permissions"] == {
        "contents": "read",
        "pull-requests": "read",
    }

    security_steps = workflow["jobs"]["security"]["steps"]
    checkout_step = next(step for step in security_steps if "checkout" in step["uses"])
    assert checkout_step["uses"].startswith("actions/checkout@")
    assert len(checkout_step["uses"].rsplit("@", 1)[1]) == 40
    assert checkout_step["with"]["fetch-depth"] == 0

    gitleaks_step = next(step for step in security_steps if step.get("name") == "Run Gitleaks")
    assert gitleaks_step["uses"].startswith("gitleaks/gitleaks-action@")
    assert len(gitleaks_step["uses"].rsplit("@", 1)[1]) == 40
    assert "with" not in gitleaks_step
    assert gitleaks_step["env"]["GITHUB_TOKEN"] == "${{ secrets.GITHUB_TOKEN }}"
    assert gitleaks_step["env"]["GITLEAKS_ENABLE_COMMENTS"] == "false"
    assert gitleaks_step["env"]["GITLEAKS_ENABLE_UPLOAD_ARTIFACT"] == "true"

    assert "GITLEAKS_LICENSE" not in workflow_text
    assert "ACTIONS_ALLOW_USE_UNSECURE_NODE_VERSION" not in workflow_text


def test_active_workflow_actions_are_pinned_to_commit_shas() -> None:
    action_pattern = re.compile(r"uses:\s+[^\s@]+@([0-9a-f]{40})$")
    for workflow_path in (REPO_ROOT / ".github" / "workflows").glob("*.yml"):
        for line in workflow_path.read_text(encoding="utf-8").splitlines():
            if "uses:" in line:
                assert action_pattern.search(line.strip()), (
                    f"unpinned action in {workflow_path}: {line}"
                )


def test_runtime_images_remove_pip_build_tooling() -> None:
    expected_counts = {
        "infra/docker/api.Dockerfile": 1,
        "infra/docker/mlflow.Dockerfile": 1,
        "deploy/staging/Dockerfile": 2,
    }

    pip_absent_check = "importlib.util.find_spec('pip') is None"
    setuptools_check = "importlib.metadata.version('setuptools') == '83.0.0'"

    for relative_path, expected_count in expected_counts.items():
        dockerfile = (REPO_ROOT / relative_path).read_text(encoding="utf-8")

        assert dockerfile.count("python -m pip uninstall -y pip") == expected_count
        assert dockerfile.count(pip_absent_check) == expected_count
        assert dockerfile.count(setuptools_check) == expected_count


def test_trivy_staging_image_has_reporting_and_blocking_scans() -> None:
    workflow = yaml.safe_load((REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text())
    security_steps = workflow["jobs"]["security"]["steps"]
    trivy_steps = [
        step
        for step in security_steps
        if step.get("uses", "").startswith("aquasecurity/trivy-action@")
    ]

    assert trivy_steps
    assert all(
        step["uses"] == "aquasecurity/trivy-action@a9c7b0f06e461e9d4b4d1711f154ee024b8d7ab8"
        for step in trivy_steps
    )

    report = next(
        step for step in security_steps if step.get("name") == "Report Trivy staging API image scan"
    )
    blocking = next(
        step
        for step in security_steps
        if step.get("name") == "Block on Trivy staging API image findings"
    )
    assert report["with"] == {
        "image-ref": "modelops-api:staging-ci",
        "format": "json",
        "output": "security-reports/trivy-staging-api-report.json",
        "severity": "CRITICAL,HIGH",
        "ignore-unfixed": True,
        "exit-code": "0",
    }
    assert blocking["with"] == {
        "image-ref": "modelops-api:staging-ci",
        "format": "table",
        "severity": "CRITICAL,HIGH",
        "ignore-unfixed": True,
        "trivyignores": ".trivyignore.yaml",
        "exit-code": "1",
    }


def test_trivy_vulnerability_scans_use_reviewed_expiring_exception() -> None:
    workflow = yaml.safe_load((REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text())
    security_steps = workflow["jobs"]["security"]["steps"]

    expected_scan_names = {
        "Run Trivy filesystem scan",
        "Run Trivy API image scan",
        "Block on Trivy staging API image findings",
        "Run Trivy MLflow image scan",
    }

    scans = [step for step in security_steps if step.get("name") in expected_scan_names]

    assert {step["name"] for step in scans} == expected_scan_names
    assert all(step["with"]["trivyignores"] == ".trivyignore.yaml" for step in scans)

    report = next(
        step for step in security_steps if step.get("name") == "Report Trivy staging API image scan"
    )
    assert "trivyignores" not in report["with"]

    ignore_config = yaml.safe_load((REPO_ROOT / ".trivyignore.yaml").read_text(encoding="utf-8"))
    exceptions = ignore_config["vulnerabilities"]

    assert len(exceptions) == 1
    assert exceptions[0]["id"] == "CVE-2026-69247"
    assert exceptions[0]["purls"] == ["pkg:pypi/cryptography@49.0.0"]
    assert str(exceptions[0]["expired_at"]) == "2026-08-31"
    assert "cryptography 50.0.0" in exceptions[0]["statement"]


def test_security_ci_uses_the_reviewed_pip_audit_gate() -> None:
    workflow = yaml.safe_load((REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text())
    security_steps = workflow["jobs"]["security"]["steps"]
    pip_audit_step = next(step for step in security_steps if step.get("name") == "Run pip-audit")
    run_command = pip_audit_step["run"]

    assert "scripts/run_pip_audit_gate.py" in run_command
    assert "--ignore-vuln CVE-2025-69872" in run_command
    assert "--ignore-vuln PYSEC-2026-3552" in run_command
    assert "|| true" not in run_command
    assert "pip-audit \\" not in run_command


def test_packaging_bootstrap_pins_patched_setuptools_in_ci_and_templates() -> None:
    expected_bootstrap = (
        'python -m pip install --upgrade "pip" "setuptools==83.0.0" "wheel>=0.46.2"'
    )
    workflow = yaml.safe_load((REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text())
    installation_steps = {
        "quality-gates": "Install project dependencies",
        "generated-project-runtime": "Install runtime validator dependencies",
        "security": "Install security scan dependencies",
    }
    for job_name, installation_step_name in installation_steps.items():
        steps = workflow["jobs"][job_name]["steps"]
        bootstrap_index = next(
            index
            for index, step in enumerate(steps)
            if step.get("name") == "Bootstrap packaging tools"
        )
        installation_index = next(
            index for index, step in enumerate(steps) if step.get("name") == installation_step_name
        )
        assert expected_bootstrap in steps[bootstrap_index]["run"]
        assert bootstrap_index < installation_index

    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["build-system"] == {
        "requires": ["setuptools==83.0.0", "wheel>=0.46.2"],
        "build-backend": "setuptools.build_meta",
    }

    exceptions = json.loads(
        (REPO_ROOT / "configs" / "security" / "pip-audit-exceptions.json").read_text(
            encoding="utf-8"
        )
    )
    assert [entry["id"] for entry in exceptions["exceptions"]] == [
        "CVE-2025-69872",
        "PYSEC-2026-3552",
    ]

    workflow_text = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "setuptools==79.0.1" not in workflow_text
    assert "setuptools==79.0.1" not in (
        REPO_ROOT / ".github" / "workflows" / "release.yml"
    ).read_text(encoding="utf-8")

    template_pyproject = (
        REPO_ROOT / "templates" / "ai-modelops-template" / "project" / "pyproject.toml.jinja"
    ).read_text(encoding="utf-8")
    template_workflow = (
        REPO_ROOT
        / "templates"
        / "ai-modelops-template"
        / "project"
        / ".github"
        / "workflows"
        / "ci.yml.jinja"
    ).read_text(encoding="utf-8")
    assert 'requires = ["setuptools==83.0.0", "wheel>=0.46.2"]' in template_pyproject
    assert template_workflow.count(expected_bootstrap) == 3
