from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from modelops.reference_workloads.image_classification.adapter import (
    ImageClassificationAdapter,
)
from modelops.reference_workloads.image_classification.api_contract import (
    ImageClassificationServingContract,
)
from modelops.reference_workloads.image_classification.monitoring_contract import (
    ImageClassificationMonitoringContract,
)


@dataclass(frozen=True)
class ImageWorkloadComponents:
    adapter: ImageClassificationAdapter
    serving_contract: ImageClassificationServingContract
    monitoring_contract: ImageClassificationMonitoringContract


def get_image_workload_components(model_path: Path) -> ImageWorkloadComponents:
    return _get_image_workload_components(str(model_path))


@lru_cache
def _get_image_workload_components(model_path: str) -> ImageWorkloadComponents:
    return ImageWorkloadComponents(
        adapter=ImageClassificationAdapter(model_path=Path(model_path)),
        serving_contract=ImageClassificationServingContract(),
        monitoring_contract=ImageClassificationMonitoringContract(),
    )
