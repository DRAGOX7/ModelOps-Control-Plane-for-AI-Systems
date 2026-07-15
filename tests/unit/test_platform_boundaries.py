from __future__ import annotations

import ast
import importlib
from pathlib import Path

from modelops.domain import breast_cancer as legacy_breast_cancer
from modelops.serving.prediction import CLASS_LABELS as LEGACY_CLASS_LABELS

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = PROJECT_ROOT / "src"

PLATFORM_MODULE_FILES = [
    SRC_ROOT / "modelops" / "adapters" / "__init__.py",
    SRC_ROOT / "modelops" / "adapters" / "base.py",
    SRC_ROOT / "modelops" / "adapters" / "errors.py",
    SRC_ROOT / "modelops" / "adapters" / "factory.py",
    SRC_ROOT / "modelops" / "audit" / "logger.py",
    SRC_ROOT / "modelops" / "backup" / "artifacts.py",
    SRC_ROOT / "modelops" / "core" / "config.py",
    SRC_ROOT / "modelops" / "core" / "logging.py",
    SRC_ROOT / "modelops" / "registry" / "model_registry.py",
    SRC_ROOT / "modelops" / "registry" / "promotion.py",
    SRC_ROOT / "modelops" / "registry" / "rollback.py",
    SRC_ROOT / "modelops" / "serving" / "auth.py",
    SRC_ROOT / "modelops" / "serving" / "errors.py",
    SRC_ROOT / "modelops" / "serving" / "logging.py",
    SRC_ROOT / "modelops" / "serving" / "metrics.py",
    SRC_ROOT / "modelops" / "serving" / "model_loader.py",
    SRC_ROOT / "modelops" / "serving" / "rate_limit.py",
    SRC_ROOT / "modelops" / "serving" / "timeout.py",
    SRC_ROOT / "modelops" / "persistence" / "contracts.py",
    SRC_ROOT / "modelops" / "persistence" / "errors.py",
    SRC_ROOT / "modelops" / "persistence" / "artifacts.py",
    SRC_ROOT / "modelops" / "persistence" / "sqlite.py",
    SRC_ROOT / "modelops" / "persistence" / "postgres.py",
]

DISALLOWED_PLATFORM_IMPORT_PREFIXES = (
    "modelops.data",
    "modelops.domain",
    "modelops.evaluation",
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


def test_reusable_platform_modules_do_not_import_task_specific_packages() -> None:
    violations: list[str] = []

    for module_path in PLATFORM_MODULE_FILES:
        for imported_module in _imported_modules(module_path):
            if imported_module.startswith(DISALLOWED_PLATFORM_IMPORT_PREFIXES):
                relative_path = module_path.relative_to(PROJECT_ROOT)
                violations.append(f"{relative_path} imports {imported_module}")

    assert violations == []


def test_tabular_breast_cancer_feature_order_matches_legacy_contract() -> None:
    contract = importlib.import_module("modelops.tasks.tabular_breast_cancer.contract")
    assert contract.get_breast_cancer_feature_columns() == [
        "mean radius",
        "mean texture",
        "mean perimeter",
        "mean area",
        "mean smoothness",
        "mean compactness",
        "mean concavity",
        "mean concave points",
        "mean symmetry",
        "mean fractal dimension",
        "radius error",
        "texture error",
        "perimeter error",
        "area error",
        "smoothness error",
        "compactness error",
        "concavity error",
        "concave points error",
        "symmetry error",
        "fractal dimension error",
        "worst radius",
        "worst texture",
        "worst perimeter",
        "worst area",
        "worst smoothness",
        "worst compactness",
        "worst concavity",
        "worst concave points",
        "worst symmetry",
        "worst fractal dimension",
    ]
    assert contract.BREAST_CANCER_FEATURE_COLUMN_NAMES == (
        legacy_breast_cancer.BREAST_CANCER_FEATURE_COLUMN_NAMES
    )


def test_tabular_breast_cancer_class_label_mapping_is_stable() -> None:
    contract = importlib.import_module("modelops.tasks.tabular_breast_cancer.contract")
    assert contract.BREAST_CANCER_CLASS_LABELS == {
        0: "malignant",
        1: "benign",
    }
    assert LEGACY_CLASS_LABELS == contract.BREAST_CANCER_CLASS_LABELS


def test_legacy_breast_cancer_imports_reexport_task_contract() -> None:
    contract = importlib.import_module("modelops.tasks.tabular_breast_cancer.contract")
    assert legacy_breast_cancer.BREAST_CANCER_FEATURE_COLUMN_NAMES is (
        contract.BREAST_CANCER_FEATURE_COLUMN_NAMES
    )
    assert legacy_breast_cancer.BREAST_CANCER_FEATURE_FIELD_NAMES is (
        contract.BREAST_CANCER_FEATURE_FIELD_NAMES
    )
    assert legacy_breast_cancer.build_breast_cancer_feature_frame is (
        contract.build_breast_cancer_feature_frame
    )


def test_boundary_modules_import_without_cycles() -> None:
    for module_name in [
        "modelops.tasks",
        "modelops.tasks.tabular_breast_cancer",
        "modelops.tasks.tabular_breast_cancer.adapter",
        "modelops.tasks.tabular_breast_cancer.contract",
        "modelops.domain.breast_cancer",
        "modelops.serving.adapters",
        "modelops.serving.schemas",
        "modelops.serving.prediction",
        "modelops.serving.batch_prediction",
        "modelops.training.train",
    ]:
        importlib.import_module(module_name)
