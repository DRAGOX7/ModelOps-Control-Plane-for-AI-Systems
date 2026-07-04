# Changelog

All notable changes to this project are documented here.

## v0.3.0

- Added explicit Docker/API healthcheck support plus separate liveness and
  model-serving readiness endpoints.
- Added fail-fast startup validation for production-safety configuration such as
  rate limits, payload limits, audit settings, drift thresholds, and request
  timeouts.
- Added local audit log size-based rotation and retention.
- Added local backup, verification, restore, and isolated restore-drill
  automation for Docker Compose recovery evidence.
- Added a unified operational smoke check for service health, readiness,
  registry state, prediction, monitoring, audit, and optional backup validation.
- Added bounded request execution with standardized `REQUEST_TIMEOUT` errors and
  graceful API shutdown settings.
- Fixed Bandit B112 audit log reader handling by narrowing read exceptions and
  logging skipped unreadable files.

## v0.2.0

- Added a stable `/v1` product API surface while preserving legacy routes.
- Added local `X-API-Key` authentication for `/v1` protected and admin routes.
- Added admin-protected MLflow model rollback for the `champion` alias.
- Added CI security scanning with dependency, static, secret, filesystem, and
  image checks.
- Added baseline k6 smoke and prediction load tests with reliability-limit
  documentation.
- Validated the reusable ModelOps template by generating a second scaffolded
  project.
- Added API consumer artifacts: OpenAPI export, Postman collection, Python
  client example, consumer guide, and error reference.

## v0.1.0

- Initial production-style local ModelOps control plane release.
- Included DVC data pipeline, dedicated trainer service, MLflow tracking and
  model registry, FastAPI serving, JSON and CSV batch prediction, Prometheus
  metrics, Grafana dashboard, Docker Compose runtime, GitHub Actions quality
  gates, demo script, reusable template scaffold, and production hardening plan.

