# Architecture Summary

Audited baseline: `fad913da771e604c98cdde07365f2e003ff42942` (`v0.4.0`).
Audit branch: `audit/repository-hardening` in the isolated
`C:\Users\aljaf\modelops-audit` worktree.

## Runtime map

1. FastAPI composes the public health surface and protected `/v1` serving and
   control-plane routes.
2. Identity and authorization protect product and administrative operations;
   rate limiting, request size limits, timeouts, correlation, and audit logging
   are application middleware or dependencies.
3. The tabular breast-cancer adapter is the deployed reference workload. MLflow
   resolves the `baseline-classifier` champion alias; MinIO stores artifacts and
   PostgreSQL backs MLflow and optional distributed state.
4. Background jobs use repository and artifact contracts. Prometheus, Grafana,
   Loki, and Alertmanager provide local observability.
5. Docker Compose is the local runtime; `deploy/staging/` is a single-VM
   staging package, not evidence of a cloud or highly available deployment.
6. Copier renders tabular, image, text, and deterministic RAG CPU reference
   projects with independent validation and CI workflow contracts.

## Trust boundaries

- HTTP bodies, CSV/image uploads, headers, and API credentials are untrusted.
- Model artifacts, MLflow metadata, MinIO objects, and generated projects are
  treated as external inputs and are constrained by adapter, registry, path,
  checksum, and configuration controls where implemented.
- Environment variables and file-backed staging secrets are trusted only at
  deployment time and must not be logged.
- Docker, GitHub Actions, PyPI, MLflow, MinIO, PostgreSQL, and observability
  services are external dependencies with bounded health/readiness behavior.

## Dependency direction

Reusable platform code does not import workload packages. Application
composition can select a task adapter and serving/monitoring contract. The
deployed product API remains the tabular reference workload.
