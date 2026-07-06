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
