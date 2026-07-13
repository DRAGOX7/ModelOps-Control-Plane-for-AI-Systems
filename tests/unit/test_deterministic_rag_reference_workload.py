from __future__ import annotations

import pytest

from modelops.generation import RAGRequest
from modelops.generation.contracts import GenerationRequest
from modelops.generation.contracts.errors import (
    GenerationCancelledError,
    UnsupportedGenerationCapabilityError,
)
from modelops.reference_workloads.rag.composition import create_rag_pipeline
from modelops.reference_workloads.rag.fixture_corpus import FIXTURE_CORPUS
from modelops.reference_workloads.rag.generation_adapter import (
    DeterministicGroundedGenerationAdapter,
)
from modelops.reference_workloads.rag.prompt_contract import DeterministicRAGPromptContract
from modelops.reference_workloads.rag.retriever import InMemoryKeywordRetriever
from modelops.reference_workloads.rag.schemas import RAGPredictionRequest
from modelops.retrieval import RetrievalQuery


def test_fixture_corpus_and_keyword_ranking_are_deterministic() -> None:
    retriever = InMemoryKeywordRetriever()
    result = retriever.retrieve(
        retriever.validate_query(RetrievalQuery(text="What does ModelOps manage?", top_k=2))
    )

    assert [document.document_id for document in FIXTURE_CORPUS] == [
        "doc-modelops",
        "doc-mlflow",
        "doc-dvc",
    ]
    assert [document.document_id for document in result.documents] == [
        "doc-modelops",
    ]
    assert [document.rank for document in result.documents] == [1]
    assert result.documents[0].source_uri == "fixture://modelops/overview"


def test_retriever_filters_metadata_and_bounds_top_k() -> None:
    retriever = InMemoryKeywordRetriever()
    filtered = retriever.retrieve(
        RetrievalQuery(text="model lifecycle", top_k=5, filters={"topic": "mlflow"})
    )
    assert [document.document_id for document in filtered.documents] == ["doc-mlflow"]
    assert len(retriever.retrieve(RetrievalQuery(text="model", top_k=5)).documents) <= 5


def test_prompt_contract_version_and_context_budget() -> None:
    prompt = DeterministicRAGPromptContract(max_context_characters=10)
    assert prompt.prompt_id == "deterministic-rag-grounded-answer"
    assert prompt.prompt_version == "1.0.0"
    with pytest.raises(Exception, match="context"):
        prompt.build_messages({"query": "model"}, FIXTURE_CORPUS)


def test_deterministic_rag_pipeline_returns_grounded_answer_and_metrics() -> None:
    components = create_rag_pipeline()
    result = components.pipeline.generate(
        RAGRequest(
            query="What does ModelOps manage?",
            generation_request=GenerationRequest(
                model_identifier="deterministic-rag",
                prompt="What does ModelOps manage?",
                metadata={"request_id": "request-1", "trace_id": "trace-1"},
            ),
            top_k=2,
        )
    )

    assert result.text.startswith("ModelOps manages model lifecycle")
    assert [citation.document_id for citation in result.citations] == [
        "doc-modelops",
    ]
    assert result.metadata.attributes["trace_id"] == "trace-1"
    assert result.latency_ms is not None
    assert result.usage is not None


def test_unknown_question_fails_as_insufficient_context_and_invalid_inputs_fail() -> None:
    components = create_rag_pipeline()
    with pytest.raises(Exception, match="retrieved document"):
        components.pipeline.generate(
            RAGRequest(
                query="What is unrelated?",
                generation_request=GenerationRequest(
                    model_identifier="deterministic-rag", prompt="x"
                ),
            )
        )
    with pytest.raises(ValueError):
        components.serving_contract.to_pipeline_request(RAGPredictionRequest(question="   "))
    with pytest.raises(ValueError):
        components.serving_contract.to_pipeline_request(
            RAGPredictionRequest(question="What?", top_k=6)
        )


def test_generator_rejects_streaming_and_cancellation() -> None:
    adapter = DeterministicGroundedGenerationAdapter()
    request = GenerationRequest(model_identifier="deterministic-rag", prompt="x", stream=True)
    with pytest.raises(UnsupportedGenerationCapabilityError):
        adapter.stream(request)
    with pytest.raises(GenerationCancelledError):
        adapter.cancel("request-1")


def test_monitoring_is_privacy_safe_and_reports_summary_and_drift() -> None:
    components = create_rag_pipeline()
    result = components.pipeline.generate(
        RAGRequest(
            query="What does ModelOps manage?",
            generation_request=GenerationRequest(model_identifier="deterministic-rag", prompt="x"),
        )
    )
    observation = components.monitoring_contract.create_observation(
        request_id="request-1",
        question_character_count=25,
        result=result,
        retrieval_latency_ms=1.0,
        total_latency_ms=2.0,
        retrieved_document_count=2,
        top_k=2,
    )
    assert "question" not in observation
    assert "answer" not in observation
    summary = components.monitoring_contract.summarize_predictions([observation])
    drift = components.monitoring_contract.build_drift_report([observation])
    assert summary["total_requests"] == 1
    assert drift["method"] == "rag_operational_statistics"
