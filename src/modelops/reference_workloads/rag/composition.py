"""Explicit composition for the deterministic offline RAG workload."""

from __future__ import annotations

from dataclasses import dataclass

from modelops.generation.contracts import RAGPipeline
from modelops.reference_workloads.rag.contract import (
    RAG_DEFAULT_TOP_K,
    RAG_MAX_CONTEXT_CHARACTERS,
    RAG_MAX_QUESTION_CHARACTERS,
    RAG_MAX_TOP_K,
)
from modelops.reference_workloads.rag.generation_adapter import (
    DeterministicGroundedGenerationAdapter,
)
from modelops.reference_workloads.rag.monitoring_contract import (
    DeterministicRAGMonitoringContract,
)
from modelops.reference_workloads.rag.prompt_contract import DeterministicRAGPromptContract
from modelops.reference_workloads.rag.retriever import InMemoryKeywordRetriever
from modelops.reference_workloads.rag.serving_contract import DeterministicRAGServingContract


@dataclass(frozen=True)
class RAGWorkloadComponents:
    pipeline: RAGPipeline
    retriever: InMemoryKeywordRetriever
    generation_adapter: DeterministicGroundedGenerationAdapter
    prompt_contract: DeterministicRAGPromptContract
    serving_contract: DeterministicRAGServingContract
    monitoring_contract: DeterministicRAGMonitoringContract


def create_rag_pipeline(
    *,
    max_question_characters: int = RAG_MAX_QUESTION_CHARACTERS,
    default_top_k: int = RAG_DEFAULT_TOP_K,
    max_top_k: int = RAG_MAX_TOP_K,
    max_context_characters: int = RAG_MAX_CONTEXT_CHARACTERS,
) -> RAGWorkloadComponents:
    retriever = InMemoryKeywordRetriever()
    prompt_contract = DeterministicRAGPromptContract(
        max_question_characters=max_question_characters,
        max_context_characters=max_context_characters,
    )
    adapter = DeterministicGroundedGenerationAdapter()
    return RAGWorkloadComponents(
        pipeline=RAGPipeline(
            prompt_contract=prompt_contract,
            retriever=retriever,
            generation_adapter=adapter,
        ),
        retriever=retriever,
        generation_adapter=adapter,
        prompt_contract=prompt_contract,
        serving_contract=DeterministicRAGServingContract(
            default_top_k=default_top_k,
            max_top_k=max_top_k,
        ),
        monitoring_contract=DeterministicRAGMonitoringContract(),
    )
