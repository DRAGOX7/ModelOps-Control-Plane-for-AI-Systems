from __future__ import annotations

import ast
import importlib
from pathlib import Path
from typing import Any

import pytest

from modelops.adapters.base import ModelAdapter
from modelops.adapters.errors import (
    AdapterAlreadyRegisteredError,
    AdapterNotFoundError,
)
from modelops.adapters.factory import AdapterRegistry


class FakeAdapter(
    ModelAdapter[dict[str, Any], dict[str, Any], dict[str, Any], int, dict[str, Any]]
):
    def __init__(self, *, threshold: float = 0.5) -> None:
        self.threshold = threshold

    @property
    def adapter_name(self) -> str:
        return "fake"

    def load_model(self) -> None:
        return None

    def validate_input(self, raw_input: dict[str, Any]) -> dict[str, Any]:
        return raw_input

    def preprocess(self, validated_input: dict[str, Any]) -> dict[str, Any]:
        return validated_input

    def predict(self, model_input: dict[str, Any]) -> int:
        return int(float(model_input["value"]) >= self.threshold)

    def postprocess(self, raw_prediction: int) -> dict[str, Any]:
        return {"prediction": raw_prediction}

    def readiness_details(self) -> dict[str, Any]:
        return {"ready": True}


PROJECT_ROOT = Path(__file__).resolve().parents[2]
ADAPTER_ROOT = PROJECT_ROOT / "src" / "modelops" / "adapters"
DISALLOWED_ADAPTER_IMPORT_PREFIXES = (
    "fastapi",
    "pydantic",
    "mlflow",
    "modelops.data",
    "modelops.evaluation",
    "modelops.serving",
    "modelops.tasks",
    "modelops.training",
)


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    imports: set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module)

    return imports


def test_registration_succeeds_and_registered_adapter_can_be_created() -> None:
    registry = AdapterRegistry()

    registry.register("fake", FakeAdapter)
    adapter = registry.create("fake", threshold=0.75)

    assert isinstance(adapter, FakeAdapter)
    assert adapter.threshold == 0.75


def test_each_create_call_returns_an_independent_instance() -> None:
    registry = AdapterRegistry()
    registry.register("fake", FakeAdapter)

    first = registry.create("fake")
    second = registry.create("fake")

    assert first is not second


def test_available_adapter_names_are_deterministic() -> None:
    registry = AdapterRegistry()
    registry.register("zeta", FakeAdapter)
    registry.register("alpha", FakeAdapter)

    assert registry.available_adapters() == ("alpha", "zeta")


def test_unknown_adapter_raises_typed_error() -> None:
    registry = AdapterRegistry()

    with pytest.raises(AdapterNotFoundError, match="unknown adapter"):
        registry.create("missing")


def test_duplicate_registration_raises_typed_error() -> None:
    registry = AdapterRegistry()
    registry.register("fake", FakeAdapter)

    with pytest.raises(AdapterAlreadyRegisteredError, match="already registered"):
        registry.register("fake", FakeAdapter)


def test_duplicate_registration_can_be_explicitly_replaced() -> None:
    registry = AdapterRegistry()
    registry.register("fake", FakeAdapter)

    registry.register(
        "fake",
        lambda *, threshold=0.9: FakeAdapter(threshold=threshold),
        replace=True,
    )

    adapter = registry.create("fake")
    assert isinstance(adapter, FakeAdapter)
    assert adapter.threshold == 0.9


def test_constructor_arguments_are_passed_safely() -> None:
    registry = AdapterRegistry()
    registry.register("fake", FakeAdapter)

    adapter = registry.create("fake", threshold=0.2)

    assert isinstance(adapter, FakeAdapter)
    assert adapter.predict({"value": 0.25}) == 1


def test_factory_does_not_use_arbitrary_imports() -> None:
    source = (ADAPTER_ROOT / "factory.py").read_text(encoding="utf-8")

    assert "importlib" not in source
    assert "__import__" not in source


def test_modelops_adapters_do_not_import_task_specific_or_framework_packages() -> None:
    violations: list[str] = []

    for path in ADAPTER_ROOT.glob("*.py"):
        for imported_module in _imported_modules(path):
            if imported_module.startswith(DISALLOWED_ADAPTER_IMPORT_PREFIXES):
                violations.append(f"{path.relative_to(PROJECT_ROOT)} imports {imported_module}")

    assert violations == []


def test_adapter_modules_import_without_cycles() -> None:
    for module_name in [
        "modelops.adapters",
        "modelops.adapters.base",
        "modelops.adapters.errors",
        "modelops.adapters.factory",
    ]:
        importlib.import_module(module_name)
