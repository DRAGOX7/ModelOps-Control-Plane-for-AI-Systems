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


def get_image_workload_components(
    model_path: Path,
    *,
    profile: str = "fixture",
    labels_path: Path | None = None,
    metadata_path: Path | None = None,
    input_size: int | None = None,
) -> ImageWorkloadComponents:
    return _get_image_workload_components(
        str(model_path),
        profile,
        str(labels_path) if labels_path is not None else None,
        str(metadata_path) if metadata_path is not None else None,
        input_size,
    )


@lru_cache
def _get_image_workload_components(
    model_path: str,
    profile: str,
    labels_path: str | None,
    metadata_path: str | None,
    input_size: int | None,
) -> ImageWorkloadComponents:
    return ImageWorkloadComponents(
        adapter=ImageClassificationAdapter(
            model_path=Path(model_path),
            profile=profile,
            labels_path=Path(labels_path) if labels_path is not None else None,
            metadata_path=Path(metadata_path) if metadata_path is not None else None,
            input_size=input_size,
        ),
        serving_contract=ImageClassificationServingContract(),
        monitoring_contract=ImageClassificationMonitoringContract(),
    )
