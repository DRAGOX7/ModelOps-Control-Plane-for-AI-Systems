# Deterministic RAG Reference Workload

The platform now includes a deterministic offline RAG reference workload using
an in-memory keyword retriever and deterministic grounded generator. It proves
the LLM/RAG contracts and CI path, but it is not a production LLM, semantic
retriever, vector database, or real generative AI system.

## Design

- A fixed three-document fixture corpus provides stable IDs, chunks, and source metadata.
- `InMemoryKeywordRetriever` ranks documents by normalized keyword overlap with stable corpus-order tie-breaking.
- `DeterministicRAGPromptContract` validates the question, injects bounded context, and includes document markers.
- `DeterministicGroundedGenerationAdapter` returns a sentence from retrieved context without provider SDKs or model downloads.
- `RAGPipeline` enforces retrieval-before-generation, context sufficiency, citation validity, and request/trace propagation.
- `DeterministicRAGMonitoringContract` records privacy-safe counts, timings, token estimates, source IDs, and insufficient-context state.

The concrete reference implementation lives under
`src/modelops/reference_workloads/rag/`. The main deployed tabular API is
unchanged. Template-generated RAG projects expose `POST /v1/generation/rag`;
the concrete package is a contract reference rather than a new route in the
main application.

## Runtime Profile

The workload is synchronous, CPU-only, offline, and dependency-light. Expected
GPU VRAM usage is **0 GB** because it has no model, embeddings service, or
provider connection.

It intentionally does not provide semantic retrieval, streaming, tool calling,
structured generation, answer-quality scoring, hallucination detection, or
production-scale persistence.

## Template Validation

Template v2 supports `llm + generation + deterministic + synchronous + cpu`.
The parent generated-runtime CI matrix validates this workload on port `8124`,
alongside the tabular, image, and text reference workloads.
