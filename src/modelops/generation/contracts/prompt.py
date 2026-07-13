"""Prompt construction contract kept separate from provider adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence

from modelops.generation.contracts.errors import PromptContractError
from modelops.generation.contracts.types import GenerationMessage
from modelops.retrieval.contracts.types import RetrievedDocument


class PromptContract(ABC):
    """Versioned, auditable prompt and message construction contract."""

    @property
    @abstractmethod
    def prompt_id(self) -> str:
        """Return a stable prompt identifier."""

    @property
    @abstractmethod
    def prompt_version(self) -> str:
        """Return the version of the prompt template."""

    @abstractmethod
    def validate_variables(self, variables: Mapping[str, str]) -> None:
        """Validate variables before rendering."""

    @abstractmethod
    def build_messages(
        self,
        variables: Mapping[str, str],
        context: Sequence[RetrievedDocument] = (),
    ) -> tuple[GenerationMessage, ...]:
        """Build provider-neutral messages from variables and retrieved context."""

    @abstractmethod
    def output_schema(self) -> Mapping[str, object] | None:
        """Describe expected structured output, if any."""

    @abstractmethod
    def redaction_policy(self) -> str:
        """Describe what prompt data is excluded from audit records."""

    def require_version(self, expected: str) -> None:
        if self.prompt_version != expected:
            raise PromptContractError(
                f"Prompt version '{self.prompt_version}' does not match '{expected}'."
            )
