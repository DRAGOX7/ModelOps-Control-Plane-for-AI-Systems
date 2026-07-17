# Architecture

ModelOps Control Plane is a production-style local ModelOps control plane with a
tabular reference workload. The deployed reference task is a breast-cancer
RandomForest classifier served through FastAPI and MLflow.

The architecture has three code boundaries:

- **Reusable platform:** configuration, authentication, audit logging, rate
  limiting, request timeouts, standardized errors, logging, metrics, MLflow
  registry lifecycle helpers, backup/recovery helpers, operational checks, and
  the task-agnostic model adapter contract/factory, and the task-agnostic
  serving-contract base package.
- **Identity boundary:** principals, credential hashes, role assignments,
  resource scopes, authorization decisions, and SQLite/PostgreSQL persistence
  are shared platform state. Application routes select permissions; they do not
  implement ad hoc role checks.
- **Application composition:** FastAPI app construction, route registration,
  dependency wiring, adapter registration, and the currently selected serving
  implementation.
- **Task-specific workload:** breast-cancer feature contract, class labels,
  tabular preprocessing, training, evaluation, CSV validation, prediction
  formatting, and statistical drift logic.

See [platform-boundaries.md](platform-boundaries.md) for the package-level
boundary map and dependency rules.

The current runtime behavior is intentionally unchanged: `/v1` routes, legacy
routes, OpenAPI schemas, model registry name, alias, prediction outputs,
monitoring endpoints, Docker Compose services, and release version stay stable.

## Single-VM Staging Topology

Phase 81 adds an optional deployment package under `deploy/staging/`. Nginx is
the only edge service publishing 80/443; API, MLflow, PostgreSQL, MinIO,
Prometheus, Alertmanager, Loki, Promtail, and Grafana use the internal Compose
network and persistent storage. The package is a deployable blueprint whose
remote VM and HTTPS execution still require operator-supplied infrastructure.

## Kubernetes Deployment Decision

Phase 84 evaluated a future Kubernetes target and recorded
`KUBERNETES_DEFERRED`. The current recommended deployment remains the Phase 81
single-VM Compose package. Application code stays platform-neutral: it uses
environment-driven configuration, standard HTTP health endpoints, PostgreSQL
and MinIO contracts, and separate API/worker boundaries without importing a
Kubernetes client. See [kubernetes-readiness-assessment.md](kubernetes-readiness-assessment.md)
and [kubernetes-operational-cost.md](kubernetes-operational-cost.md).
The existing tabular breast-cancer workload now runs through the `ModelAdapter`
contract. The repository also includes a lightweight ONNX image-classification
reference workload for Template v2, but the deployed product API remains the
tabular breast-cancer workload.

The repository also includes a runnable text-classification reference workload.
The platform now includes runnable tabular, image-classification, and
text-classification reference workloads. The text classifier is a small
deterministic ONNX fixture used to validate architecture and CI, not a
production NLP model.

Phase 73 adds task-agnostic LLM and RAG contracts for future generation work.
They define generation, prompts, retrieval, RAG orchestration, streaming
events, and privacy-safe monitoring without shipping a provider or vector
database.

Phase 75 adds a generic local job boundary: SQLite persistence, a bounded worker
executor, explicit handler registry, cooperative cancellation, and application
composition wiring. The initial deterministic batch handler is a reference
workload and does not alter synchronous prediction behavior.

Phase 77 keeps that job boundary behind repository and artifact contracts. SQLite
remains the default single-process backend; PostgreSQL provides atomic claims,
leases, revisions, and scoped coordination locks for a small multi-replica mode.
MinIO stores shared job payloads and results in that mode. This is an explicit
deployment option, not a claim that the local stack is highly available.

Phase 74 adds a deterministic offline RAG reference workload for the template
and generated-runtime CI. It uses a fixed in-memory keyword corpus and a
deterministic grounded generator; it is not connected to the deployed tabular
API and does not claim semantic retrieval or real generative AI capability.

## Serving Contract Boundary

## Promotion Policy Boundary

Policy contracts, evidence collection, decision persistence, and execution
coordination live under `src/modelops/promotion/`. Concrete workload policy
registration is application composition. Policies never import FastAPI or
mutate MLflow directly; the narrow registry gateway performs alias reads,
mutation, verification, and rollback handling.

The selected workload now has a serving contract beside its model adapter. The adapter handles model loading, preprocessing, inference, postprocessing, and readiness. The serving contract handles external API request conversion, CSV upload conversion, response serialization, batch report serialization, and capability declarations.

`modelops.serving.schemas` remains a compatibility layer for existing imports. The concrete breast-cancer prediction and batch schemas live under `modelops.tasks.tabular_breast_cancer.schemas` and are re-exported so route behavior and OpenAPI component names remain stable.
## Monitoring Contract Boundary

Operational telemetry remains generic: HTTP request counts, latency, failures, timeouts, rate-limit rejections, service health, and Prometheus scrape health. Task monitoring now flows through `TabularBreastCancerMonitoringContract`, which owns tabular prediction observations, prediction summaries, numeric feature distributions, PSI/KS drift analysis, severity labels, and drift report formatting.

## Template v2 Boundary

The reusable Copier template now exposes workload selection and generates a
`configs/workload.yaml` manifest. Supported generated paths are tabular
 classification with sklearn, synchronous serving, CPU runtime, image
 classification with ONNX, synchronous serving, CPU runtime, text
 classification with ONNX, synchronous serving, CPU runtime, and deterministic
 RAG generation with synchronous CPU runtime. See
[template-v2.md](template-v2.md) for the generated adapter, serving-contract,
monitoring-contract, task, and composition layout. Conditional rendering prunes
the incompatible workload's implementation, dependencies, and routes from each
generated project; see
[template-conditional-rendering.md](template-conditional-rendering.md).
## Reliability And Observability Boundary

The platform layer now includes typed SLI/SLO evaluation, an allowlisted
Prometheus query client, bounded request and dependency metrics, correlation
context, Prometheus recording/alert rules, and local Alertmanager/Loki wiring.
The reliability routes are application composition around platform services;
they do not import tabular feature or model code.

## Performance Evidence Boundary

The \`performance/\` package is an external test harness, not part of the serving
runtime. It exercises the API, background jobs, identity decisions, shared
PostgreSQL/MinIO state, and observability surfaces through deterministic k6
scenarios. The Python runner keeps traffic, VUs, duration, and Compose cleanup
bounded. Performance reports are evidence about the tested local host only.

## Staging Security Boundary

The Phase 82 staging blueprint separates edge, application, state, and
observability networks. PostgreSQL and MinIO are state-only; the API receives
file-backed application credentials and job-artifact access; the reverse proxy
is the only published service. Secret files are mounted individually, not as a
host directory. Container capability drops, no-new-privileges, non-root API
execution, image digest checks, SBOMs, and optional signature verification are
deployment controls, not guarantees of certification.

The deployment service records release evidence, plans rollback, persists checkpoints, and delegates infrastructure mutation to the approved staging runner. It shares the Phase 77 state backend and coordination lock with jobs and identity.
