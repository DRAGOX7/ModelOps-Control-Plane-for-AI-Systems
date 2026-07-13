# Serving Contracts

Serving contracts separate the external API product contract from model-specific inference mechanics.

Template-generated deterministic RAG projects expose `POST /v1/generation/rag`
through a serving contract. The contract is synchronous and intentionally has no
batch or streaming route.

The current breast-cancer workload now has two separate task-level pieces:

- `TabularBreastCancerAdapter`: loads the champion model, validates domain input, preprocesses tabular rows, runs prediction, postprocesses model output, and reports readiness.
- `TabularBreastCancerServingContract`: owns public request conversion, JSON batch conversion, CSV upload conversion, response serialization, batch report serialization, and declared serving capabilities.

The deployed product API still uses the tabular breast-cancer serving contract.
The repository also includes lightweight image-classification and
text-classification serving contracts
for the Template v2 ONNX reference workload. This does not add production CV,
NLP, LLM, or multi-modal serving to the current API. The text contract supports
single and JSON batch requests but intentionally no file batch.

## Why This Layer Exists

`ModelAdapter` is intentionally close to model execution. It should not need to know about FastAPI request classes, CSV uploads, response schemas, or batch report JSON.

`ServingContract` is the transport-facing layer. It lets the application wire a selected workload into stable API routes while keeping request schemas and response serialization out of generic platform infrastructure.

## Generic Contract Package

The reusable package lives under:

```text
src/modelops/serving/contracts/
```

It provides:

- `ServingContract`
- `ServingCapability`
- `ServingContractError`
- `UnsupportedServingCapabilityError`

The generic contract package must not import task packages, training code, MLflow, sklearn, FastAPI route modules, or the data pipeline.

## Current Tabular Contract

The concrete tabular contract lives under:

```text
src/modelops/tasks/tabular_breast_cancer/api_contract.py
src/modelops/tasks/tabular_breast_cancer/schemas.py
```

It preserves the current public API behavior:

- breast-cancer request fields and aliases
- exact canonical feature order
- JSON batch row order
- CSV missing-column, empty-file, and non-numeric validation behavior
- prediction label and probability fields
- batch report metadata and prediction distribution shape
- legacy imports from `modelops.serving.schemas`

## Runtime Flow

Single prediction:

```text
Pydantic request
-> ServingContract.single_request_to_adapter_input
-> ModelAdapter.validate_input
-> ModelAdapter.preprocess
-> ModelAdapter.predict
-> ModelAdapter.postprocess
-> ServingContract.serialize_single_response
```

JSON batch prediction:

```text
Pydantic batch request
-> ServingContract.batch_request_to_adapter_input
-> vectorized ModelAdapter lifecycle
-> ServingContract.serialize_batch_response
-> existing report persistence, metrics, and logging
```

CSV batch prediction:

```text
CSV bytes
-> ServingContract.file_content_to_batch_request
-> Pydantic batch request
-> existing JSON batch flow
```

## Capability Declarations

The tabular contract declares:

```text
single_prediction
json_batch_prediction
file_batch_prediction
```

Unsupported capabilities raise `UnsupportedServingCapabilityError`. This is a platform-level error and does not change the current FastAPI route behavior.

## Compatibility Strategy

`modelops.serving.schemas` remains the compatibility import location for existing tests and callers. Prediction and batch schemas are implemented in the tabular task package and re-exported from `modelops.serving.schemas` so OpenAPI component names and public response shapes stay stable.

## Limitations

This boundary does not add dynamic adapter discovery, SDK generation, or
multi-modal serving. Future production adapters will need their own request
schemas, response contracts, metrics review, validation tests, and
documentation.

## Relationship To Monitoring Contracts

Monitoring contracts own task observation, summary, and drift semantics. Serving
contracts own request conversion and response serialization.

## Template v2

Generated Template v2 projects include `src/<package>/serving/contracts/` and
explicit composition wiring for the selected serving contract. The supported
generated serving contracts are `tabular_classification` and
`image_classification`. The image contract supports only single multipart
JPEG/PNG prediction and intentionally disables JSON/file batch.

Serving contracts serialize API responses and batch reports. Monitoring contracts create durable task observations and task-monitoring reports from adapter inputs and outputs. Operational Prometheus metrics stay outside both task contracts.

The image serving response remains compatible for the fixture profile. The real
DenseNet121 profile may add a bounded optional `top_k` field without exposing a
1000-element probability vector by default.

## Future Generation Transport

Generation transport values live outside the current FastAPI routes in
`modelops.generation.serving`. They cover non-streaming responses, ordered
chunks, terminal usage, cancellation requests, structured errors, and an
SSE-compatible event shape. A future HTTP adapter may map `GenerationChunk` to
SSE events, but Phase 73 does not add a generation route or alter the deployed
API.
