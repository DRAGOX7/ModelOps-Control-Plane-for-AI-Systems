# Architecture

ModelOps Control Plane is a production-style local ModelOps control plane with a
tabular reference workload. The deployed reference task is a breast-cancer
RandomForest classifier served through FastAPI and MLflow.

The architecture has three code boundaries:

- **Reusable platform:** configuration, authentication, audit logging, rate
  limiting, request timeouts, standardized errors, logging, metrics, MLflow
  registry lifecycle helpers, backup/recovery helpers, and operational checks.
- **Application composition:** FastAPI app construction, route registration,
  dependency wiring, and the currently selected serving implementation.
- **Task-specific workload:** breast-cancer feature contract, class labels,
  tabular preprocessing, training, evaluation, CSV validation, prediction
  formatting, and statistical drift logic.

See [platform-boundaries.md](platform-boundaries.md) for the package-level
boundary map and dependency rules.

The current runtime behavior is intentionally unchanged: `/v1` routes, legacy
routes, OpenAPI schemas, model registry name, alias, prediction outputs,
monitoring endpoints, Docker Compose services, and release version stay stable.
This phase prepares the codebase for future adapters without claiming multi-modal
support yet.
