from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

import pytest

from modelops.monitoring.contracts import (
    MonitoringCapability,
    TaskMonitoringContract,
    UnsupportedMonitoringCapabilityError,
)


def test_incomplete_monitoring_contract_cannot_be_instantiated() -> None:
    class IncompleteContract(TaskMonitoringContract[Any, Any, Any, Any]):
        pass

    with pytest.raises(TypeError):
        IncompleteContract()  # type: ignore[abstract]


def test_unsupported_monitoring_capability_raises_typed_error() -> None:
    class MinimalContract(TaskMonitoringContract[Any, Any, Any, Any]):
        @property
        def monitoring_name(self) -> str:
            return "minimal"

        @property
        def supported_capabilities(self) -> tuple[MonitoringCapability, ...]:
            return (MonitoringCapability.PREDICTION_OBSERVATION,)

        def create_observation(self, **kwargs: Any) -> dict[str, Any]:
            return dict(kwargs)

        def validate_observation(self, observation: Any) -> dict[str, Any]:
            return dict(observation)

        def summarize_predictions(self, records: list[dict[str, Any]]) -> dict[str, Any]:
            return {"total_predictions": len(records)}

        def build_drift_report(self, **kwargs: Any) -> dict[str, Any]:
            return dict(kwargs)

        def monitoring_metadata(self) -> dict[str, Any]:
            return {"monitoring_name": self.monitoring_name}

    contract = MinimalContract()

    with pytest.raises(UnsupportedMonitoringCapabilityError, match="drift_report"):
        contract.require_capability(MonitoringCapability.DRIFT_REPORT)


def test_generic_monitoring_contracts_do_not_import_task_or_runtime_packages() -> None:
    contract_files = list(Path("src/modelops/monitoring/contracts").glob("*.py"))
    assert contract_files

    disallowed_prefixes = (
        "modelops.tasks",
        "modelops.data",
        "modelops.training",
        "modelops.evaluation",
        "mlflow",
        "sklearn",
        "fastapi",
    )

    violations: dict[Path, list[str]] = {}
    for contract_file in contract_files:
        tree = ast.parse(contract_file.read_text(encoding="utf-8"))
        imported_modules: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported_modules.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_modules.append(node.module)

        task_imports = [
            module for module in imported_modules if module.startswith(disallowed_prefixes)
        ]
        if task_imports:
            violations[contract_file] = task_imports

    assert violations == {}
