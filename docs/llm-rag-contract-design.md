# LLM and RAG Contract Design

The platform now defines task-agnostic LLM and RAG contracts, but no real LLM
provider, local model, vector database, or production RAG workload is included.

The repository now also includes a runnable deterministic offline RAG reference
workload. It validates these contracts without claiming to be a production LLM,
semantic retriever, vector database, or provider integration. See
[Deterministic RAG Reference](deterministic-rag-reference.md).

## Why Classification Contracts Are Not Enough

The existing classification path is request/response oriented: validate a
bounded input, run a model, and return a stable label and probability. Generation
and retrieval introduce different lifecycle concerns:

- prompts, messages, templates, and prompt versions;
- token budgets, usage, cost, and context-window limits;
- streaming chunks, terminal stop reasons, and cancellation;
- provider/model routing and readiness;
- ranked retrieved documents, source metadata, and citations;
- safety outcomes and long-running or asynchronous execution.

These concepts should not be forced into the current classification response
shape or its task-specific monitoring contract.

## Contract Packages

The dependency-free contracts are split by responsibility:

```text
src/modelops/generation/contracts/
  base.py       GenerationAdapter and capability declarations
  errors.py     typed generation, prompt, retrieval, and citation errors
  types.py      immutable requests, results, chunks, usage, and metadata
  prompt.py     versioned PromptContract
  rag.py        transport-neutral RAGPipeline orchestration
src/modelops/retrieval/contracts/
  base.py       Retriever
  types.py      RetrievalQuery, RetrievedDocument, RetrievalResult
src/modelops/generation/
  registry.py   explicit constructor-injected registries
  monitoring.py privacy-safe generation monitoring record
  serving.py    response and SSE-compatible event values
```

The generic packages do not import FastAPI, provider SDKs, vector stores,
reference workloads, or task-specific prompt/retrieval code.

## Generation Adapter

`GenerationAdapter` owns model/provider lifecycle and generation mechanics. Its
capabilities explicitly declare synchronous and asynchronous execution,
streaming, cancellation, tool calling, structured output, token usage, local
models, and external providers. Unsupported operations raise typed errors.

## Prompt Contract

`PromptContract` keeps prompt identity and version separate from providers. It
validates variables, builds provider-neutral messages, describes expected output,
and declares a redaction policy. A future implementation can add a template
version to audit and monitoring metadata without storing raw prompt text.

## Retrieval and RAG

`Retriever` validates bounded `top_k` queries and returns ranked typed documents
with scores and metadata. `RAGPipeline` coordinates:

```text
validate query
-> retrieve ranked documents
-> build grounded prompt/messages
-> generate
-> validate citations against retrieved document IDs
-> return generation result
```

The pipeline is transport-neutral and enforces a minimum retrieval context. It
does not implement vector search, chunking, embedding, or a provider.

## Streaming, Cancellation, and Monitoring

`GenerationChunk` carries ordered deltas and a terminal stop reason. The serving
extension maps chunks to a generic SSE-compatible `{event, data}` shape without
depending on an HTTP framework. Cancellation is an explicit capability; an
adapter that cannot stop work raises a typed error.

`GenerationMonitoringRecord` records prompt version, token counts, latency, stop
reason, streaming usage, retrieval counts, citation count, safety outcome, and
provider/model identifiers when available. It intentionally omits raw prompts
and generated text by default. The contracts do not claim semantic quality,
groundedness, or hallucination detection without explicit evaluation logic.

## Registry and Limitations

The explicit registries use constructor-injected factories, reject duplicate
names, list registrations deterministically, and reject unknown names. They do
not dynamically import arbitrary strings or auto-register external providers.

This is an architecture boundary, not runtime LLM/RAG support. Deterministic
implementations in tests exist only to validate the contracts. There is no
provider integration, local model download, vector database, streaming API,
semantic evaluation, or production prompt registry. The current tabular,
image-classification, and text-classification workloads remain unchanged.
