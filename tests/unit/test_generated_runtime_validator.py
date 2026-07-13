from __future__ import annotations

import importlib.util
import subprocess  # nosec B404
from pathlib import Path
from types import ModuleType
from typing import Protocol, cast

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]


class RuntimeValidatorModule(Protocol):
    def workload_answers(self, workload: str) -> dict[str, str]: ...

    def validate_manifest(self, project_dir: Path, workload: str) -> None: ...

    def validate_tabular_prediction(self, payload: dict[str, object]) -> None: ...

    def validate_image_prediction(
        self,
        payload: dict[str, object],
        expected_label: str,
    ) -> None: ...

    def make_png(self, color: tuple[int, int, int]) -> bytes: ...

    def stop_server(self, process: object | None) -> str: ...

    def run_runtime_validation(
        self,
        workload: str,
        *,
        output_dir: Path,
        host: str,
        port: int,
        timeout_seconds: float,
        keep_output: bool,
        start: object,
    ) -> None: ...


def load_runtime_validator() -> RuntimeValidatorModule:
    script_path = REPO_ROOT / "scripts" / "validate_generated_runtime.py"
    spec = importlib.util.spec_from_file_location("generated_runtime_validator", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    assert isinstance(module, ModuleType)
    spec.loader.exec_module(module)
    return cast(RuntimeValidatorModule, module)


runtime = load_runtime_validator()


class FakeProcess:
    def __init__(self, *, completes_after_terminate: bool = True) -> None:
        self.completes_after_terminate = completes_after_terminate
        self.terminated = False
        self.killed = False
        self._running = True

    def poll(self) -> int | None:
        return None if self._running else 0

    def terminate(self) -> None:
        self.terminated = True
        self._running = not self.completes_after_terminate

    def wait(self, timeout: float) -> int:
        if self._running:
            raise subprocess.TimeoutExpired("uvicorn", timeout)
        return 0

    def kill(self) -> None:
        self.killed = True
        self._running = False

    def communicate(self, timeout: float) -> tuple[str, None]:
        return "generated server log", None


def test_workload_answers_reject_unsupported_workload() -> None:
    with pytest.raises(ValueError, match="Unsupported workload"):
        runtime.workload_answers("unsupported")


def test_workload_answers_include_deterministic_rag() -> None:
    answers = runtime.workload_answers("rag")
    assert answers["task_modality"] == "llm"
    assert answers["model_framework"] == "deterministic"


def test_manifest_mismatch_fails(tmp_path: Path) -> None:
    manifest_path = tmp_path / "configs" / "workload.yaml"
    manifest_path.parent.mkdir()
    manifest_path.write_text("workload:\n  modality: image\n", encoding="utf-8")

    with pytest.raises(RuntimeError, match="missing"):
        runtime.validate_manifest(tmp_path, "tabular")


def test_tabular_response_validation_rejects_missing_fields() -> None:
    with pytest.raises(RuntimeError, match="missing"):
        runtime.validate_tabular_prediction({"prediction": 1})


def test_image_response_validation_requires_deterministic_label_and_probabilities() -> None:
    runtime.validate_image_prediction(
        {
            "prediction_label": "red_dominant",
            "probabilities": {"red_dominant": 0.9, "blue_dominant": 0.1},
        },
        "red_dominant",
    )

    with pytest.raises(RuntimeError, match="Expected image label"):
        runtime.validate_image_prediction(
            {
                "prediction_label": "blue_dominant",
                "probabilities": {"red_dominant": 0.1, "blue_dominant": 0.9},
            },
            "red_dominant",
        )


def test_generated_png_is_deterministic() -> None:
    assert runtime.make_png((255, 0, 0)) == runtime.make_png((255, 0, 0))


def test_stop_server_terminates_and_force_kills_when_needed() -> None:
    graceful_process = FakeProcess()
    force_kill_process = FakeProcess(completes_after_terminate=False)

    assert runtime.stop_server(graceful_process) == "generated server log"
    assert graceful_process.terminated is True
    assert graceful_process.killed is False

    runtime.stop_server(force_kill_process)
    assert force_kill_process.terminated is True
    assert force_kill_process.killed is True


def test_runtime_failure_includes_server_logs_and_cleans_up(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    process = FakeProcess()
    output_dir = tmp_path / "generated"

    monkeypatch.setattr(
        runtime,
        "generate_project",
        lambda workload, directory: runtime.workload_answers(workload),
    )
    monkeypatch.setattr(runtime, "install_generated_project", lambda directory: None)
    monkeypatch.setattr(runtime, "verify_app_import", lambda package, directory: None)
    monkeypatch.setattr(
        runtime,
        "wait_for_status",
        lambda url, **kwargs: (_ for _ in ()).throw(RuntimeError("readiness failed")),
    )

    with pytest.raises(RuntimeError, match="Server logs:\ngenerated server log"):
        runtime.run_runtime_validation(
            "tabular",
            output_dir=output_dir,
            host="127.0.0.1",
            port=8123,
            timeout_seconds=0.1,
            keep_output=False,
            start=lambda package, directory, host, port: process,
        )

    assert process.terminated is True
    assert output_dir.exists() is False


def test_runtime_success_cleans_up_generated_project(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    process = FakeProcess()
    output_dir = tmp_path / "generated"

    def generate_project(workload: str, directory: Path) -> dict[str, str]:
        directory.mkdir()
        return runtime.workload_answers(workload)

    monkeypatch.setattr(runtime, "generate_project", generate_project)
    monkeypatch.setattr(runtime, "install_generated_project", lambda directory: None)
    monkeypatch.setattr(runtime, "verify_app_import", lambda package, directory: None)
    monkeypatch.setattr(runtime, "wait_for_status", lambda url, **kwargs: None)
    monkeypatch.setattr(runtime, "run_tabular_checks", lambda base_url: None)

    runtime.run_runtime_validation(
        "tabular",
        output_dir=output_dir,
        host="127.0.0.1",
        port=8123,
        timeout_seconds=0.1,
        keep_output=False,
        start=lambda package, directory, host, port: process,
    )

    assert process.terminated is True
    assert output_dir.exists() is False
