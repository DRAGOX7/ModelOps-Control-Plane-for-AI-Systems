from __future__ import annotations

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
    assert checkout_step["uses"] == "actions/checkout@v6"
    assert checkout_step["with"]["fetch-depth"] == 0

    gitleaks_step = next(step for step in security_steps if step.get("name") == "Run Gitleaks")
    assert gitleaks_step["uses"] == "gitleaks/gitleaks-action@v3"
    assert "with" not in gitleaks_step
    assert gitleaks_step["env"]["GITHUB_TOKEN"] == "${{ secrets.GITHUB_TOKEN }}"
    assert gitleaks_step["env"]["GITLEAKS_ENABLE_COMMENTS"] == "false"
    assert gitleaks_step["env"]["GITLEAKS_ENABLE_UPLOAD_ARTIFACT"] == "true"

    assert "GITLEAKS_LICENSE" not in workflow_text
    assert "ACTIONS_ALLOW_USE_UNSECURE_NODE_VERSION" not in workflow_text
