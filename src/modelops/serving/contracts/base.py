from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Generic, TypeVar

from modelops.serving.contracts.errors import UnsupportedServingCapabilityError

SingleRequestT = TypeVar("SingleRequestT")
BatchRequestT = TypeVar("BatchRequestT")
AdapterInputT = TypeVar("AdapterInputT")
SingleResponseT = TypeVar("SingleResponseT")
BatchResponseT = TypeVar("BatchResponseT")


class ServingCapability(str, Enum):
    SINGLE_PREDICTION = "single_prediction"
    JSON_BATCH_PREDICTION = "json_batch_prediction"
    FILE_BATCH_PREDICTION = "file_batch_prediction"


class ServingContract(
    ABC,
    Generic[
        SingleRequestT,
        BatchRequestT,
        AdapterInputT,
        SingleResponseT,
        BatchResponseT,
    ],
):
    """Transport-facing API contract for a selected serving workload."""

    @property
    @abstractmethod
    def contract_name(self) -> str:
        """Stable contract identifier."""

    @property
    @abstractmethod
    def supported_capabilities(self) -> tuple[ServingCapability, ...]:
        """Capabilities implemented by this API contract."""

    def require_capability(self, capability: ServingCapability) -> None:
        if capability not in self.supported_capabilities:
            raise UnsupportedServingCapabilityError(
                contract_name=self.contract_name,
                capability=capability.value,
            )

    @abstractmethod
    def single_request_to_adapter_input(self, request: SingleRequestT) -> AdapterInputT:
        """Convert a validated single prediction request into adapter input."""

    @abstractmethod
    def batch_request_to_adapter_input(self, request: BatchRequestT) -> AdapterInputT:
        """Convert a validated JSON batch request into adapter input."""

    @abstractmethod
    def file_content_to_batch_request(self, content: bytes) -> BatchRequestT:
        """Convert uploaded file content into a validated batch request."""

    @abstractmethod
    def serialize_single_response(self, **kwargs: Any) -> SingleResponseT:
        """Serialize adapter output into the public single prediction response."""
