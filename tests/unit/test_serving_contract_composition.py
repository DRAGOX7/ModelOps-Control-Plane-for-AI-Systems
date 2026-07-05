from __future__ import annotations

from pathlib import Path


def test_application_composition_pairs_selected_adapter_and_contract() -> None:
    from modelops.serving.adapters import get_workload_components

    adapter, contract, monitoring_contract = get_workload_components()

    assert adapter.adapter_name == "tabular_breast_cancer"
    assert contract.contract_name == "tabular_breast_cancer"
    assert monitoring_contract.monitoring_name == "tabular_breast_cancer"


def test_generic_adapter_package_does_not_import_task_packages() -> None:
    adapter_files = list(Path("src/modelops/adapters").glob("*.py"))
    assert adapter_files

    violations: dict[Path, list[str]] = {}
    for adapter_file in adapter_files:
        imported_lines = [
            line.strip()
            for line in adapter_file.read_text(encoding="utf-8").splitlines()
            if line.startswith("import ") or line.startswith("from ")
        ]
        task_imports = [line for line in imported_lines if "modelops.tasks" in line]
        if task_imports:
            violations[adapter_file] = task_imports

    assert violations == {}
