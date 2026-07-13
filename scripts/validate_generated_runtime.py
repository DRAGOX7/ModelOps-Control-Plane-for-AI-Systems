from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Mapping
from io import BytesIO
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

REPO_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_ROOT = REPO_ROOT / "templates" / "ai-modelops-template"
SUPPORTED_WORKLOADS = frozenset({"tabular", "image", "text", "rag"})
SERVER_SHUTDOWN_TIMEOUT_SECONDS = 15


class RuntimeValidationError(RuntimeError):
    """Raised when a generated project cannot complete its runtime smoke checks."""


def workload_answers(workload: str) -> dict[str, str]:
    if workload == "tabular":
        return {
            "project_name": "Generated Tabular Runtime Validation",
            "project_slug": "generated-tabular-runtime-validation",
            "package_name": "generated_tabular_runtime",
            "app_name": "generated-tabular-runtime-api",
            "model_name": "generated-tabular-classifier",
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
    if workload == "image":
        return {
            "project_name": "Generated Image Runtime Validation",
            "project_slug": "generated-image-runtime-validation",
            "package_name": "generated_image_runtime",
            "app_name": "generated-image-runtime-api",
            "model_name": "generated-image-classifier",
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
    if workload == "text":
        return {
            "project_name": "Generated Text Runtime Validation",
            "project_slug": "generated-text-runtime-validation",
            "package_name": "generated_text_runtime",
            "app_name": "generated-text-runtime-api",
            "model_name": "generated-text-classifier",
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
    if workload == "rag":
        return {
            "project_name": "Generated RAG Runtime Validation",
            "project_slug": "generated-rag-runtime-validation",
            "package_name": "generated_rag_runtime",
            "app_name": "generated-rag-runtime-api",
            "model_name": "generated-rag",
            "model_alias": "reference",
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
    supported = ", ".join(sorted(SUPPORTED_WORKLOADS))
    raise ValueError(f"Unsupported workload: {workload}. Expected one of: {supported}.")


def validate_manifest(project_dir: Path, workload: str) -> None:
    expected = {
        "tabular": (
            "name: tabular_classification",
            "modality: tabular",
            "task_type: classification",
            "framework: sklearn",
            "serving_mode: synchronous",
            "hardware_target: cpu",
            "single_prediction: true",
            "json_batch: true",
            "file_batch: true",
        ),
        "image": (
            "name: image_classification",
            "modality: image",
            "task_type: classification",
            "framework: onnx",
            "serving_mode: synchronous",
            "hardware_target: cpu",
            "single_prediction: true",
            "json_batch: false",
            "file_batch: false",
        ),
        "text": (
            "name: text_classification",
            "modality: text",
            "task_type: classification",
            "framework: onnx",
            "serving_mode: synchronous",
            "hardware_target: cpu",
            "single_prediction: true",
            "json_batch: true",
            "file_batch: false",
        ),
        "rag": (
            "name: deterministic_rag",
            "modality: llm",
            "task_type: generation",
            "framework: deterministic",
            "serving_mode: synchronous",
            "hardware_target: cpu",
            "single_generation: true",
            "json_batch: false",
            "file_batch: false",
            "retrieval: true",
            "citations: true",
        ),
    }[workload]
    manifest_path = project_dir / "configs" / "workload.yaml"
    if not manifest_path.is_file():
        raise RuntimeValidationError(f"Generated project is missing {manifest_path}.")
    manifest = manifest_path.read_text(encoding="utf-8")
    missing = [entry for entry in expected if entry not in manifest]
    if missing:
        raise RuntimeValidationError(
            f"Generated {workload} workload manifest is missing: {', '.join(missing)}."
        )


def choose_port(host: str) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind((host, 0))
        return int(listener.getsockname()[1])


def run_command(command: list[str], *, cwd: Path) -> None:
    result = subprocess.run(command, cwd=cwd, check=False, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeValidationError(
            f"Command failed ({' '.join(command)}):\n{result.stdout}\n{result.stderr}"
        )


def generate_project(workload: str, project_dir: Path) -> dict[str, str]:
    answers = workload_answers(workload)
    suffix = uuid4().hex[:8]
    answers["project_slug"] = f"{answers['project_slug']}-{suffix}"
    answers["package_name"] = f"{answers['package_name']}_{suffix}"
    command = [
        sys.executable,
        "-m",
        "copier",
        "copy",
        str(TEMPLATE_ROOT),
        str(project_dir),
        "--defaults",
    ]
    for key, value in answers.items():
        command.extend(["--data", f"{key}={value}"])
    run_command(command, cwd=REPO_ROOT)
    validate_manifest(project_dir, workload)
    return answers


def install_generated_project(project_dir: Path) -> None:
    command = [sys.executable, "-m", "pip", "install", "--editable", str(project_dir)]
    run_command(command, cwd=project_dir)


def verify_app_import(package_name: str, project_dir: Path) -> None:
    run_command(
        [sys.executable, "-c", f"import {package_name}.serving.app"],
        cwd=project_dir,
    )


def start_server(
    package_name: str,
    project_dir: Path,
    host: str,
    port: int,
) -> subprocess.Popen[str]:
    log_path = project_dir / ".runtime-server.log"
    log_file = log_path.open("w", encoding="utf-8")
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            f"{package_name}.serving.app:app",
            "--host",
            host,
            "--port",
            str(port),
            "--log-level",
            "warning",
        ],
        cwd=project_dir,
        env={**os.environ, "PYTHONUNBUFFERED": "1"},
        stdout=log_file,
        stderr=subprocess.STDOUT,
        text=True,
    )
    process._modelops_log_file = log_file
    process._modelops_log_path = log_path
    return process


def stop_server(process: subprocess.Popen[str] | None) -> str:
    if process is None:
        return ""
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=SERVER_SHUTDOWN_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=SERVER_SHUTDOWN_TIMEOUT_SECONDS)
    log_file = getattr(process, "_modelops_log_file", None)
    if log_file is not None:
        log_file.close()
    log_path = getattr(process, "_modelops_log_path", None)
    if isinstance(log_path, Path) and log_path.is_file():
        return log_path.read_text(encoding="utf-8")
    try:
        stdout, _ = process.communicate(timeout=1)
    except subprocess.TimeoutExpired:
        return "<server output unavailable>"
    return stdout or ""


def request(
    method: str,
    url: str,
    *,
    body: bytes | None = None,
    headers: Mapping[str, str] | None = None,
) -> tuple[int, bytes]:
    http_request = Request(url, data=body, headers=dict(headers or {}), method=method)
    try:
        with urlopen(http_request, timeout=5) as response:  # nosec B310 - local smoke server
            return response.status, response.read()
    except HTTPError as exc:
        return exc.code, exc.read()
    except URLError as exc:
        raise RuntimeValidationError(f"HTTP request failed for {url}: {exc.reason}") from exc


def wait_for_status(url: str, *, expected_status: int, timeout_seconds: float) -> None:
    deadline = time.monotonic() + timeout_seconds
    last_status: int | None = None
    while time.monotonic() < deadline:
        try:
            status, _ = request("GET", url)
            last_status = status
            if status == expected_status:
                return
        except RuntimeValidationError:
            pass
        time.sleep(0.25)
    raise RuntimeValidationError(
        f"Timed out waiting for {url} to return {expected_status}; last status was {last_status}."
    )


def parse_json_response(body: bytes) -> dict[str, Any]:
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as exc:
        raise RuntimeValidationError("Runtime endpoint returned invalid JSON.") from exc
    if not isinstance(payload, dict):
        raise RuntimeValidationError("Runtime endpoint returned a non-object JSON response.")
    return payload


def validate_tabular_prediction(payload: Mapping[str, Any]) -> None:
    required = {"model_name", "model_alias", "prediction", "prediction_label"}
    missing = required - payload.keys()
    if missing:
        missing_fields = ", ".join(sorted(missing))
        raise RuntimeValidationError(f"Tabular prediction response is missing: {missing_fields}.")


def validate_image_prediction(payload: Mapping[str, Any], expected_label: str) -> None:
    if payload.get("prediction_label") != expected_label:
        raise RuntimeValidationError(
            f"Expected image label {expected_label}, received {payload.get('prediction_label')}."
        )
    probabilities = payload.get("probabilities")
    expected_labels = {"red_dominant", "blue_dominant"}
    if not isinstance(probabilities, dict) or set(probabilities) != expected_labels:
        raise RuntimeValidationError("Image prediction response is missing class probabilities.")
    if not all(isinstance(value, float) for value in probabilities.values()):
        raise RuntimeValidationError("Image prediction probabilities must be numeric.")


def make_png(color: tuple[int, int, int]) -> bytes:
    from PIL import Image

    image = Image.new("RGB", (64, 64), color=color)
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def multipart_file_body(filename: str, content: bytes, content_type: str) -> tuple[bytes, str]:
    boundary = f"----modelops-{uuid4().hex}"
    body = b"".join(
        [
            f"--{boundary}\r\n".encode(),
            f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode(),
            f"Content-Type: {content_type}\r\n\r\n".encode(),
            content,
            f"\r\n--{boundary}--\r\n".encode(),
        ]
    )
    return body, f"multipart/form-data; boundary={boundary}"


def run_tabular_checks(base_url: str) -> None:
    single_status, single_body = request(
        "POST",
        f"{base_url}/predict",
        body=json.dumps({"example_feature": 1.0}).encode(),
        headers={"Content-Type": "application/json"},
    )
    if single_status != 200:
        raise RuntimeValidationError(f"Tabular single prediction returned {single_status}.")
    validate_tabular_prediction(parse_json_response(single_body))

    batch_status, batch_body = request(
        "POST",
        f"{base_url}/predict/batch",
        body=json.dumps({"records": [{"example_feature": 0.0}, {"example_feature": 1.0}]}).encode(),
        headers={"Content-Type": "application/json"},
    )
    if batch_status != 200:
        raise RuntimeValidationError(f"Tabular JSON batch prediction returned {batch_status}.")
    batch_payload = parse_json_response(batch_body)
    if batch_payload.get("row_count") != 2 or len(batch_payload.get("predictions", [])) != 2:
        raise RuntimeValidationError("Tabular JSON batch response did not contain two predictions.")

    csv_body, multipart_content_type = multipart_file_body(
        "records.csv",
        b"example_feature\n0.0\n1.0\n",
        "text/csv",
    )
    csv_status, csv_response = request(
        "POST",
        f"{base_url}/predict/batch/file",
        body=csv_body,
        headers={"Content-Type": multipart_content_type},
    )
    if csv_status != 200:
        raise RuntimeValidationError(f"Tabular CSV batch prediction returned {csv_status}.")
    if parse_json_response(csv_response).get("row_count") != 2:
        raise RuntimeValidationError("Tabular CSV batch response did not contain two predictions.")

    invalid_status, _ = request(
        "POST",
        f"{base_url}/predict",
        body=json.dumps({"wrong_feature": 1.0}).encode(),
        headers={"Content-Type": "application/json"},
    )
    if invalid_status < 400:
        raise RuntimeValidationError("Tabular invalid feature input did not fail safely.")


def run_image_checks(base_url: str) -> None:
    for expected_label, color in (("red_dominant", (255, 0, 0)), ("blue_dominant", (0, 0, 255))):
        image_body, multipart_content_type = multipart_file_body(
            f"{expected_label}.png",
            make_png(color),
            "image/png",
        )
        status, response = request(
            "POST",
            f"{base_url}/predict/image",
            body=image_body,
            headers={"Content-Type": multipart_content_type},
        )
        if status != 200:
            raise RuntimeValidationError(
                f"Image prediction for {expected_label} returned {status}."
            )
        validate_image_prediction(parse_json_response(response), expected_label)

    corrupt_body, multipart_content_type = multipart_file_body(
        "broken.png", b"not-an-image", "image/png"
    )
    corrupt_status, _ = request(
        "POST",
        f"{base_url}/predict/image",
        body=corrupt_body,
        headers={"Content-Type": multipart_content_type},
    )
    if corrupt_status < 400:
        raise RuntimeValidationError("Corrupted image input did not fail safely.")

    mime_body, multipart_content_type = multipart_file_body(
        "image.txt", b"not-an-image", "text/plain"
    )
    mime_status, _ = request(
        "POST",
        f"{base_url}/predict/image",
        body=mime_body,
        headers={"Content-Type": multipart_content_type},
    )
    if mime_status < 400:
        raise RuntimeValidationError("Unsupported image MIME input did not fail safely.")


def run_text_checks(base_url: str) -> None:
    for text, expected in (
        ("I love this product", "positive"),
        ("I hate this product", "negative"),
    ):
        status, response = request(
            "POST",
            f"{base_url}/v1/predictions/text",
            body=json.dumps({"text": text}).encode(),
            headers={"Content-Type": "application/json"},
        )
        if status != 200 or parse_json_response(response).get("prediction_label") != expected:
            raise RuntimeValidationError(f"Text prediction did not produce {expected}.")
    status, response = request(
        "POST",
        f"{base_url}/v1/predictions/text/batch",
        body=json.dumps(
            {"records": [{"text": "I love this product"}, {"text": "I hate this product"}]}
        ).encode(),
        headers={"Content-Type": "application/json"},
    )
    labels = [
        item.get("prediction_label")
        for item in parse_json_response(response).get("predictions", [])
    ]
    if status != 200 or labels != ["positive", "negative"]:
        raise RuntimeValidationError("Text JSON batch response was invalid.")
    invalid_status, _ = request(
        "POST",
        f"{base_url}/v1/predictions/text",
        body=json.dumps({"text": "   "}).encode(),
        headers={"Content-Type": "application/json"},
    )
    if invalid_status < 400:
        raise RuntimeValidationError("Empty text input did not fail safely.")


def run_rag_checks(base_url: str) -> None:
    status, response = request(
        "POST",
        f"{base_url}/v1/generation/rag",
        body=json.dumps({"question": "What does ModelOps manage?", "top_k": 2}).encode(),
        headers={"Content-Type": "application/json"},
    )
    payload = parse_json_response(response)
    if status != 200 or not payload.get("answer"):
        raise RuntimeValidationError(f"RAG generation returned {status} without an answer.")
    if payload.get("citations") != ["doc-modelops"]:
        raise RuntimeValidationError("RAG citations did not reference the grounded document.")
    if payload.get("retrieved_documents") != ["doc-modelops"]:
        raise RuntimeValidationError("RAG retrieval ordering was not deterministic.")

    for body, label in (
        ({"question": "What is unrelated?"}, "unknown question"),
        ({"question": "   "}, "empty question"),
        ({"question": "What does ModelOps manage?", "top_k": 6}, "invalid top_k"),
    ):
        invalid_status, _ = request(
            "POST",
            f"{base_url}/v1/generation/rag",
            body=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
        )
        if invalid_status < 400:
            raise RuntimeValidationError(f"RAG {label} did not fail safely.")


def run_runtime_validation(
    workload: str,
    *,
    output_dir: Path,
    host: str,
    port: int,
    timeout_seconds: float,
    keep_output: bool,
    start: Callable[[str, Path, str, int], subprocess.Popen[str]] = start_server,
) -> None:
    answers = workload_answers(workload)
    project_dir = output_dir.resolve()
    process: subprocess.Popen[str] | None = None
    stage = "prepare output directory"
    if project_dir.exists():
        raise RuntimeValidationError(f"Output directory already exists: {project_dir}")

    try:
        stage = "generate project"
        answers = generate_project(workload, project_dir)
        stage = "install generated project"
        install_generated_project(project_dir)
        stage = "import generated app"
        verify_app_import(answers["package_name"], project_dir)
        stage = "start Uvicorn"
        process = start(answers["package_name"], project_dir, host, port)
        base_url = f"http://{host}:{port}"
        stage = "wait for liveness"
        wait_for_status(f"{base_url}/health", expected_status=200, timeout_seconds=timeout_seconds)
        stage = "wait for readiness"
        wait_for_status(
            f"{base_url}/v1/health/ready",
            expected_status=200,
            timeout_seconds=timeout_seconds,
        )
        stage = "run workload requests"
        if workload == "tabular":
            run_tabular_checks(base_url)
        elif workload == "image":
            run_image_checks(base_url)
        elif workload == "text":
            run_text_checks(base_url)
        else:
            run_rag_checks(base_url)
    except Exception as exc:
        logs = stop_server(process)
        process = None
        detail = f"{workload} runtime: FAIL during {stage} - {exc}"
        if logs:
            detail = f"{detail}\nServer logs:\n{logs}"
        raise RuntimeValidationError(detail) from exc
    finally:
        if process is not None:
            stop_server(process)
        if not keep_output:
            shutil.rmtree(project_dir, ignore_errors=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate a generated Template v2 project at runtime."
    )
    parser.add_argument("--workload", required=True, choices=sorted(SUPPORTED_WORKLOADS))
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--keep-output", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    port = args.port or choose_port(args.host)
    output_dir = args.output_dir or (
        Path(tempfile.gettempdir()) / f"modelops-{args.workload}-runtime-{uuid4().hex}"
    )
    try:
        run_runtime_validation(
            args.workload,
            output_dir=output_dir,
            host=args.host,
            port=port,
            timeout_seconds=args.timeout,
            keep_output=args.keep_output,
        )
    except RuntimeValidationError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"{args.workload} runtime: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
