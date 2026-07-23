# Changelog

All notable changes to this project are documented here.

## v0.4.1 - 2026-07-23

### Security and Reliability

- Upgraded GitPython to `3.1.52` to remediate `GHSA-rwj8-pgh3-r573`.
- Upgraded pyasn1 to `0.6.4` in the full-install dependency set.
- Enforced JSON request-size limits while the ASGI body stream is consumed, so
  chunked requests cannot bypass the existing `413 PAYLOAD_TOO_LARGE` guard.

### Release Engineering

- Added regression coverage for streamed request limits and patched dependency
  contracts.
- Added post-v0.4.0 audit evidence and made the manual release workflow
  version-input-driven for future maintenance releases.

### Known Limitations

- `CVE-2025-69872` in the DVC tooling dependency `diskcache==5.6.3` remains a
  tracked no-fix exception and is not imported by the API runtime.
- Remote staging and image signing still require external infrastructure.

## v0.4.0 - 2026-07-17

### Added

- Task-agnostic workload contracts and generated tabular, image, text, and
  deterministic RAG reference workloads.
- Persistent jobs, PostgreSQL coordination, automated promotion policies,
  identity authorization, deployment rollback controls, and the single-VM
  staging package.
- Release evidence generation, JSON Schema validation, deterministic checksums,
  source archive generation, claims/link validation, and a manual release
  workflow.

### Changed

- Consolidated operational, security, recovery, performance, and Kubernetes
  readiness evidence into a versioned release package.
- Updated current runtime, staging, Docker metadata, and template metadata to
  `0.4.0`.

### Security

- File-backed secrets, least-privilege PostgreSQL/MinIO identities, segmented
  networks, non-root containers, vulnerability gates, image scanning, and SBOM
  evidence are included in the release scope.
- Image signing remains explicitly unperformed when no external signing identity
  is available.

### Performance

- Release evidence records bounded local smoke and existing Phase 80
  performance/soak reports without presenting them as production capacity.

### Operations

- Backup, restore, rollback, readiness, smoke-check, observability, and
  single-VM deployment evidence are inventoried for release review.

### Documentation

- Added v0.4.0 scope, notes, architecture snapshot, readiness matrix, upgrade,
  rollback, artifact inventory, verification commands, and GitHub release body.

### Known Limitations

- Remote staging remains pending external infrastructure; Kubernetes is
  deferred; there is no multi-zone HA, managed cloud deployment, GPU serving
  validation, or independent security certification.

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

