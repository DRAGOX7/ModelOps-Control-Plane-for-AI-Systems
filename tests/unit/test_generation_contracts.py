from __future__ import annotations

import ast
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

import pytest

from modelops.generation.contracts import (
    Citation,
    GenerationAdapter,
    GenerationCapabilities,
    GenerationChunk,
    GenerationMessage,
    GenerationMetadata,
    GenerationRequest,
    GenerationResult,
    GenerationRole,
    GenerationStopReason,
    GenerationUsage,
    PromptContract,
    RAGPipeline,
    RAGRequest,
    UnsupportedGenerationCapabilityError,
)
from modelops.generation.contracts.errors import (
    CitationValidationError,
    GenerationCancelledError,
    GenerationValidationError,
    InsufficientRetrievalContextError,
    PromptContractError,
    RetrievalError,
)
from modelops.generation.monitoring import GenerationMonitoringRecord
from modelops.generation.registry import (
    ContractAlreadyRegisteredError,
    ContractNotFoundError,
    GenerationAdapterRegistry,
)
from modelops.retrieval.contracts import (
    RetrievalQuery,
    RetrievalResult,
    RetrievedDocument,
    Retriever,
)


class DeterministicGenerationAdapter(GenerationAdapter):
    def __init__(self, *, stream_enabled: bool = False) -> None:
        self.requests: list[GenerationRequest] = []
        self.stream_enabled = stream_enabled

    @property
    def adapter_name(self) -> str:
        return "deterministic-test"

    def load(self) -> None:
        return None

    def validate_request(self, request: GenerationRequest) -> GenerationRequest:
        self.requests.append(request)
        return request

    def generate(self, request: GenerationRequest) -> GenerationResult:
        return GenerationResult(
            text="ModelOps is a control plane.",
            stop_reason=GenerationStopReason.STOP,
            usage=GenerationUsage(input_tokens=len(request.messages), output_tokens=5),
            metadata=GenerationMetadata(
                model_identifier=request.model_identifier,
                prompt_version=request.metadata.get("prompt_version"),
                attributes={"prompt_id": request.metadata.get("prompt_id", "")},
            ),
            citations=(Citation(document_id="doc-1", chunk_id="chunk-1"),),
        )

    def capabilities(self) -> GenerationCapabilities:
        return GenerationCapabilities(streaming=self.stream_enabled, token_usage=True)

    def readiness_details(self) -> dict[str, object]:
        return {"ready": True, "adapter_name": self.adapter_name}

    def stream(self, request: GenerationRequest) -> Iterator[GenerationChunk]:
        if not self.stream_enabled:
            raise UnsupportedGenerationCapabilityError("streaming is not supported")
        del request
        yield GenerationChunk(sequence_number=0, text_delta="ModelOps")
        yield GenerationChunk(
            sequence_number=1,
            text_delta="",
            terminal=True,
            stop_reason=GenerationStopReason.STOP,
        )


class DeterministicRetriever(Retriever):
    def __init__(self, documents: tuple[RetrievedDocument, ...]) -> None:
        self.documents = documents
        self.calls: list[RetrievalQuery] = []

    @property
    def retriever_name(self) -> str:
        return "deterministic-test"

    def validate_query(self, query: RetrievalQuery) -> RetrievalQuery:
        self.calls.append(query)
        return query

    def retrieve(self, query: RetrievalQuery) -> RetrievalResult:
        return RetrievalResult(query=query, documents=self.documents, latency_ms=1.0)

    def readiness_details(self) -> dict[str, object]:
        return {"ready": True}


class SimplePromptContract(PromptContract):
    @property
    def prompt_id(self) -> str:
        return "modelops-explainer"

    @property
    def prompt_version(self) -> str:
        return "1.0"

    def validate_variables(self, variables: Mapping[str, str]) -> None:
        if "query" not in variables:
            raise PromptContractError("query is required")

    def build_messages(
        self,
        variables: Mapping[str, str],
        context: Sequence[RetrievedDocument] = (),
    ) -> tuple[GenerationMessage, ...]:
        context_text = "\n".join(document.text for document in context)
        return (
            GenerationMessage(role=GenerationRole.SYSTEM, content="Answer from the context."),
            GenerationMessage(
                role=GenerationRole.USER,
                content=f"{variables['query']}\nContext:\n{context_text}",
            ),
        )

    def output_schema(self) -> Mapping[str, object] | None:
        return None

    def redaction_policy(self) -> str:
        return "Do not store prompt or generated text."


def _request() -> GenerationRequest:
    return GenerationRequest(model_identifier="deterministic", prompt="What is ModelOps?")


def _documents() -> tuple[RetrievedDocument, ...]:
    return (
        RetrievedDocument(
            document_id="doc-1",
            chunk_id="chunk-1",
            text="ModelOps is a control plane.",
            score=0.99,
            rank=1,
        ),
        RetrievedDocument(
            document_id="doc-2",
            chunk_id="chunk-1",
            text="It coordinates model operations.",
            score=0.80,
            rank=2,
        ),
    )


def test_incomplete_generation_adapter_cannot_instantiate() -> None:
    class IncompleteAdapter(GenerationAdapter):
        pass

    with pytest.raises(TypeError):
        IncompleteAdapter()  # type: ignore[abstract]


def test_generation_request_and_usage_validate_tokens_and_stop_reason() -> None:
    with pytest.raises(GenerationValidationError):
        GenerationUsage(input_tokens=2, output_tokens=1, total_tokens=99)
    with pytest.raises(GenerationValidationError):
        GenerationRequest(model_identifier="model", prompt="x", max_output_tokens=0)
    chunk = GenerationChunk(
        sequence_number=0,
        text_delta="",
        terminal=True,
        stop_reason=GenerationStopReason.STOP,
    )
    assert chunk.terminal is True


def test_unsupported_streaming_is_typed_and_stream_order_is_stable() -> None:
    with pytest.raises(UnsupportedGenerationCapabilityError):
        list(DeterministicGenerationAdapter().stream(_request()))
    chunks = list(DeterministicGenerationAdapter(stream_enabled=True).stream(_request()))
    assert [chunk.sequence_number for chunk in chunks] == [0, 1]
    assert chunks[-1].terminal is True


def test_unsupported_cancellation_is_typed() -> None:
    with pytest.raises(GenerationCancelledError, match="cancellation"):
        DeterministicGenerationAdapter().cancel("request-1")


def test_rag_pipeline_retrieves_before_generation_and_validates_citations() -> None:
    adapter = DeterministicGenerationAdapter()
    retriever = DeterministicRetriever(_documents())
    pipeline = RAGPipeline(
        prompt_contract=SimplePromptContract(),
        retriever=retriever,
        generation_adapter=adapter,
    )
    result = pipeline.generate(RAGRequest(query="What is ModelOps?", generation_request=_request()))

    assert result.citations[0].document_id == "doc-1"
    assert retriever.calls[0].text == "What is ModelOps?"
    assert adapter.requests[0].messages[1].content.endswith("It coordinates model operations.")
    assert adapter.requests[0].metadata["prompt_version"] == "1.0"


def test_rag_pipeline_rejects_insufficient_context_and_invalid_citation() -> None:
    empty = RAGPipeline(
        prompt_contract=SimplePromptContract(),
        retriever=DeterministicRetriever(()),
        generation_adapter=DeterministicGenerationAdapter(),
    )
    with pytest.raises(InsufficientRetrievalContextError):
        empty.generate(RAGRequest(query="x", generation_request=_request()))

    class InvalidCitationAdapter(DeterministicGenerationAdapter):
        def generate(self, request: GenerationRequest) -> GenerationResult:
            del request
            return GenerationResult(
                text="answer",
                stop_reason=GenerationStopReason.STOP,
                citations=(Citation(document_id="not-retrieved"),),
            )

    invalid = RAGPipeline(
        prompt_contract=SimplePromptContract(),
        retriever=DeterministicRetriever(_documents()),
        generation_adapter=InvalidCitationAdapter(),
    )
    with pytest.raises(CitationValidationError):
        invalid.generate(RAGRequest(query="x", generation_request=_request()))


def test_retrieval_bounds_and_rank_order_are_preserved() -> None:
    with pytest.raises(RetrievalError):
        RetrievalQuery(text="x", top_k=0)
    with pytest.raises(RetrievalError):
        RetrievalResult(
            query=RetrievalQuery(text="x"),
            documents=(_documents()[1], _documents()[0]),
        )


def test_registry_is_explicit_deterministic_and_rejects_duplicates() -> None:
    registry = GenerationAdapterRegistry()
    registry.register("z", DeterministicGenerationAdapter)
    registry.register("a", DeterministicGenerationAdapter)
    assert registry.available() == ("a", "z")
    with pytest.raises(ContractAlreadyRegisteredError):
        registry.register("a", DeterministicGenerationAdapter)
    with pytest.raises(ContractNotFoundError):
        registry.create("missing")
    assert isinstance(registry.create("a"), DeterministicGenerationAdapter)


def test_generation_monitoring_omits_raw_prompt_and_text() -> None:
    result = DeterministicGenerationAdapter().generate(_request())
    record = GenerationMonitoringRecord.from_result(result)
    payload = record.as_dict()
    assert "prompt" not in payload
    assert "text" not in payload
    assert payload["total_tokens"] == 5


def test_generation_packages_have_no_provider_or_task_imports() -> None:
    source_root = Path(__file__).parents[2] / "src" / "modelops"
    package_roots = (source_root / "generation", source_root / "retrieval")
    forbidden_prefixes = (
        "modelops.reference_workloads",
        "fastapi",
        "openai",
        "anthropic",
        "transformers",
        "torch",
        "chromadb",
        "qdrant_client",
    )
    for package_root in package_roots:
        for path in package_root.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            imports = [
                node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
            ]
            imports.extend(
                alias.name
                for node in ast.walk(tree)
                if isinstance(node, ast.Import)
                for alias in node.names
            )
            assert not any(
                imported.startswith(prefix) for imported in imports for prefix in forbidden_prefixes
            ), path


def test_prompt_version_metadata_and_transport_event_shape() -> None:
    from modelops.generation.serving import GenerationResponse, GenerationSSEEvent

    result = GenerationResult(text="ok", stop_reason=GenerationStopReason.STOP)
    assert GenerationResponse(result).to_dict()["stop_reason"] == "stop"
    event = GenerationSSEEvent.from_chunk(
        GenerationChunk(
            sequence_number=0,
            text_delta="ok",
            terminal=True,
            stop_reason=GenerationStopReason.STOP,
        )
    )
    assert event.event == "done"
