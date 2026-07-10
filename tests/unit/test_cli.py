from __future__ import annotations

import inspect
from pathlib import Path
from types import SimpleNamespace

import pytest
import tomllib
from typer.testing import CliRunner

from modelops.cli import main

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_info_command_remains_registered() -> None:
    assert any(command.callback is main.info for command in main.app.registered_commands)
    assert inspect.signature(main.info).return_annotation is None


def test_info_command_output_is_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = SimpleNamespace(
        app_name="ModelOps Control Plane",
        app_env="test",
        mlflow_tracking_uri="http://mlflow.test:5000",
    )
    monkeypatch.setattr(main, "get_settings", lambda: settings)

    result = CliRunner().invoke(main.app)

    assert result.exit_code == 0
    assert result.stdout == (
        "App: ModelOps Control Plane\nEnvironment: test\nMLflow URI: http://mlflow.test:5000\n"
    )


def test_cli_dependency_and_mypy_strictness_are_declared() -> None:
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    assert "typer>=0.26,<0.27" in pyproject["project"]["dependencies"]
    assert (
        "typer>=0.26,<0.27"
        in (REPO_ROOT / "requirements-api.txt").read_text(encoding="utf-8").splitlines()
    )
    assert pyproject["tool"]["mypy"]["strict"] is True
    assert "disable_error_code" not in pyproject["tool"]["mypy"]
