# Portfolio Case Study

## Problem Statement

Most ML portfolio projects stop at a trained model or a single prediction API.
That misses the operational system around the model: data preparation,
training, registry promotion, serving contracts, batch inference, monitoring,
drift checks, rollback, auditability, and CI validation.

ModelOps Control Plane is a production-style local ModelOps system for a breast
cancer RandomForest classifier. It is designed to show the engineering layer
around a model without claiming cloud production deployment.

## System Goals

- Make training reproducible with DVC stages and configurable training code.
- Register models in MLflow with signatures, input examples, metrics, and
  aliases.
- Serve the champion model through a stable `/v1` FastAPI surface.
- Support single prediction, JSON batch prediction, and CSV batch upload.
- Keep API contracts typed, tested, and consumer-friendly.
- Add operational controls: reload, rollback, promotion, audit logging, rate
  limits, payload guards, and standardized errors.
- Monitor serving behavior with Prometheus, Grafana, prediction logs, and
  statistical drift reporting.
- Validate the repo with CI quality gates, Docker Compose smoke tests, security
  scans, k6 smoke load tests, and release artifacts.

## Architecture

The project separates the main ModelOps concerns:

- `src/modelops/data/`: DVC pipeline stages for ingest, validation, and split.
- `src/modelops/training/`: model training, MLflow logging, and registration.
- `src/modelops/registry/`: MLflow alias lifecycle operations.
- `src/modelops/serving/`: FastAPI app, schemas, auth, rate limits, prediction,
  batch prediction, metrics, and v1 routes.
- `src/modelops/monitoring/`: prediction summaries, logs, and drift reporting.
- `infra/`: Dockerfiles, Prometheus config, and Grafana provisioning.
- `docs/`: API, operations, hardening, release, and portfolio documentation.

See [architecture-diagram.md](architecture-diagram.md) for the Mermaid diagram.

## Key Engineering Decisions

### Stable Product API

The project keeps legacy unversioned routes for backward compatibility while
adding `/v1` as the productized API surface. This gives consumers a stable
contract without breaking older demo commands.

### MLflow Aliases Over Hardcoded Models

Serving uses `baseline-classifier@champion` instead of loading a local file
directly. That makes reload, rollback, and promotion workflows explicit and
testable.

### Dedicated Trainer Service

Training runs through `docker compose run --rm trainer`, keeping serving and
training runtimes separate while preserving a simple local developer workflow.

### API-Key Auth With Clear Limits

The `/v1` surface uses simple `X-API-Key` auth with separate regular and admin
keys. This is appropriate for a local prototype, but the docs clearly state it
is not enterprise identity management.

### Local Audit Log

Important lifecycle events are written to append-only JSONL:

- auth failures
- rate-limit and payload rejections
- reloads
- rollbacks
- promotions

Raw API keys are never stored.

### Statistical Drift Monitoring

The drift report uses PSI, optional KS statistics, relative mean difference,
severity, thresholds, and insufficient-data handling. This is more realistic
than simple mean comparison while staying lightweight.

### CI As Evidence

CI runs quality gates, Docker Compose smoke checks, security scans, k6 smoke
load testing, and uploads SBOM/security artifacts. This turns the repository
into a reviewable system rather than a one-off demo.

## Phase Evolution Summary

- Early phases built the FastAPI serving path, prediction contracts, and batch
  inference.
- Middle phases centralized feature contracts, standardized errors, added
  probability outputs, improved CSV validation, and separated trainer/runtime
  containers.
- Productization phases added `/v1`, API-key auth, rollback, promotion, rate
  limits, audit logs, and API consumer artifacts.
- Reliability phases added CI smoke tests, security scans, k6 load smoke,
  SBOM/release artifacts, statistical drift monitoring, staging docs, and
  operations runbooks.
- Template phases extracted a reusable scaffold for future ModelOps projects.

## Hardest Problems Solved

- Keeping legacy API behavior while adding a stable `/v1` product surface.
- Avoiding duplicated breast-cancer feature definitions across API, batch,
  CSV validation, and MLflow signature generation.
- Making MLflow model lifecycle actions testable without requiring real MLflow
  in unit tests.
- Handling CSV and validation failures with structured error contracts.
- Keeping local demo workflows reproducible while avoiding production claims.
- Adding meaningful security/release evidence without overcomplicating the
  architecture.

## What The System Demonstrates

- MLOps architecture across data, training, registry, serving, monitoring, and
  CI.
- FastAPI contract design and testing.
- MLflow registry lifecycle thinking.
- Docker Compose service boundaries.
- Prometheus/Grafana operational monitoring.
- Statistical drift monitoring fundamentals.
- Security scanning, SBOM evidence, and release hygiene.
- Production-hardening judgment: what is implemented versus what remains.

## Limitations

- Local Docker Compose runtime only.
- No Kubernetes, cloud deployment, autoscaling, or production ingress.
- Simple API-key auth, not OAuth/OIDC/RBAC.
- In-memory rate limiting, not distributed.
- Local JSONL audit logs, not tamper-evident centralized audit storage.
- Local MLflow, MinIO, PostgreSQL, Prometheus, and Grafana are not hardened
  production services.
- Drift checks are local monitoring signals, not certified model-quality
  governance.

## Future Work

- Deploy a staging environment from the documented blueprint.
- Replace local secrets with environment-managed secrets.
- Add production identity, gateway policy, and RBAC.
- Add alert rules and operational notification routing.
- Store historical drift reports and define SLO/SLA targets.
- Add signed release artifacts and provenance attestation.
- Validate the reusable template in CI across multiple generated projects.

## Interview Explanation

The concise framing:

> I built a production-style local ModelOps control plane around a breast cancer
> classifier. The model is intentionally simple; the project focuses on the
> operational system around it: reproducible training, MLflow registry aliases,
> FastAPI serving, batch inference, monitoring, drift, controlled promotion and
> rollback, audit logging, CI checks, security scans, SBOM artifacts, and
> operational documentation.

The key point to emphasize is judgment: the repo demonstrates production-style
boundaries while clearly documenting that it is not a fully production-deployed
system.
