from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from typing import Any, Generic, TypeVar

RawInputT = TypeVar("RawInputT")
ValidatedInputT = TypeVar("ValidatedInputT")
ModelInputT = TypeVar("ModelInputT")
RawPredictionT = TypeVar("RawPredictionT")
OutputT = TypeVar("OutputT")


class ModelAdapter(
    ABC,
    Generic[RawInputT, ValidatedInputT, ModelInputT, RawPredictionT, OutputT],
):
    """Task-agnostic model lifecycle contract.

    Implementations own task-specific validation, preprocessing, prediction,
    and output formatting. The base contract intentionally avoids framework,
    model-library, and data-shape assumptions.
    """

    @property
    @abstractmethod
    def adapter_name(self) -> str:
        """Stable adapter identifier used by application composition."""

    @abstractmethod
    def load_model(self) -> Any:
        """Load or refresh the underlying model resources."""

    @abstractmethod
    def validate_input(self, raw_input: RawInputT) -> ValidatedInputT:
        """Validate raw caller input and return adapter-specific validated data."""

    @abstractmethod
    def preprocess(self, validated_input: ValidatedInputT) -> ModelInputT:
        """Convert validated input into the model's expected input representation."""

    @abstractmethod
    def predict(self, model_input: ModelInputT) -> RawPredictionT:
        """Run the model and return the raw prediction object."""

    @abstractmethod
    def postprocess(self, raw_prediction: RawPredictionT) -> OutputT:
        """Convert a raw prediction into the adapter's public output object."""

    @abstractmethod
    def readiness_details(self) -> Mapping[str, Any]:
        """Return adapter-specific readiness details without serving traffic."""
