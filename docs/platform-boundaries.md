# Platform Boundaries

ModelOps Control Plane is a production-style local ModelOps control plane with a
tabular reference workload. The current concrete workload is the breast-cancer
RandomForest classifier. This document separates reusable platform code from the
application wiring and task-specific tabular code so future adapters can be added
without turning the current app into a generic rewrite.

The reference workload set now also includes a deterministic offline RAG path.
Its fixture corpus, keyword retriever, prompt contract, and grounded generator
remain workload-specific and are not imported by reusable platform modules.

The reference workload set now includes tabular breast-cancer, image
classification, and text classification. The text workload remains a
deterministic ONNX architecture fixture, not a production NLP model.

The platform also defines task-agnostic generation and retrieval contracts for
future LLM/RAG work. No provider or vector database is included, and these
contracts are not part of the current deployed API.

## Layers

### Reusable Platform

Reusable platform code owns infrastructure concerns that should not depend on a
specific dataset, feature schema, model type, or training task:

- `src/modelops/core/` - settings validation and logging configuration.
- `src/modelops/adapters/` - task-agnostic `ModelAdapter` contract, typed
  adapter errors, and explicit adapter registry/factory.
- `src/modelops/serving/contracts/` - task-agnostic `ServingContract` base,
  capability enum, and typed serving-contract errors.
- `src/modelops/monitoring/contracts/` - task-agnostic `TaskMonitoringContract`
  base, capability enum, and typed monitoring-contract errors.
- `src/modelops/generation/` and `src/modelops/retrieval/` - task-agnostic
  generation, prompt, retrieval, RAG, serving-event, monitoring, and explicit
  registry contracts.
- `src/modelops/audit/` - audit event writing, rotation, retention, and reading.
- `src/modelops/backup/` - backup manifest, checksum, restore-drill validation
  helpers, and isolation safeguards.
- `src/modelops/registry/` - generic MLflow model version, alias, rollback, and
  promotion lifecycle helpers.
- Generic serving utilities:
  - `src/modelops/serving/auth.py`
  - `src/modelops/serving/errors.py`
  - `src/modelops/serving/logging.py`
  - `src/modelops/serving/metrics.py`
  - `src/modelops/serving/model_loader.py`
  - `src/modelops/serving/rate_limit.py`
  - `src/modelops/serving/timeout.py`

These modules must not import `modelops.data`, `modelops.training`,
`modelops.evaluation`, `modelops.domain`, or `modelops.tasks`. The adapter
package also must not import FastAPI, Pydantic request schemas, serving modules,
or concrete task implementations.

### Application Composition

Application composition wires the selected workload into FastAPI routes and
runtime dependencies:

- `src/modelops/serving/app.py`
- `src/modelops/serving/routes.py`
- `src/modelops/serving/v1_routes.py`
- `src/modelops/serving/schemas.py` - compatibility re-exports for current
  public API schemas
- Current breast-cancer serving functions in:
  - `src/modelops/serving/prediction.py`
  - `src/modelops/serving/batch_prediction.py`

These modules may depend on both reusable platform utilities and the currently
selected task package. This phase keeps routes, schemas, response shapes, and
model behavior unchanged.

### Task-Specific Workload

Task-specific code owns the concrete breast-cancer/tabular assumptions:

- `src/modelops/tasks/tabular_breast_cancer/contract.py` - ordered feature
  contract, field aliases, class labels, feature-frame construction, and feature
  validation helpers.
- `src/modelops/tasks/tabular_breast_cancer/adapter.py` - current
  `ModelAdapter` implementation for the tabular breast-cancer serving workload.
- `src/modelops/tasks/tabular_breast_cancer/api_contract.py` - current
  `ServingContract` implementation for request conversion, CSV parsing, response
  serialization, and batch report serialization.
- `src/modelops/tasks/tabular_breast_cancer/schemas.py` - public tabular
  prediction and batch request/response schemas re-exported by serving schemas.
- `src/modelops/tasks/tabular_breast_cancer/monitoring_contract.py` - current
  `TaskMonitoringContract` implementation for observations, summaries, PSI/KS
  drift analysis, and tabular drift report formatting.
- `src/modelops/data/` - breast-cancer ingestion, schema validation, and split
  stages.
- `src/modelops/training/` - RandomForest training, MLflow PyFunc wrapper, model
  signature generation, and trainer entrypoints.
- `src/modelops/evaluation/` - binary classification metrics, gates, and report
  writing for the current workload.
- `src/modelops/monitoring/drift.py` - tabular numeric drift report using PSI,
  optional KS statistics, and relative mean difference.

`src/modelops/domain/breast_cancer.py` remains as a compatibility re-export for
existing imports. New code should import from
`modelops.tasks.tabular_breast_cancer.contract`.

## Dependency Direction

Allowed direction:

```text
Reusable platform <- Application composition -> Task-specific workload
Task-specific workload -> Reusable platform utilities when needed
```

Disallowed direction:

```text
Reusable platform -> Task-specific workload
Reusable platform -> training/data/evaluation/domain packages
```

The boundary tests statically inspect reusable platform modules to prevent
reverse imports into task-specific packages.

## What Remains Intentionally Tabular-Specific

The API still exposes the current breast-cancer request schema and prediction
response contract. CSV validation, batch prediction, model signature generation,
statistical drift, and training remain tabular and breast-cancer specific. The
ONNX image-classification reference workload is separate scaffold code and is
not wired into the deployed breast-cancer API.

## Adapter Contract Status

The new `modelops.tasks.tabular_breast_cancer` package gives the current
workload an explicit home for feature and label contracts. The platform-level
`modelops.adapters` contract and explicit registry/factory are task-agnostic.
The existing tabular breast-cancer workload now runs through
`TabularBreastCancerAdapter`.

Registration happens through application composition in `modelops.serving`. The
repository also includes a lightweight ONNX image-classification reference
workload under `modelops.reference_workloads`; it validates adapter boundaries
and Template v2 generation, not production CV serving.

## Serving Contract Status

The `modelops.serving.contracts` package is reusable platform code and must remain task-agnostic. Concrete serving contracts belong with the task package because they own external request schemas, CSV validation, and response serialization for that workload.

For the current workload, `modelops.serving.schemas` preserves legacy imports by re-exporting the tabular schemas from `modelops.tasks.tabular_breast_cancer.schemas`. This keeps public route annotations and OpenAPI component names stable while making the task boundary clearer.
## Monitoring Contract Status

The `modelops.monitoring.contracts` package is reusable platform code and must remain task-agnostic. Concrete monitoring contracts belong with the task package because they own feature/output distributions, prediction-summary semantics, and task-specific drift logic.

The current tabular workload now uses pluggable model, serving, and monitoring
contracts. The image reference workload uses the same boundary pattern with
lightweight ONNX, serving, and monitoring contracts. NLP, LLM, object-detection,
segmentation, video, CUDA, and multi-modal serving are not supported.

Background-job contracts, persistence, executor lifecycle, and transition rules
are reusable platform infrastructure. Concrete handlers are registered by
application composition; the generic `modelops.jobs` package does not import
task workloads.

## Template v2 Status

Template v2 mirrors these boundaries in generated projects. It creates separate
`adapters`, `serving/contracts`, `monitoring/contracts`, `tasks`, and
`composition` packages plus `configs/workload.yaml`. The fully runnable
generated workloads are tabular classification with sklearn, synchronous
serving, CPU runtime, and image classification with ONNX, synchronous serving,
CPU runtime. Each generated project contains only the selected workload's task
implementation and dependencies. See [template-v2.md](template-v2.md) and
[template-conditional-rendering.md](template-conditional-rendering.md).
# Platform Boundaries

The current reference workload set includes tabular breast-cancer, image
classification, and text classification. The text workload remains a
deterministic ONNX architecture fixture, not a production NLP model.
