"""Versioned deterministic grounded prompt contract."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from modelops.generation.contracts import GenerationMessage, GenerationRole, PromptContract
from modelops.generation.contracts.errors import PromptContractError
from modelops.reference_workloads.rag.contract import (
    RAG_MAX_CONTEXT_CHARACTERS,
    RAG_MAX_QUESTION_CHARACTERS,
    RAG_PROMPT_ID,
    RAG_PROMPT_VERSION,
)
from modelops.retrieval.contracts import RetrievedDocument


class DeterministicRAGPromptContract(PromptContract):
    def __init__(
        self,
        *,
        max_question_characters: int = RAG_MAX_QUESTION_CHARACTERS,
        max_context_characters: int = RAG_MAX_CONTEXT_CHARACTERS,
        version: str = RAG_PROMPT_VERSION,
    ) -> None:
        self.max_question_characters = max_question_characters
        self.max_context_characters = max_context_characters
        self.version = version

    @property
    def prompt_id(self) -> str:
        return RAG_PROMPT_ID

    @property
    def prompt_version(self) -> str:
        return self.version

    def validate_variables(self, variables: Mapping[str, str]) -> None:
        question = variables.get("query", "")
        if not question.strip():
            raise PromptContractError("RAG question must not be empty or whitespace-only.")
        if len(question) > self.max_question_characters:
            raise PromptContractError("RAG question exceeds the maximum character count.")

    def build_messages(
        self,
        variables: Mapping[str, str],
        context: Sequence[RetrievedDocument] = (),
    ) -> tuple[GenerationMessage, ...]:
        self.validate_variables(variables)
        context_parts: list[str] = []
        total_length = 0
        for document in context:
            part = f"[{document.document_id}] {document.text}"
            if total_length + len(part) > self.max_context_characters:
                raise PromptContractError("Retrieved context exceeds the maximum character budget.")
            context_parts.append(part)
            total_length += len(part)
        return (
            GenerationMessage(
                role=GenerationRole.SYSTEM,
                content="Answer only from the retrieved context and cite document IDs.",
            ),
            GenerationMessage(
                role=GenerationRole.USER,
                content=f"Question: {variables['query']}\nContext:\n" + "\n".join(context_parts),
            ),
        )

    def output_schema(self) -> Mapping[str, object] | None:
        return {"answer": "string", "citations": "array"}

    def redaction_policy(self) -> str:
        return "Do not store raw questions, prompts, context text, or generated answers."
