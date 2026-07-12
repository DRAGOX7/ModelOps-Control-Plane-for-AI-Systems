from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from modelops.reference_workloads.text_classification.adapter import TextClassificationAdapter
from modelops.reference_workloads.text_classification.api_contract import (
    TextClassificationServingContract,
)
from modelops.reference_workloads.text_classification.model_fixture import generate_fixture_model
from modelops.reference_workloads.text_classification.monitoring_contract import (
    TextClassificationMonitoringContract,
)


@dataclass(frozen=True)
class TextWorkloadComponents:
    adapter: TextClassificationAdapter
    serving_contract: TextClassificationServingContract
    monitoring_contract: TextClassificationMonitoringContract


def get_text_workload_components(model_path: Path) -> TextWorkloadComponents:
    return _get_text_workload_components(str(model_path))


@lru_cache
def _get_text_workload_components(model_path: str) -> TextWorkloadComponents:
    path = Path(model_path)
    if not path.exists():
        generate_fixture_model(path)
    return TextWorkloadComponents(
        adapter=TextClassificationAdapter(model_path=path),
        serving_contract=TextClassificationServingContract(),
        monitoring_contract=TextClassificationMonitoringContract(),
    )
