# ModelOps Control Plane

[![CI](https://github.com/DRAGOX7/ModelOps-Control-Plane-for-AI-Systems/actions/workflows/ci.yml/badge.svg)](https://github.com/DRAGOX7/ModelOps-Control-Plane-for-AI-Systems/actions/workflows/ci.yml)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Serving-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MLflow](https://img.shields.io/badge/MLflow-Tracking%20%26%20Registry-0194E2)](https://mlflow.org/)
[![Docker Compose](https://img.shields.io/badge/Docker%20Compose-Local%20Stack-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![DVC](https://img.shields.io/badge/DVC-Data%20Pipeline-945DD6)](https://dvc.org/)

A production-style MLOps portfolio project for training, registering, serving, batch
scoring, monitoring, validating, and operating a breast cancer RandomForest
classifier. Current release target: `v0.4.0`.

## Executive Summary

ModelOps Control Plane demonstrates the core systems work behind a deployable ML
service: reproducible data preparation with DVC, model training with evaluation
gates, MLflow experiment tracking and model registry promotion, FastAPI inference,
Prometheus metrics, Grafana dashboards, Docker Compose runtime separation, and
GitHub Actions CI validation.

The project is intentionally local-first. It uses demo credentials and local Docker
services so the complete workflow can be inspected and run without cloud accounts.

## Reference Workloads

The platform now includes runnable tabular, image-classification,
text-classification, and deterministic offline RAG reference workloads. The text classifier is a small
deterministic ONNX fixture used to validate architecture and CI, not a
production NLP model. See [the text-classification reference workload](docs/nlp-text-classification-reference.md).

The deterministic RAG workload uses a fixed in-memory keyword corpus and a
grounded deterministic generator. It proves the LLM/RAG contracts and CI path,
but is not a production LLM, semantic retriever, vector database, or real
generative AI system. See [the deterministic RAG reference](docs/deterministic-rag-reference.md)
and [the LLM/RAG contract design](docs/llm-rag-contract-design.md).

## Problem Solved

Most ML demos stop at a notebook or a single prediction endpoint. This project shows
the operational layer around a model:

- how data is prepared and versioned,
- how a model is trained and promoted only after passing quality gates,
- how the champion model is loaded for inference,
- how JSON and CSV batch prediction contracts are validated,
- how predictions, latency, errors, drift, and batch activity are monitored,
- how CI checks both Python quality and the Docker Compose runtime.

## Portfolio Reading Path

For a fast review, start here:

- [Portfolio case study](docs/portfolio-case-study.md) - problem, architecture,
  engineering decisions, phase evolution, and limitations.
- [Interview walkthrough](docs/interview-walkthrough.md) - 60-second,
  3-minute, and deep technical explanations with likely questions.
- [Architecture](docs/architecture.md) - code boundaries and runtime structure.
- [Architecture diagram](docs/architecture-diagram.md) - Mermaid source for the
  control-plane architecture.
- [Platform boundaries](docs/platform-boundaries.md) - reusable platform,
  application composition, and tabular workload layers.
- [Model adapter contract](docs/model-adapter-contract.md) - task-agnostic
  adapter interface and registry.
- [Serving contracts](docs/serving-contracts.md) - external API request/response
  conversion boundary for selected workloads.
- [Monitoring contracts](docs/monitoring-contracts.md) - task observation,
  summary, and drift-analysis boundary for selected workloads.
- [Template v2](docs/template-v2.md) - Copier workload selection, manifest, and
  generated contract wiring.
- [Deterministic RAG reference](docs/deterministic-rag-reference.md) - offline
  fixture corpus, keyword retrieval, grounded generation, and limitations.
- [Generated runtime CI](docs/generated-runtime-ci.md) - Linux CI smoke tests
  for all four supported generated workloads.
- [Generated project CI/CD](docs/generated-project-cicd.md) - workload-aware
  quality, security, build, and runtime workflows.
- [Post-v0.4.0 audit](docs/audits/v0.4.0-post-release-audit.md) - bounded
  engineering and security review with validated remediation and residual risks.
- [Tabular adapter](docs/tabular-adapter.md) - current breast-cancer workload
  implementation of the adapter contract.
- [ONNX image reference workload](docs/cv-reference-workload.md) - lightweight
  CPU-only image-classification scaffold for Template v2.
- [DenseNet121 ONNX reference](docs/densenet121-onnx-reference.md) - optional
  real ImageNet profile with offline fixture fallback for CI.
- [API consumer guide](docs/api-consumer-guide.md) - `/v1` usage, auth,
  examples, and operational API flows.
- [Identity and authorization](docs/identity-and-authorization.md) - principals,
  roles, permissions, scopes, API-key lifecycle, ownership, and migration modes.
- [Model promotion workflow](docs/model-promotion-workflow.md) - version to
  `staging` to `champion`.
- [Automated promotion policies](docs/automated-promotion-policies.md) - typed
  evidence, dry-run decisions, approvals, stale protection, and rollback-aware
  execution.
- [Model registry lifecycle](docs/model-registry.md) - registry aliases,
  rollback, and policy-controlled promotion boundaries.
- [Audit logging](docs/audit-logging.md) - local JSONL audit events and limits.
- [Statistical drift monitoring](docs/statistical-drift-monitoring.md) - PSI,
  optional KS, thresholds, and insufficient-data behavior.
- [Monitoring](docs/monitoring.md) - serving, job, promotion, and drift metrics.
- [SLOs and observability](docs/slos-and-observability.md) - SLI populations,
  SLO targets, error budgets, burn-rate alerts, dashboards, centralized logs,
  and safe correlation.
- [Load, stress, and soak testing](docs/load-stress-and-soak-testing.md) -
  deterministic k6 scenarios, bounded orchestration, reports, and local
  capacity-limit interpretation.
- [Release artifacts](docs/release-artifacts.md) - SBOM and security report
  evidence.
- [Staging deployment blueprint](docs/staging-deployment.md) - simple single-VM
  staging plan.
- [Kubernetes readiness assessment](docs/kubernetes-readiness-assessment.md) -
  evidence-based decision to defer Kubernetes and adoption triggers.
- [Kubernetes operational cost comparison](docs/kubernetes-operational-cost.md) -
  Compose versus future cluster cost and maintenance drivers.
- [Operations runbook](docs/operations-runbook.md) - local/staging operating
  commands.
- [Operational smoke check](docs/operational-smoke-check.md) - one-command
  service, readiness, registry, prediction, monitoring, and audit check.
- [Background jobs](docs/background-jobs.md) - persistent bounded local workers,
  job lifecycle, cancellation, recovery, and API usage.
- [Backup and restore](docs/backup-and-restore.md) - local backup,
  verification, and restore automation.
- [Isolated restore drill](docs/restore-drill.md) - temporary Docker restore
  validation without touching normal volumes.
- [Distributed state and multi-replica coordination](docs/distributed-state-and-multi-replica.md)
  - PostgreSQL leases, scoped locks, shared MinIO artifacts, and local limits.
- [Disaster recovery notes](docs/disaster-recovery.md) - PostgreSQL/MinIO
  recovery rehearsal and migration boundaries.
- [Screenshot checklist](docs/screenshot-checklist.md) - existing evidence and
  recommended additions.

## Evidence Screenshots

| Evidence | Screenshot |
| --- | --- |
| FastAPI API docs | ![FastAPI API docs](docs/assets/01-fastapi-docs.png) |
| /v1 prediction response | ![/v1 prediction response](docs/assets/02-v1-prediction-response.png) |
| Model aliases response | ![Model aliases response](docs/assets/03-model-aliases-response.png) |
| Statistical drift report | ![Statistical drift report](docs/assets/04-statistical-drift-report.png) |
| MLflow champion model | ![MLflow champion model](docs/assets/05-mlflow-champion-model.png) |
| MLflow training run | ![MLflow training run](docs/assets/06-mlflow-training-run.png) |
| Prometheus targets | ![Prometheus targets](docs/assets/07-prometheus-targets.png) |
| Grafana dashboard | ![Grafana dashboard](docs/assets/08-grafana-dashboard.png) |
| GitHub Actions CI | ![GitHub Actions CI](docs/assets/09-github-actions-ci.png) |
| Security/SBOM artifacts | ![Security/SBOM artifacts](docs/assets/10-security-sbom-artifacts.png) |
| Demo script output | ![Demo script output](docs/assets/11-demo-script-output.png) |

## Architecture Overview

```mermaid
flowchart LR
    raw["Raw data"] --> dvc["DVC pipeline\n ingest -> validate -> split"]
    dvc --> data["Processed train/validation data"]
    data --> trainer["Trainer service\n docker compose run --rm trainer"]
    trainer --> eval["Evaluation gates"]
    eval --> mlflow["MLflow tracking\n and model registry"]
    mlflow --> postgres["PostgreSQL\n MLflow backend"]
    mlflow --> minio["MinIO\n model artifacts"]
    mlflow --> api["FastAPI serving\n champion alias"]
    api --> json["JSON inference\n /v1/predictions, /v1/predictions/batch"]
    api --> csv["CSV batch upload\n /v1/predictions/batch/file"]
    api --> metrics["/metrics"]
    metrics --> prometheus["Prometheus"]
    prometheus --> grafana["Grafana dashboard"]
    gha["GitHub Actions CI"] --> tests["Ruff, pytest, mypy,\n DVC, Compose smoke"]
    tests --> api
```

## Tech Stack

- API: FastAPI, Pydantic, Uvicorn
- Model: scikit-learn RandomForestClassifier
- Experiment tracking and registry: MLflow
- Artifact storage: MinIO using S3-compatible APIs
- Metadata store: PostgreSQL
- Data pipeline: DVC
- Monitoring: Prometheus, Grafana, prometheus-client
- Runtime: Docker Compose
- Quality: Ruff, pytest, mypy
- CI: GitHub Actions with Docker Compose smoke testing

## Repository Structure

```text
configs/                     Training configuration
data/                        Local raw and processed data
docs/                        Architecture, data card, model card, threat model
infra/docker/                API, MLflow, and trainer Dockerfiles
infra/grafana/               Provisioned dashboards and datasource config
infra/prometheus/            Prometheus scrape config
reports/                     Local evaluation and batch prediction reports
src/modelops/core/           Shared settings and logging
src/modelops/data/           DVC pipeline stages
src/modelops/domain/         Breast cancer feature contract
src/modelops/evaluation/     Metrics, gates, and report writing
src/modelops/monitoring/     Drift, prediction logging, summaries
src/modelops/registry/       MLflow registration and alias promotion
src/modelops/promotion/      Generic policy contracts, evidence, decisions,
                             and guarded execution
src/modelops/persistence/    SQLite/PostgreSQL repositories and shared artifacts
src/modelops/serving/        FastAPI app, schemas, prediction, metrics
src/modelops/training/       Training config, PyFunc wrapper, train entrypoint
tests/                       Unit, integration, and e2e test structure
```

## Reusable Template

This repository also includes Template v2 at `templates/ai-modelops-template/`.
It is a Copier-style template for starting a new local-first ModelOps project
with explicit workload selection, a generated `configs/workload.yaml` manifest,
and selected model, serving, and monitoring contract wiring.

Generate a future project with:

```powershell
pip install copier
copier copy templates/ai-modelops-template ../my-new-modelops-project
```

Template v2 generates four workload-aware CPU reference paths:

- `tabular` + `classification` + `sklearn` + `synchronous` + `cpu`
- `image` + `classification` + `onnx` + `synchronous` + `cpu`
- `text` + `classification` + `onnx` + `synchronous` + `cpu`
- `llm` + `generation` + `deterministic` + `synchronous` + `cpu`

The image workload is a deterministic ONNX fixture for red/blue dominant image
classification. It is not a production CV model, and it does not add object
detection, segmentation, video, NLP, LLM, CUDA, or cloud deployment support.

The deterministic RAG path exposes `POST /v1/generation/rag` in generated
projects and has no batch or streaming route. The image reference also supports
an explicit DenseNet121 ONNX profile. The
fixture remains the default for offline CI; DenseNet artifacts must be exported
or supplied separately. See
[docs/densenet121-onnx-reference.md](docs/densenet121-onnx-reference.md).
Unsupported combinations fail clearly during generation instead of producing
misleading runtime code.

Each generated project is workload-pruned: it includes only the selected
adapter, serving and monitoring contracts, task package, dependencies, and
supported routes. See
[docs/template-conditional-rendering.md](docs/template-conditional-rendering.md)
for the tabular/image capability matrix.

See [docs/template-v2.md](docs/template-v2.md) for supported combinations and
[docs/template-validation.md](docs/template-validation.md) for generated-project
validation details.

## Policy-Controlled Promotion

The v0.4.0 platform can evaluate a candidate against the configured
`tabular-classifier-v1` policy before changing aliases. Evaluation is a dry run;
execution is admin-protected, runs through the existing background-job service,
and rechecks registry/evidence fingerprints to reject stale decisions. Champion
promotion requires separate manual approval by default and preserves the
previous champion for rollback handling. See
[docs/automated-promotion-policies.md](docs/automated-promotion-policies.md).

GitHub Actions also starts all four supported generated projects in isolated Linux
runners and exercises their real serving paths. See
[docs/generated-runtime-ci.md](docs/generated-runtime-ci.md) and
[docs/generated-project-cicd.md](docs/generated-project-cicd.md) for the
runtime and workflow details.

## Production Hardening

This project is production-style, not fully production-ready. See
[docs/production-hardening.md](docs/production-hardening.md) for the hardening
plan covering security, secrets, deployment, monitoring, rollback, CI/CD,
backups, and operational runbooks.

For simple staging planning, see
[docs/staging-deployment.md](docs/staging-deployment.md) and
[docs/operations-runbook.md](docs/operations-runbook.md). These are operational
blueprints, not evidence of an active cloud or production deployment.

Phase 84 evaluated Kubernetes and recorded a `KUBERNETES_DEFERRED` decision.
Docker Compose remains the recommended deployment for the current single-host,
low-volume portfolio scope. See the
[Kubernetes readiness assessment](docs/kubernetes-readiness-assessment.md) for
the evidence and adoption triggers; no Kubernetes manifests or cluster
deployment are claimed as implemented.

Phase 81 adds a concrete single-VM package under
[`deploy/staging/`](deploy/staging/), including a hardened API image, isolated
staging Compose topology, Nginx configuration, secret generation, firewall
guardrails, deployment/rollback scripts, backup verification, diagnostics, and
a manual GitHub Actions workflow. It is ready for review and host-side
execution, but this repository has not been connected to a real VM, DNS zone,
certificate issuer, or staging GitHub environment.

## Release Checklist

See [docs/release-checklist.md](docs/release-checklist.md) for the historical
validation checklist and [the v0.4.0 release checklist](docs/releases/v0.4.0-release-checklist.md)
for the current release. Read the [release scope](docs/releases/v0.4.0-release-scope.md),
[release notes](docs/releases/v0.4.0-release-notes.md), and
[operational readiness matrix](docs/releases/v0.4.0-operational-readiness.md)
before tagging.

The release package includes [artifact inventory](docs/releases/v0.4.0-artifact-inventory.md),
[verification commands](docs/releases/v0.4.0-verification-commands.md), and
[release evidence validation](docs/releases/release-evidence.schema.json).

Release evidence and supply-chain artifacts are documented in
[docs/release-artifacts.md](docs/release-artifacts.md), including SBOM and CI
security report outputs.

Local backup and restore automation is documented in
[docs/backup-and-restore.md](docs/backup-and-restore.md).
The isolated restore drill is documented in
[docs/restore-drill.md](docs/restore-drill.md).
The unified operational smoke check is documented in
[docs/operational-smoke-check.md](docs/operational-smoke-check.md).

## Distributed State Mode

The default local workflow remains SQLite-backed and single-instance. For a
small multi-replica deployment rehearsal, set `MODELOPS_STATE_BACKEND=postgres`,
give each replica a stable unique `MODELOPS_INSTANCE_ID`, and use the shared
PostgreSQL and MinIO services. The isolated validation command is:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/validate-multi-replica.ps1
```

This is coordination evidence for a production-style local control plane, not
an HA, exactly-once, cloud, or production-capacity claim. See
[distributed state and multi-replica coordination](docs/distributed-state-and-multi-replica.md)
and [disaster recovery notes](docs/disaster-recovery.md). The rehearsal seeds
its isolated registry with the reference model and removes its temporary
containers, network, and volumes when it completes.

## End-to-End Workflow

1. DVC data pipeline
   - Ingests the breast cancer dataset.
   - Validates schema expectations.
   - Splits data into train, validation, and test files.

2. Training
   - The dedicated trainer service runs `python -m modelops.training.train`.
   - Training reads `configs/training/baseline_random_forest.yaml`.
   - Data paths, target column, model parameters, and evaluation gates are configured.

3. MLflow registration and promotion
   - Training logs parameters, metrics, an evaluation report, model signature, and input example.
   - Passing models are registered as `baseline-classifier`.
   - The passing version is promoted to alias `champion`.

4. API serving
   - FastAPI loads the champion model from MLflow.
   - Stable `/v1` endpoints expose health, metadata, current model, reload, prediction, history, and drift.
   - Legacy unversioned endpoints remain available for backward compatibility.
   - Prometheus metrics remain available at `/metrics/`.

5. Batch inference
   - JSON batch prediction supports multiple records.
   - CSV upload validates required canonical feature columns, rejects empty and non-numeric inputs, and ignores extra columns safely.
   - Batch reports include metadata, predictions, probabilities, distribution, row count, and report path.

6. Monitoring
   - The API exports Prometheus metrics at `/metrics/`.
   - Prometheus scrapes the API service.
   - Grafana provisions a `ModelOps Control Plane` dashboard for serving operations.

7. CI validation
   - GitHub Actions runs code quality gates.
   - CI validates Docker Compose config.
   - CI builds API, trainer, and MLflow images.
   - CI starts the API stack and checks `/health`, `/metadata`, and `/metrics/`.

## Local Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e .
$env:PYTHONPATH="src"
```

## Environment Setup

Docker Compose uses `.env` for local overrides and also keeps safe local defaults
in `docker-compose.yml`, so the stack still works without a committed `.env`
file.

Create a local `.env` file when you want explicit configuration:

```powershell
Copy-Item .env.example .env
```

The values in `.env.example` are local demo credentials for PostgreSQL, MinIO,
MLflow artifact access, and Grafana. Do not use them for production, shared
infrastructure, or cloud deployments.

The local demo API keys are also defined in `.env.example`:

```text
MODELOPS_API_KEY=change-me-api-key
MODELOPS_ADMIN_API_KEY=change-me-admin-key
```

These are local demo values only. Replace them before using the API in any
shared environment.

Run local quality gates:

```powershell
ruff check .
ruff format --check .
pytest
mypy src tests
dvc dag
docker compose config
```

## Docker Compose Commands

Start the API, Prometheus, and Grafana stack:

```powershell
docker compose up -d api prometheus grafana
```

Run model training and registry promotion:

```powershell
docker compose run --rm trainer
```

Build runtime images:

```powershell
docker compose build api trainer mlflow
```

Stop the stack:

```powershell
docker compose down
```

Reset local Compose volumes:

```powershell
docker compose down -v
```

The trainer service is the preferred Docker path for training. Running training
inside the API container is kept for compatibility, but training and serving now
have separate runtime entrypoints.

## Quickstart

```powershell
Copy-Item .env.example .env
docker compose up -d api prometheus grafana
./scripts/demo.ps1
```

The demo exercises health, metadata, model reload, single prediction, JSON
batch prediction, CSV upload, batch history, monitoring summary, drift report,
model versions, and Prometheus metrics. It leaves the stack running so the
FastAPI docs, MLflow, Prometheus, and Grafana UIs can be inspected.

## Run The Demo

Run the local showcase script from PowerShell:

```powershell
./scripts/demo.ps1
```

The demo starts the API, Prometheus, and Grafana stack, waits for the API, then
exercises the stable `/v1` health, metadata, model reload, single prediction,
JSON batch prediction, CSV batch upload, batch history, prediction summary, and
drift reporting endpoints. It also lists MLflow model versions with
`/v1/models/versions`. Prometheus metrics are still checked at `/metrics/`.

Training is optional because it registers a new model version:

```powershell
./scripts/demo.ps1 -Train
```

Rollback is intentionally opt-in because it changes the MLflow `champion` alias:

```powershell
./scripts/demo.ps1 -RollbackVersion 1
```

If the champion model is missing, the default demo performs a one-time trainer
bootstrap because predictions cannot run without a registered champion model.

Stop the stack after the demo:

```powershell
docker compose down
```

## Operational Smoke Check

For a fast read-only check of an already-running stack:

```powershell
docker compose up -d api prometheus grafana
powershell -ExecutionPolicy Bypass -File scripts/smoke-check.ps1
```

Use JSON output for CI-style parsing:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/smoke-check.ps1 -JsonOutput
```

See [docs/operational-smoke-check.md](docs/operational-smoke-check.md) for
parameters, checks, and limitations.

## API Versioning

The `/v1` routes are the stable productized API surface. Existing unversioned
routes such as `/predict` and `/predict/batch` remain available for backward
compatibility. Prometheus metrics intentionally stay unversioned at `/metrics/`.

## API Authentication

The `/v1` product API uses simple header-based API-key authentication. This is
local API-key auth, not enterprise identity management.

Use the `X-API-Key` header:

```powershell
$headers = @{ "X-API-Key" = "change-me-api-key" }
$adminHeaders = @{ "X-API-Key" = "change-me-admin-key" }
```

- Public: `/v1/health`, `/v1/health/live`, `/v1/health/ready`, `/v1/metadata`
- Regular key: model info/current, prediction, batch prediction, batch history,
  monitoring summary, drift report, and model version listing
- Admin key: `/v1/models/reload`, `/v1/models/rollback`,
  `/v1/models/promote/staging`, `/v1/models/promote/champion`

Legacy unversioned routes remain available without API-key enforcement for
backward compatibility. `/metrics/` remains unchanged for Prometheus scraping.

`/v1/health/live` checks that the FastAPI process is alive. `/v1/health/ready`
checks that the champion model-serving path can load and returns `MODEL_NOT_READY`
with HTTP `503` until model-backed requests are ready.

## Identity And Authorization

The stable `/v1` surface supports an explicit identity model in addition to the
legacy local demo keys. `MODELOPS_AUTH_MODE=legacy` preserves current behavior;
`hybrid` accepts both credential types during migration; `identity` requires
secure `mops_<credential_id>_<secret>` credentials created by the bootstrap
procedure. Fixed permissions, built-in roles, resource scopes, job ownership,
service-account restrictions, and promotion separation of duties are documented
in [Identity and authorization](docs/identity-and-authorization.md).

This is local API-key authentication, not OAuth/OIDC or enterprise identity
management. Raw keys are never persisted or returned after one-time creation.

## API Consumer Package

Consumer-facing API artifacts are available for local integration and review:

- [API consumer guide](docs/api-consumer-guide.md)
- [API error reference](docs/api-error-reference.md)
- [Static OpenAPI schema](docs/api/openapi.json)
- [Postman collection](docs/api/postman_collection.json)
- [Python API client example](examples/api_client.py)
- [Audit logging](docs/audit-logging.md)
- [Model promotion workflow](docs/model-promotion-workflow.md)
- [Statistical drift monitoring](docs/statistical-drift-monitoring.md)

Regenerate the OpenAPI schema after route or schema changes:

```powershell
python scripts/export-openapi.py
```

## API Abuse Protection

The secured `/v1` API includes simple local abuse-protection controls:

- `MODELOPS_RATE_LIMIT_ENABLED=true`
- `MODELOPS_RATE_LIMIT_REQUESTS=60`
- `MODELOPS_RATE_LIMIT_WINDOW_SECONDS=60`
- `MODELOPS_MAX_BATCH_ROWS=1000`
- `MODELOPS_MAX_CSV_UPLOAD_BYTES=1048576`
- `MODELOPS_MAX_JSON_BODY_BYTES=1048576`
- `MODELOPS_REQUEST_TIMEOUT_SECONDS=30`
- `MODELOPS_DRIFT_PSI_THRESHOLD_LOW=0.1`
- `MODELOPS_DRIFT_PSI_THRESHOLD_HIGH=0.25`
- `MODELOPS_DRIFT_KS_P_VALUE_THRESHOLD=0.05`
- `MODELOPS_DRIFT_MIN_RECORDS=20`

Protected `/v1` routes are rate-limited per configured API key. Public
`/v1/health` and `/v1/metadata` are not rate-limited. Oversized JSON bodies,
CSV uploads, and batch requests return standardized errors.

Application API requests are also bounded by `MODELOPS_REQUEST_TIMEOUT_SECONDS`
(default `30`). Health, readiness, metrics, docs, and OpenAPI endpoints are
excluded from the timeout guard. Timed-out requests return HTTP `504` with
`REQUEST_TIMEOUT`. Cancelling a timed-out request may not immediately stop
synchronous model or file work already running in a worker thread.

This is in-process protection for the local prototype. It resets on API process
restart and is not shared across replicas. The API container also has a `30s`
Docker stop grace period so normal shutdown can finish in-flight cleanup without
corrupting audit logs, batch reports, or model state.

## Statistical Drift Monitoring

The drift report compares recent inference records with
`data/processed/train.csv` using PSI, optional KS statistics when SciPy is
available, and the previous relative mean difference signal.

```powershell
Invoke-RestMethod `
  -Uri http://localhost:8000/v1/monitoring/drift/report `
  -Headers $headers
```

Reports include feature-level PSI, KS statistic/p-value when available, drift
severity, top drifted features, thresholds used, reference dataset path, and
inference record count. If fewer than `MODELOPS_DRIFT_MIN_RECORDS` inference
records exist, the report returns `insufficient_data=true`.

See [docs/statistical-drift-monitoring.md](docs/statistical-drift-monitoring.md)
for thresholds, limitations, and production upgrade notes.

## Audit Logging

Important control-plane events are written to a local JSONL audit log at
`reports/audit/audit-log.jsonl` by default. The log rotates by size and keeps a
bounded number of local backups. It records failed auth, rate-limit rejections,
payload rejections, model reloads, and model rollbacks without storing raw API
keys.

Admins can inspect recent local events with:

```powershell
Invoke-RestMethod `
  -Uri "http://localhost:8000/v1/audit/events?limit=50" `
  -Headers $adminHeaders
```

See [docs/audit-logging.md](docs/audit-logging.md) for event shape,
configuration, and local limitations.

## Backup And Restore

Local backup automation captures PostgreSQL MLflow metadata, MinIO MLflow
artifacts, audit logs, and batch prediction reports into a timestamped
`backups/` folder with a SHA-256 manifest.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/backup-modelops.ps1 -DryRun
powershell -ExecutionPolicy Bypass -File scripts/backup-modelops.ps1
powershell -ExecutionPolicy Bypass -File scripts/verify-backup.ps1 -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ
powershell -ExecutionPolicy Bypass -File scripts/restore-modelops.ps1 -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ -DryRun
powershell -ExecutionPolicy Bypass -File scripts/restore-drill.ps1 -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ
```

Real restore requires `-ConfirmRestore`. See
[docs/backup-and-restore.md](docs/backup-and-restore.md) for safeguards,
excluded secrets, and recovery verification steps. The restore drill creates a
temporary Docker Compose project with isolated volumes and removes it by
default.

## API Examples

Health:

```powershell
Invoke-RestMethod http://localhost:8000/v1/health
```

Metadata:

```powershell
Invoke-RestMethod http://localhost:8000/v1/metadata
```

Current model:

```powershell
Invoke-RestMethod `
  -Uri http://localhost:8000/v1/models/current `
  -Headers $headers
```

Model reload:

```powershell
Invoke-RestMethod `
  -Uri http://localhost:8000/v1/models/reload `
  -Method Post `
  -Headers $adminHeaders
```

## Model Rollback Workflow

The model registry uses the configured model name `baseline-classifier` and
alias `champion`. Rollback changes which MLflow model version the `champion`
alias points to, then reloads the serving model by default.

List known model versions:

```powershell
Invoke-RestMethod `
  -Uri http://localhost:8000/v1/models/versions `
  -Headers $headers
```

Rollback to a previous version:

```powershell
$rollbackPayload = @{
  target_version = "1"
  reason = "Restore previous champion after manual validation."
  reload_after_rollback = $true
} | ConvertTo-Json

Invoke-RestMethod `
  -Uri http://localhost:8000/v1/models/rollback `
  -Method Post `
  -ContentType "application/json" `
  -Headers $adminHeaders `
  -Body $rollbackPayload
```

The demo script does not roll back by default because rollback mutates registry
state. Use `./scripts/demo.ps1 -RollbackVersion 1` only when you explicitly want
to move the local `champion` alias.

## Model Promotion Workflow

The registry supports a controlled local promotion path:

```text
model version -> staging -> champion
```

Use `/v1/models/aliases` to inspect the current `staging` and `champion`
targets. Admins can promote an explicit version to `staging`, then promote the
current `staging` alias to `champion`. Staging promotion does not reload the
serving model; champion promotion reloads only when
`reload_after_promotion=true`.

See [docs/model-promotion-workflow.md](docs/model-promotion-workflow.md) for
commands, audit events, and local limitations.

Single prediction:

```powershell
$payload = @{
  "mean radius" = 17.99
  "mean texture" = 10.38
  "mean perimeter" = 122.8
  "mean area" = 1001.0
  "mean smoothness" = 0.1184
  "mean compactness" = 0.2776
  "mean concavity" = 0.3001
  "mean concave points" = 0.1471
  "mean symmetry" = 0.2419
  "mean fractal dimension" = 0.07871
  "radius error" = 1.095
  "texture error" = 0.9053
  "perimeter error" = 8.589
  "area error" = 153.4
  "smoothness error" = 0.006399
  "compactness error" = 0.04904
  "concavity error" = 0.05373
  "concave points error" = 0.01587
  "symmetry error" = 0.03003
  "fractal dimension error" = 0.006193
  "worst radius" = 25.38
  "worst texture" = 17.33
  "worst perimeter" = 184.6
  "worst area" = 2019.0
  "worst smoothness" = 0.1622
  "worst compactness" = 0.6656
  "worst concavity" = 0.7119
  "worst concave points" = 0.2654
  "worst symmetry" = 0.4601
  "worst fractal dimension" = 0.1189
} | ConvertTo-Json

Invoke-RestMethod `
  -Uri http://localhost:8000/v1/predictions `
  -Method Post `
  -ContentType "application/json" `
  -Headers $headers `
  -Body $payload
```

Batch prediction:

```powershell
$batchPayload = @{
  records = @(
    $payload | ConvertFrom-Json
  )
} | ConvertTo-Json -Depth 4

Invoke-RestMethod `
  -Uri http://localhost:8000/v1/predictions/batch `
  -Method Post `
  -ContentType "application/json" `
  -Headers $headers `
  -Body $batchPayload
```

CSV batch upload:

```powershell
curl.exe -X POST `
  -H "X-API-Key: change-me-api-key" `
  -F "file=@data/processed/val.csv" `
  http://localhost:8000/v1/predictions/batch/file
```

Metrics:

```powershell
Invoke-WebRequest http://localhost:8000/metrics/
```

## Service URLs

| Service    | URL                   |
| ---------- | --------------------- |
| FastAPI    | http://localhost:8000 |
| MLflow     | http://localhost:5000 |
| MinIO      | http://localhost:9001 |
| Prometheus | http://localhost:9090 |
| Grafana    | http://localhost:3000 |

Default local MinIO credentials:

```text
username: see MINIO_ROOT_USER in .env.example
password: see MINIO_ROOT_PASSWORD in .env.example
```

Default local Grafana credentials:

```text
username: see GRAFANA_ADMIN_USER in .env.example
password: see GRAFANA_ADMIN_PASSWORD in .env.example
```

## Monitoring

Prometheus scrapes the API at:

```text
http://api:8000/metrics
```

Grafana provisions a dashboard titled `ModelOps Control Plane` with panels for:

- API scrape health
- prediction volume and prediction labels
- single prediction latency p50, p95, and average
- batch prediction throughput and row count
- batch prediction latency
- model reload count
- handled API errors

The Phase 79 observability layer also provisions control-plane, jobs, and
promotion/security dashboards; Prometheus recording and alert rules;
Alertmanager; and local Loki/Promtail log collection. Run the complete local
stack with `docker compose up -d` and validate the observability surfaces with:

```powershell
python scripts/validate_observability.py
```

The initial SLOs are configurable engineering objectives, not proven production
guarantees. The read-only reliability API requires the `reliability:read`
permission and reports `insufficient_data` rather than treating missing data as
healthy.

## GitHub Actions CI

The concrete project CI workflow runs quality, Compose smoke, and security
jobs. Template v2 generated projects receive a separate workload-aware CI/CD
workflow with quality, security, Docker build, and runtime smoke jobs. See
[docs/generated-project-cicd.md](docs/generated-project-cicd.md).

The concrete workflow runs three jobs:

1. `quality-gates`
   - Installs Python dependencies.
   - Runs Ruff, pytest, mypy, DVC DAG validation, and Docker Compose config validation.

2. `compose-smoke`
   - Builds `api`, `trainer`, and `mlflow` images.
   - Starts the minimum API stack with Docker Compose.
   - Verifies `/health`, `/metadata`, and `/metrics/`.
   - Waits for `/v1/health/ready` before running k6.
   - Runs a short k6 smoke load test against `/v1`.
   - Prints Compose diagnostics on failure.
   - Always tears down the stack with `docker compose down -v`.

3. `security`
   - Runs `pip-audit` for Python dependency vulnerabilities.
   - Runs `bandit` for Python static security scanning.
   - Runs `gitleaks` for secret scanning.
   - Runs `trivy` against the repository filesystem and API image.
   - Generates and uploads JSON security reports plus a Syft SPDX SBOM as CI
     artifacts.

## Security Scanning

Baseline security scanning is documented in
[docs/security-scanning.md](docs/security-scanning.md). The checks are intended
to catch common dependency, static-analysis, secret, and container findings
early. They do not replace production threat modeling, secret management, or
runtime security controls.

SBOM and release artifact handling is documented in
[docs/release-artifacts.md](docs/release-artifacts.md).

## Load Testing And Reliability Limits

Baseline k6 load tests are documented in
[docs/reliability-limits.md](docs/reliability-limits.md). Run them against an
already-running local stack:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/load-test.ps1 -Mode smoke
powershell -ExecutionPolicy Bypass -File scripts/load-test.ps1 -Mode predictions
```

The CI job runs only the short smoke test. These checks are not production
capacity certification and do not imply an SLA, SLO, autoscaling, or horizontal
scaling.

## Key Engineering Features

- Explicit platform/application/task boundaries with the breast-cancer classifier kept as a tabular reference workload.
- Task-agnostic `ModelAdapter` contract and explicit adapter registry; the
  existing tabular breast-cancer workload now runs through this contract.
- Pluggable serving-contract boundary for request conversion, CSV parsing,
  response serialization, and batch report formatting while preserving current
  `/v1` and legacy API behavior.
- Centralized breast cancer feature contract shared by API schemas, DataFrame construction, CSV validation, and MLflow signature generation.
- Unified structured FastAPI error responses.
- Prediction outputs include class probabilities when the model supports them.
- Batch prediction history and report artifacts.
- CSV validation for missing columns, empty files, and non-numeric required values.
- Dedicated trainer service separated from API serving runtime.
- MLflow PyFunc wrapper with signature and input example logging.
- Prometheus metrics for predictions, latency, batch jobs, model reloads, and handled API errors.
- Statistical drift report with PSI, optional KS test results, severity, and insufficient-data handling.
- Provisioned Grafana dashboard for serving operations.
- Docker Compose smoke testing in CI.
- Baseline CI security scanning with dependency, SAST, secret, filesystem, and image scans.
- Syft SBOM generation and uploaded CI security/release artifacts.
- Baseline k6 smoke load testing for the stable `/v1` API surface.
- In-process `/v1` rate limiting and stream-aware JSON request-size limits for
  local abuse protection.
- Local JSONL audit log for auth failures, abuse rejections, reloads, and
  rollbacks, with size-based rotation and retention.
- Fail-fast startup validation for production-safety config including rate
  limits, payload limits, audit settings, drift thresholds, and request
  timeouts.
- Request timeout handling with standardized `REQUEST_TIMEOUT` errors and
  graceful API shutdown settings.
- Local backup, verification, and restore scripts for MLflow metadata,
  artifacts, audit logs, and batch reports.
- Isolated restore drill for validating a backup in temporary Docker volumes.
- Unified operational smoke check for service health, readiness, registry,
  prediction, monitoring, audit, and optional backup verification.
- Docker API healthcheck plus explicit `/v1/health/live` and
  `/v1/health/ready` endpoints.
- Admin-protected MLflow alias promotion path from model version to `staging` to `champion`.

## Recruiter And Interviewer Summary

This is a production-style local ModelOps control plane, not a notebook demo.
It demonstrates how I think about ML systems beyond model training: typed API
contracts, model registry aliases, controlled promotion and rollback,
monitoring, drift checks, auditability, API consumer artifacts, CI gates,
security scans, SBOM evidence, and operational documentation.

The project is intentionally honest about its boundary. It is local-first and
Docker Compose based; it does not claim Kubernetes, cloud deployment,
enterprise identity, autoscaling, centralized secrets, or production SLA/SLOs.
The staging and hardening docs explain how I would evolve it for a real
deployment.

## Secrets And Infrastructure Hardening

Phase 82 adds a file-backed secret source, staging secret generation and
validation, PostgreSQL and MinIO least-privilege identities, four-network
segmentation, non-root/capability-limited containers, pinned API base-image
evidence, optional Cosign verification, encrypted `age` backup support, and
additional CI SBOM/configuration gates. See the
[infrastructure threat model](docs/security/infrastructure-threat-model.md)
and [secrets and infrastructure hardening guide](docs/secrets-and-infrastructure-hardening.md).
These controls strengthen the production-style local staging blueprint; they
do not make it independently audited, certified, highly available, or cloud
deployed.

## Skills Demonstrated

- MLOps system design across training, registry, serving, monitoring, and CI.
- FastAPI API design with typed request and response contracts.
- MLflow model tracking, artifact logging, registry promotion, and aliases.
- Docker Compose service design and runtime separation.
- Prometheus metric design with low-cardinality labels.
- Grafana dashboard provisioning.
- Data validation and reproducible pipeline thinking with DVC.
- Test-driven API contract hardening.
- Practical CI design for both Python checks and container smoke tests.
- Baseline security scanning and finding triage discipline.
- Reliability-limit documentation and low-risk load-test design.

## Known Local-Only Caveats

- Docker Compose uses `.env.example` local demo credentials for MinIO, PostgreSQL, MLflow artifact access, and Grafana. These are not production secrets.
- The stable `/v1` API has simple local API-key authentication, but the local
  stack does not implement enterprise identity management, TLS, cloud
  deployment, autoscaling, or Kubernetes. Kubernetes was evaluated and deferred
  for the current scope.
- Staging deployment documentation is a single-VM blueprint, not an implemented
  hosted environment.
- The included k6 tests are local smoke/development checks, not production
  capacity certification.
- `/v1` rate limiting is in-memory, resets on API restart, and is not shared
  across multiple API replicas.
- Audit logs are local JSONL files, not tamper-evident or centralized.
- Backups are local, unencrypted, and not copied off-host by default.
- MLflow may emit Git metadata warnings in slim containers because Git is not installed in those images.
- MLflow may warn that inferred integer output schema columns cannot represent missing values. This is currently a warning from signature inference, not a failing training condition.
- Compose volumes and local reports are development artifacts. Use `docker compose down -v` when you want a clean local reset.

## Future Improvements

- Add authentication and authorization for non-local deployments.
- Add production secret management instead of demo Compose credentials.
- Add richer model and data drift monitoring.
- Expand rollback rehearsals and automated verification around the controlled workflow.
- Add model explainability reports.
- Add load testing and latency SLO checks.
- Add cloud deployment documentation when an actual deployment target is implemented.

## Deployment Rollback

Release history, deterministic rollback plans, compatibility gates, backup requirements, maintenance mode, distributed locking, checkpoint recovery, and protected deployment routes are documented in [docs/deployment-and-infrastructure-rollback.md](docs/deployment-and-infrastructure-rollback.md). Application and versioned configuration rollback are planned and auditable; destructive database and host-infrastructure changes remain manual.

