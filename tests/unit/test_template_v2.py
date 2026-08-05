from __future__ import annotations

import json
import shutil

# The test harness runs fixed local validation commands without shell=True.
import subprocess  # nosec B404
import sys
from pathlib import Path
from typing import cast

import pytest
import tomllib
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_ROOT = REPO_ROOT / "templates" / "ai-modelops-template"


def _copy_template(destination: Path, **data: str) -> subprocess.CompletedProcess[str]:
    command = [
        sys.executable,
        "-m",
        "copier",
        "copy",
        str(TEMPLATE_ROOT),
        str(destination),
        "--defaults",
    ]
    for key, value in data.items():
        command.extend(["--data", f"{key}={value}"])

    return subprocess.run(  # nosec B603
        command,
        cwd=REPO_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )


def _supported_answers() -> dict[str, str]:
    return {
        "project_name": "Sentiment ModelOps Validation",
        "project_slug": "sentiment-modelops-validation",
        "package_name": "sentiment_modelops",
        "app_name": "sentiment-modelops-api",
        "model_name": "sentiment-classifier",
        "model_alias": "champion",
        "task_modality": "tabular",
        "task_type": "classification",
        "model_framework": "sklearn",
        "serving_mode": "synchronous",
        "hardware_target": "cpu",
        "target_column": "label",
        "positive_class_label": "positive",
        "negative_class_label": "negative",
    }


def _supported_image_answers() -> dict[str, str]:
    return {
        "project_name": "Image ModelOps Validation",
        "project_slug": "image-modelops-validation",
        "package_name": "image_modelops",
        "app_name": "image-modelops-api",
        "model_name": "image-classifier",
        "model_alias": "champion",
        "task_modality": "image",
        "task_type": "classification",
        "model_framework": "onnx",
        "serving_mode": "synchronous",
        "hardware_target": "cpu",
        "target_column": "label",
        "positive_class_label": "red_dominant",
        "negative_class_label": "blue_dominant",
        "enable_json_batch": "false",
        "enable_file_batch": "false",
        "enable_drift_monitoring": "true",
    }


def _supported_real_image_answers() -> dict[str, str]:
    return {
        **_supported_image_answers(),
        "image_model_profile": "densenet121",
    }


def _supported_text_answers() -> dict[str, str]:
    return {
        "project_name": "Text ModelOps Validation",
        "project_slug": "text-modelops-validation",
        "package_name": "text_modelops",
        "app_name": "text-modelops-api",
        "model_name": "text-classifier",
        "model_alias": "champion",
        "task_modality": "text",
        "task_type": "classification",
        "model_framework": "onnx",
        "serving_mode": "synchronous",
        "hardware_target": "cpu",
        "target_column": "label",
        "positive_class_label": "positive",
        "negative_class_label": "negative",
        "enable_json_batch": "true",
        "enable_file_batch": "false",
        "enable_drift_monitoring": "true",
    }


def _supported_rag_answers() -> dict[str, str]:
    return {
        "project_name": "Deterministic RAG Validation",
        "project_slug": "deterministic-rag-validation",
        "package_name": "rag_modelops",
        "app_name": "rag-modelops-api",
        "model_name": "deterministic-rag",
        "model_alias": "champion",
        "task_modality": "llm",
        "task_type": "generation",
        "model_framework": "deterministic",
        "serving_mode": "synchronous",
        "hardware_target": "cpu",
        "target_column": "label",
        "positive_class_label": "positive",
        "negative_class_label": "negative",
        "enable_json_batch": "false",
        "enable_file_batch": "false",
        "enable_drift_monitoring": "true",
    }


def test_template_v2_renders_configurable_project_version(
    tmp_path: Path,
) -> None:
    default_project = tmp_path / "generated-default-version"

    default_result = _copy_template(
        default_project,
        **_supported_answers(),
    )

    assert default_result.returncode == 0, default_result.stderr + default_result.stdout

    default_pyproject = tomllib.loads(
        (default_project / "pyproject.toml").read_text(encoding="utf-8")
    )
    assert default_pyproject["project"]["version"] == "0.1.0"

    custom_project = tmp_path / "generated-custom-version"
    custom_answers = {
        **_supported_answers(),
        "project_version": "2.3.4",
    }

    custom_result = _copy_template(
        custom_project,
        **custom_answers,
    )

    assert custom_result.returncode == 0, custom_result.stderr + custom_result.stdout

    custom_pyproject = tomllib.loads(
        (custom_project / "pyproject.toml").read_text(encoding="utf-8")
    )
    assert custom_pyproject["project"]["version"] == "2.3.4"


def test_template_v2_generates_supported_tabular_project(tmp_path: Path) -> None:
    project_dir = tmp_path / "generated"

    result = _copy_template(project_dir, **_supported_answers())

    assert result.returncode == 0, result.stderr + result.stdout
    workload = yaml.safe_load((project_dir / "configs" / "workload.yaml").read_text())
    assert workload == {
        "workload": {
            "name": "tabular_classification",
            "modality": "tabular",
            "task_type": "classification",
        },
        "contracts": {
            "model_adapter": "tabular_classification",
            "serving_contract": "tabular_classification",
            "monitoring_contract": "tabular_classification",
        },
        "runtime": {
            "framework": "sklearn",
            "serving_mode": "synchronous",
            "hardware_target": "cpu",
            "image_model_profile": "fixture",
        },
        "capabilities": {
            "single_prediction": True,
            "json_batch": True,
            "file_batch": True,
            "drift_monitoring": True,
            "retrieval": False,
            "citations": False,
            "streaming": False,
            "prometheus": True,
            "grafana": True,
            "backup_restore": True,
            "security_scans": True,
        },
    }
    assert (project_dir / "src" / "sentiment_modelops" / "composition" / "workload.py").exists()
    assert (project_dir / "src" / "sentiment_modelops" / "adapters" / "tabular.py").exists()
    assert not (project_dir / "src" / "sentiment_modelops" / "adapters" / "image.py").exists()
    assert (
        project_dir / "src" / "sentiment_modelops" / "serving" / "contracts" / "tabular.py"
    ).exists()
    assert not (
        project_dir / "src" / "sentiment_modelops" / "serving" / "contracts" / "image.py"
    ).exists()
    assert (
        project_dir / "src" / "sentiment_modelops" / "monitoring" / "contracts" / "tabular.py"
    ).exists()
    assert not (
        project_dir / "src" / "sentiment_modelops" / "monitoring" / "contracts" / "image.py"
    ).exists()
    assert (
        project_dir / "src" / "sentiment_modelops" / "tasks" / "tabular_classification"
    ).exists()
    assert not (
        project_dir / "src" / "sentiment_modelops" / "tasks" / "image_classification"
    ).exists()
    dependencies = _project_dependencies(project_dir)
    optional_dependencies = _project_optional_dependencies(project_dir)
    assert {"httpx", "mypy", "pytest", "ruff"} <= set(optional_dependencies["test"])
    assert {"bandit", "pip-audit"} <= set(optional_dependencies["security"])
    assert "pandas" in dependencies
    assert "scikit-learn" in dependencies
    assert "onnx" not in dependencies
    assert "onnxruntime" not in dependencies
    assert "pillow" not in dependencies
    assert "python-multipart" in dependencies
    routes = (project_dir / "src" / "sentiment_modelops" / "serving" / "routes.py").read_text()
    assert '"/predict/batch"' in routes
    assert _empty_source_files(project_dir / "src" / "sentiment_modelops") == []


def test_template_v2_generates_supported_image_onnx_project(tmp_path: Path) -> None:
    project_dir = tmp_path / "generated-image"

    result = _copy_template(project_dir, **_supported_image_answers())

    assert result.returncode == 0, result.stderr + result.stdout
    workload = yaml.safe_load((project_dir / "configs" / "workload.yaml").read_text())
    assert workload["workload"] == {
        "name": "image_classification",
        "modality": "image",
        "task_type": "classification",
    }
    assert workload["contracts"] == {
        "model_adapter": "image_classification",
        "serving_contract": "image_classification",
        "monitoring_contract": "image_classification",
    }
    assert workload["runtime"] == {
        "framework": "onnx",
        "serving_mode": "synchronous",
        "hardware_target": "cpu",
        "image_model_profile": "fixture",
    }
    assert workload["capabilities"]["single_prediction"] is True
    assert workload["capabilities"]["json_batch"] is False
    assert workload["capabilities"]["file_batch"] is False
    assert workload["capabilities"]["drift_monitoring"] is True
    package_root = project_dir / "src" / "image_modelops"
    assert (package_root / "adapters" / "image.py").exists()
    assert not (package_root / "adapters" / "tabular.py").exists()
    assert (package_root / "serving" / "contracts" / "image.py").exists()
    assert not (package_root / "serving" / "contracts" / "tabular.py").exists()
    assert (package_root / "monitoring" / "contracts" / "image.py").exists()
    assert not (package_root / "monitoring" / "contracts" / "tabular.py").exists()
    assert (package_root / "tasks" / "image_classification" / "model_fixture.py").exists()
    assert not (package_root / "tasks" / "tabular_classification").exists()
    dependencies = _project_dependencies(project_dir)
    optional_dependencies = _project_optional_dependencies(project_dir)
    assert {"httpx", "mypy", "pytest", "ruff"} <= set(optional_dependencies["test"])
    assert {"bandit", "pip-audit"} <= set(optional_dependencies["security"])
    assert "onnx" in dependencies
    assert "onnxruntime" in dependencies
    assert "pillow" in dependencies
    assert "python-multipart" in dependencies
    assert "pandas" not in dependencies
    assert "scikit-learn" not in dependencies
    routes = (package_root / "serving" / "routes.py").read_text()
    assert '"/predict/image"' in routes
    assert '"/predict/batch"' not in routes
    assert _empty_source_files(package_root) == []


def test_template_v2_generates_supported_text_onnx_project(tmp_path: Path) -> None:
    project_dir = tmp_path / "generated-text"

    result = _copy_template(project_dir, **_supported_text_answers())

    assert result.returncode == 0, result.stderr + result.stdout
    workload = yaml.safe_load((project_dir / "configs" / "workload.yaml").read_text())
    assert workload["workload"] == {
        "name": "text_classification",
        "modality": "text",
        "task_type": "classification",
    }
    assert workload["contracts"] == {
        "model_adapter": "text_classification",
        "serving_contract": "text_classification",
        "monitoring_contract": "text_classification",
    }
    assert workload["capabilities"]["single_prediction"] is True
    assert workload["capabilities"]["json_batch"] is True
    assert workload["capabilities"]["file_batch"] is False
    package_root = project_dir / "src" / "text_modelops"
    assert (package_root / "adapters" / "text.py").exists()
    assert (package_root / "tasks" / "text_classification" / "tokenizer.py").exists()
    assert not (package_root / "adapters" / "tabular.py").exists()
    assert not (package_root / "adapters" / "image.py").exists()
    dependencies = _project_dependencies(project_dir)
    assert "numpy" in dependencies
    assert "onnxruntime" in dependencies
    assert "onnx" not in dependencies
    assert "pandas" not in dependencies
    assert "scikit-learn" not in dependencies
    assert "pillow" not in dependencies
    assert "python-multipart" not in dependencies
    assert "onnx" in _project_optional_dependencies(project_dir)["test"]
    routes = (package_root / "serving" / "routes.py").read_text()
    assert '"/v1/predictions/text"' in routes
    assert '"/v1/predictions/text/batch"' in routes
    assert '"/predict/batch/file"' not in routes
    assert _empty_source_files(package_root) == []


def test_template_v2_generates_supported_deterministic_rag_project(tmp_path: Path) -> None:
    project_dir = tmp_path / "generated-rag"
    result = _copy_template(project_dir, **_supported_rag_answers())

    assert result.returncode == 0, result.stderr + result.stdout
    workload = yaml.safe_load((project_dir / "configs" / "workload.yaml").read_text())
    assert workload["workload"] == {
        "name": "deterministic_rag",
        "modality": "llm",
        "task_type": "generation",
    }
    assert workload["runtime"]["framework"] == "deterministic"
    assert workload["contracts"] == {
        "model_adapter": "deterministic_grounded_generation",
        "generation_adapter": "deterministic_grounded_generation",
        "prompt_contract": "deterministic_rag_prompt",
        "retriever": "in_memory_keyword",
        "rag_pipeline": "deterministic_rag",
        "serving_contract": "deterministic_rag",
        "monitoring_contract": "deterministic_rag",
    }
    assert workload["capabilities"] == {
        "single_generation": True,
        "retrieval": True,
        "citations": True,
        "streaming": False,
        "tool_calling": False,
        "structured_output": False,
        "json_batch": False,
        "file_batch": False,
        "drift_monitoring": True,
        "prometheus": True,
        "grafana": True,
        "backup_restore": True,
        "security_scans": True,
    }
    package_root = project_dir / "src" / "rag_modelops"
    for path in (
        package_root / "adapters" / "rag.py",
        package_root / "serving" / "contracts" / "rag.py",
        package_root / "monitoring" / "contracts" / "rag.py",
        package_root / "tasks" / "rag" / "pipeline.py",
    ):
        assert path.exists()
    for path in (
        package_root / "adapters" / "tabular.py",
        package_root / "adapters" / "image.py",
        package_root / "adapters" / "text.py",
        package_root / "tasks" / "tabular_classification",
        package_root / "tasks" / "image_classification",
    ):
        assert not path.exists()
    dependencies = _project_dependencies(project_dir)
    assert not dependencies & {
        "pandas",
        "scikit-learn",
        "onnx",
        "onnxruntime",
        "pillow",
        "python-multipart",
    }
    routes = (package_root / "serving" / "routes.py").read_text()
    assert '"/v1/generation/rag"' in routes
    assert '"/predict/batch"' not in routes
    assert _empty_source_files(package_root) == []


def test_template_v2_renders_real_image_profile_without_changing_ci_default(
    tmp_path: Path,
) -> None:
    project_dir = tmp_path / "real-image"
    result = _copy_template(project_dir, **_supported_real_image_answers())

    assert result.returncode == 0, result.stderr + result.stdout
    manifest = (project_dir / "configs" / "workload.yaml").read_text(encoding="utf-8")
    settings = (project_dir / "src" / "image_modelops" / "core" / "config.py").read_text(
        encoding="utf-8"
    )
    workflow = (project_dir / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")

    assert "image_model_profile: densenet121" in manifest
    assert 'image_model_profile: str = "densenet121"' in settings
    assert "--workload image" in workflow
    assert "export_densenet121_onnx.py" not in workflow
    assert "weights" not in workflow.lower()


def test_template_v2_rejects_invalid_package_name(tmp_path: Path) -> None:
    result = _copy_template(
        tmp_path / "invalid-package",
        **{**_supported_answers(), "package_name": "invalid-package"},
    )

    assert result.returncode != 0
    assert "package_name must be a valid snake_case Python package name" in (
        result.stderr + result.stdout
    )


@pytest.mark.parametrize(
    ("overrides", "expected_message"),
    [
        (
            {"task_modality": "image", "task_type": "classification"},
            "deterministic RAG generation with synchronous/cpu is fully supported",
        ),
        (
            {"task_type": "object_detection", "model_framework": "sklearn"},
            "object_detection cannot use sklearn",
        ),
        (
            {
                **_supported_rag_answers(),
                "enable_file_batch": "true",
            },
            "LLM generation cannot enable file batch",
        ),
    ],
)
def test_template_v2_rejects_unsupported_combinations(
    tmp_path: Path,
    overrides: dict[str, str],
    expected_message: str,
) -> None:
    result = _copy_template(
        tmp_path / "unsupported",
        **{**_supported_answers(), **overrides},
    )

    assert result.returncode != 0
    assert expected_message in result.stderr + result.stdout


def test_template_v2_generated_project_quality_gates(tmp_path: Path) -> None:
    project_dir = tmp_path / "quality"
    result = _copy_template(project_dir, **_supported_answers())
    assert result.returncode == 0, result.stderr + result.stdout

    unresolved = [
        path
        for path in project_dir.rglob("*")
        if path.is_file()
        and path.suffix not in {".png", ".jpg", ".jpeg", ".gif"}
        and _has_unresolved_template_syntax(path)
    ]
    assert unresolved == []

    commands = [
        [sys.executable, "-m", "ruff", "format", "."],
        [sys.executable, "-m", "ruff", "check", "."],
        [sys.executable, "-m", "ruff", "format", "--check", "."],
        [sys.executable, "-m", "pytest"],
        [sys.executable, "-m", "mypy", "src", "tests"],
    ]
    if shutil.which("docker") is not None:
        commands.append(["docker", "compose", "config"])

    for command in commands:
        check = subprocess.run(  # nosec B603
            command,
            cwd=project_dir,
            check=False,
            capture_output=True,
            text=True,
        )
        assert check.returncode == 0, json.dumps(
            {
                "command": command,
                "stdout": check.stdout,
                "stderr": check.stderr,
            },
            indent=2,
        )


def test_template_v2_generated_image_project_quality_gates(tmp_path: Path) -> None:
    project_dir = tmp_path / "image-quality"
    result = _copy_template(project_dir, **_supported_image_answers())
    assert result.returncode == 0, result.stderr + result.stdout

    unresolved = [
        path
        for path in project_dir.rglob("*")
        if path.is_file()
        and path.suffix not in {".png", ".jpg", ".jpeg", ".gif"}
        and _has_unresolved_template_syntax(path)
    ]
    assert unresolved == []

    commands = [
        [sys.executable, "-m", "ruff", "format", "."],
        [sys.executable, "-m", "ruff", "check", "."],
        [sys.executable, "-m", "ruff", "format", "--check", "."],
        [sys.executable, "-m", "pytest"],
        [sys.executable, "-m", "mypy", "src", "tests"],
    ]
    if shutil.which("docker") is not None:
        commands.append(["docker", "compose", "config"])

    for command in commands:
        check = subprocess.run(  # nosec B603
            command,
            cwd=project_dir,
            check=False,
            capture_output=True,
            text=True,
        )
        assert check.returncode == 0, json.dumps(
            {
                "command": command,
                "stdout": check.stdout,
                "stderr": check.stderr,
            },
            indent=2,
        )


def test_generated_platform_packages_do_not_import_task_modules(tmp_path: Path) -> None:
    project_dir = tmp_path / "boundaries"
    result = _copy_template(project_dir, **_supported_answers())
    assert result.returncode == 0, result.stderr + result.stdout

    package_root = project_dir / "src" / "sentiment_modelops"
    platform_roots = [
        package_root / "adapters" / "base.py",
        package_root / "serving" / "contracts" / "base.py",
        package_root / "monitoring" / "contracts" / "base.py",
    ]

    violations = {
        path: path.read_text(encoding="utf-8")
        for path in platform_roots
        if "sentiment_modelops.tasks" in path.read_text(encoding="utf-8")
    }
    assert violations == {}


def test_template_v2_renders_tabular_cicd_workflow(tmp_path: Path) -> None:
    project_dir = tmp_path / "tabular-cicd"
    result = _copy_template(project_dir, **_supported_answers())
    assert result.returncode == 0, result.stderr + result.stdout

    workflow = (project_dir / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    workflow_yaml = yaml.safe_load(workflow)
    _assert_workflow_dependencies(workflow_yaml)
    runtime_script = (project_dir / "scripts" / "ci_runtime_smoke.py").read_text(encoding="utf-8")
    assert "quality:" in workflow
    assert "security:" in workflow
    assert "docker-build:" in workflow
    assert "runtime-smoke:" in workflow
    assert "uses: gitleaks/gitleaks-action@v3" in workflow
    assert "fetch-depth: 0" in workflow
    assert "GITHUB_TOKEN:" in workflow
    assert "with: args" not in workflow
    assert "GITLEAKS_LICENSE" not in workflow
    assert "ACTIONS_ALLOW_USE_UNSECURE_NODE_VERSION" not in workflow
    assert "continue-on-error" not in workflow
    assert "python scripts/ci_runtime_smoke.py --workload tabular" in workflow
    assert "predict/batch" in runtime_script
    assert "predict/batch/file" in runtime_script
    assert "onnx" not in workflow
    assert "predict/image" not in workflow
    assert "red_dominant" not in workflow
    assert "blue_dominant" not in workflow


def test_template_v2_renders_image_cicd_workflow(tmp_path: Path) -> None:
    project_dir = tmp_path / "image-cicd"
    result = _copy_template(project_dir, **_supported_image_answers())
    assert result.returncode == 0, result.stderr + result.stdout

    workflow = (project_dir / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    workflow_yaml = yaml.safe_load(workflow)
    _assert_workflow_dependencies(workflow_yaml)
    runtime_script = (project_dir / "scripts" / "ci_runtime_smoke.py").read_text(encoding="utf-8")
    assert "quality:" in workflow
    assert "security:" in workflow
    assert "docker-build:" in workflow
    assert "runtime-smoke:" in workflow
    assert "python scripts/ci_runtime_smoke.py --workload image" in workflow
    assert "red_dominant" in runtime_script
    assert "blue_dominant" in runtime_script
    assert "predict/batch" not in workflow
    assert "predict/batch/file" not in workflow


def test_template_v2_renders_disabled_jobs_without_dangling_needs(tmp_path: Path) -> None:
    project_dir = tmp_path / "disabled-capabilities"
    result = _copy_template(
        project_dir,
        **{
            **_supported_answers(),
            "enable_security_scans": "false",
            "enable_prometheus": "false",
            "enable_grafana": "false",
            "enable_backup_restore": "false",
        },
    )
    assert result.returncode == 0, result.stderr + result.stdout

    workflow = (project_dir / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    _assert_workflow_dependencies(yaml.safe_load(workflow))
    assert "security:" not in workflow
    assert "docker-build:" in workflow
    assert "runtime-smoke:" in workflow
    assert "prometheus" not in workflow.lower()
    assert "grafana" not in workflow.lower()
    assert "backup" not in workflow.lower()


def test_template_v2_omits_docker_jobs_when_docker_is_disabled(tmp_path: Path) -> None:
    project_dir = tmp_path / "no-docker"
    result = _copy_template(project_dir, **{**_supported_answers(), "enable_docker": "false"})
    assert result.returncode == 0, result.stderr + result.stdout

    workflow = (project_dir / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    _assert_workflow_dependencies(yaml.safe_load(workflow))
    assert "docker-build:" not in workflow
    assert "docker build" not in workflow
    assert "docker compose config" not in workflow
    assert "trivy image" not in workflow


def _project_dependencies(project_dir: Path) -> set[str]:
    pyproject = tomllib.loads((project_dir / "pyproject.toml").read_text(encoding="utf-8"))
    return set(pyproject["project"]["dependencies"])


def _project_optional_dependencies(project_dir: Path) -> dict[str, list[str]]:
    pyproject = tomllib.loads((project_dir / "pyproject.toml").read_text(encoding="utf-8"))
    return cast(dict[str, list[str]], pyproject["project"]["optional-dependencies"])


def _has_unresolved_template_syntax(path: Path) -> bool:
    contents = path.read_text(encoding="utf-8").replace("${{", "")
    return "{{" in contents or "{%" in contents


def _assert_workflow_dependencies(workflow: dict[str, object]) -> None:
    jobs = workflow["jobs"]
    assert isinstance(jobs, dict)
    for job_name, job in jobs.items():
        assert isinstance(job, dict), job_name
        needs = job.get("needs", [])
        if isinstance(needs, str):
            needs = [needs]
        assert all(dependency in jobs for dependency in needs), job_name


def _empty_source_files(package_root: Path) -> list[Path]:
    return [
        path
        for path in package_root.rglob("*")
        if path.is_file() and path.name != "__init__.py" and path.stat().st_size == 0
    ]
