# Changelog

All notable changes to this project are documented here.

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
