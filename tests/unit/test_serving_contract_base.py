from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

import pytest

from modelops.serving.contracts import (
    ServingCapability,
    ServingContract,
    UnsupportedServingCapabilityError,
)


def test_incomplete_serving_contract_cannot_be_instantiated() -> None:
    class IncompleteContract(ServingContract[Any, Any, Any, Any, Any]):
        pass

    with pytest.raises(TypeError):
        IncompleteContract()  # type: ignore[abstract]


def test_unsupported_capability_raises_typed_error() -> None:
    class MinimalContract(ServingContract[Any, Any, Any, Any, Any]):
        @property
        def contract_name(self) -> str:
            return "minimal"

        @property
        def supported_capabilities(self) -> tuple[ServingCapability, ...]:
            return (ServingCapability.SINGLE_PREDICTION,)

        def single_request_to_adapter_input(self, request: Any) -> Any:
            return request

        def batch_request_to_adapter_input(self, request: Any) -> Any:
            return request

        def file_content_to_batch_request(self, content: bytes) -> Any:
            return content

        def serialize_single_response(self, **kwargs: Any) -> Any:
            return kwargs

        def serialize_batch_response(self, **kwargs: Any) -> Any:
            return kwargs

    contract = MinimalContract()

    with pytest.raises(UnsupportedServingCapabilityError, match="file_batch_prediction"):
        contract.require_capability(ServingCapability.FILE_BATCH_PREDICTION)


def test_generic_serving_contracts_do_not_import_task_or_runtime_packages() -> None:
    contract_files = list(Path("src/modelops/serving/contracts").glob("*.py"))
    assert contract_files

    disallowed_prefixes = (
        "modelops.tasks",
        "modelops.training",
        "modelops.evaluation",
        "modelops.data",
        "mlflow",
        "sklearn",
        "fastapi",
    )

    imports: dict[Path, list[str]] = {}
    for contract_file in contract_files:
        tree = ast.parse(contract_file.read_text(encoding="utf-8"))
        imported_modules: list[str] = []

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported_modules.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_modules.append(node.module)

        imports[contract_file] = imported_modules

    violations = {
        contract_file: [
            module for module in imported_modules if module.startswith(disallowed_prefixes)
        ]
        for contract_file, imported_modules in imports.items()
    }

    assert {path: modules for path, modules in violations.items() if modules} == {}
