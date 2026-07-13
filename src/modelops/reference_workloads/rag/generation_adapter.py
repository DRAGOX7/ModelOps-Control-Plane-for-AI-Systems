"""Deterministic grounded answer generator; no model or provider is used."""

from __future__ import annotations

import re
from collections.abc import Iterator
from time import perf_counter
from typing import Any

from modelops.core.contracts import Citation
from modelops.generation.contracts import (
    GenerationAdapter,
    GenerationCapabilities,
    GenerationChunk,
    GenerationMetadata,
    GenerationRequest,
    GenerationResult,
    GenerationStopReason,
    GenerationUsage,
)
from modelops.generation.contracts.errors import GenerationValidationError
from modelops.reference_workloads.rag.contract import RAG_ADAPTER_NAME, RAG_MODEL_NAME

_CONTEXT_RE = re.compile(r"\[([a-z0-9-]+)\] ([^\n]+)")


class DeterministicGroundedGenerationAdapter(GenerationAdapter):
    """Return the first retrieved fixture sentence as a deterministic answer."""

    def __init__(self, *, model_identifier: str = RAG_MODEL_NAME) -> None:
        self.model_identifier = model_identifier
        self._loaded = False

    @property
    def adapter_name(self) -> str:
        return RAG_ADAPTER_NAME

    def load(self) -> None:
        self._loaded = True

    def validate_request(self, request: GenerationRequest) -> GenerationRequest:
        if request.stream:
            raise GenerationValidationError("Deterministic RAG does not support streaming.")
        if not request.messages:
            raise GenerationValidationError("Deterministic RAG requires grounded messages.")
        return request

    def generate(self, request: GenerationRequest) -> GenerationResult:
        started = perf_counter()
        self.load()
        request = self.validate_request(request)
        context = _CONTEXT_RE.findall(request.messages[-1].content)
        if not context:
            raise GenerationValidationError("Deterministic RAG requires retrieved context.")
        answer = context[0][1]
        answer_tokens = _count_tokens(answer)
        input_tokens = sum(_count_tokens(message.content) for message in request.messages)
        return GenerationResult(
            text=answer,
            stop_reason=GenerationStopReason.STOP,
            usage=GenerationUsage(input_tokens=input_tokens, output_tokens=answer_tokens),
            metadata=GenerationMetadata(
                provider="deterministic",
                model_identifier=self.model_identifier,
                prompt_version=request.metadata.get("prompt_version"),
                request_id=request.metadata.get("request_id"),
                attributes={
                    "prompt_id": request.metadata.get("prompt_id", ""),
                    "trace_id": request.metadata.get("trace_id", ""),
                },
            ),
            latency_ms=(perf_counter() - started) * 1000.0,
            citations=tuple(Citation(document_id=document_id) for document_id, _ in context),
        )

    def stream(self, request: GenerationRequest) -> Iterator[GenerationChunk]:
        return super().stream(request)

    def capabilities(self) -> GenerationCapabilities:
        return GenerationCapabilities(
            synchronous=True,
            streaming=False,
            cancellation=False,
            tool_calling=False,
            structured_output=False,
            token_usage=True,
            local_model=True,
            external_provider=False,
        )

    def readiness_details(self) -> dict[str, Any]:
        return {
            "ready": True,
            "adapter_name": self.adapter_name,
            "model_identifier": self.model_identifier,
            "provider": "deterministic",
            "external_dependency": False,
            "gpu_vram_gb": 0,
        }


def _count_tokens(value: str) -> int:
    return len(re.findall(r"\S+", value))
