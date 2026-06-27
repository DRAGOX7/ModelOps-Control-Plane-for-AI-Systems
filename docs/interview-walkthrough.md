# Interview Walkthrough

## 60-Second Explanation

ModelOps Control Plane is a production-style local MLOps system around a breast
cancer RandomForest classifier. The model is simple on purpose; the project
focuses on the control plane around it.

It includes a DVC data pipeline, a dedicated Dockerized trainer, MLflow tracking
and registry aliases, FastAPI `/v1` serving, API-key auth, single and batch
prediction, CSV validation, model reload, rollback, promotion from `staging` to
`champion`, Prometheus/Grafana monitoring, statistical drift reporting, audit
logs, CI quality/security/load checks, SBOM artifacts, and operational docs.

It is not a cloud production deployment. It is a local, inspectable system that
shows how I design the boundaries a production ML service would need.

## 3-Minute Explanation

The core problem is that many ML demos only show a model or an endpoint. I
wanted to show the operational system required to make a model service
maintainable.

The workflow starts with DVC stages for data ingest, validation, and splitting.
Training runs in a dedicated Docker Compose `trainer` service, logs metrics and
artifacts to MLflow, and registers a model named `baseline-classifier`. The API
serves the `champion` alias rather than a hardcoded local file.

On the serving side, FastAPI exposes stable `/v1` routes for health, metadata,
model info, prediction, batch prediction, CSV upload, monitoring, drift, reload,
rollback, and promotion. Protected `/v1` routes use `X-API-Key`; admin lifecycle
routes require a separate admin key. Rate limits, payload limits, standardized
errors, and local audit logs are included.

For operations, the project exports Prometheus metrics and provisions a Grafana
dashboard. It logs prediction records and generates a statistical drift report
using PSI, optional KS statistics, relative mean difference, severity, and
insufficient-data handling.

For delivery, GitHub Actions runs Ruff, pytest, mypy, DVC DAG validation, Docker
Compose config, Compose smoke tests, k6 smoke load tests, security scans, Trivy
image checks, and Syft SBOM generation. The repo also includes OpenAPI,
Postman, a Python client example, release docs, a staging blueprint, and an
operations runbook.

The production judgment is explicit: this is production-style and local-first,
not a fully production-ready cloud platform.

## Deep Technical Explanation

### Data And Training

- DVC defines the data preparation graph.
- Training is configured through `configs/training/baseline_random_forest.yaml`.
- The trainer logs metrics, model signature, input example, and artifacts to
  MLflow.
- Passing models are registered under `baseline-classifier`.

### Registry Lifecycle

- Serving loads `baseline-classifier@champion`.
- `/v1/models/versions` lists known versions.
- `/v1/models/aliases` shows alias targets.
- `/v1/models/promote/staging` points `staging` to a validated version.
- `/v1/models/promote/champion` points `champion` to `staging`, optionally
  reloading the model.
- `/v1/models/rollback` points `champion` back to a specific version.
- Lifecycle actions write audit events.

### Serving Contract

- `/v1` is the stable API surface.
- Legacy unversioned routes remain for backward compatibility.
- Pydantic schemas enforce request and response contracts.
- The breast-cancer feature list is centralized so API, batch, CSV validation,
  and MLflow signature generation share the same order.

### Security And Limits

- Regular and admin API keys are separate.
- Public endpoints are limited to health and metadata.
- Protected routes use in-process rate limiting.
- Batch rows and payload sizes have configurable caps.
- Errors use standardized response codes.

### Monitoring

- Prometheus metrics expose prediction volume, latency, batch activity, reloads,
  and handled errors.
- Grafana is provisioned from repo config.
- Prediction logs support summaries and drift reports.
- Statistical drift uses PSI, optional KS, and an insufficient-data guard.

### CI And Release Evidence

- Quality gates run on every PR/push.
- Compose smoke proves the stack can start and serve.
- k6 smoke verifies low-load API behavior.
- Security job runs pip-audit, Bandit, Gitleaks, Trivy, and Syft.
- CI uploads SBOM and security reports as release evidence.

## Likely Questions And Strong Answers

### Why use a simple RandomForest model?

The goal is to demonstrate ModelOps system design, not model novelty. A simple
model makes the control-plane behavior inspectable: registry aliases, API
contracts, batch validation, drift, monitoring, CI, and lifecycle controls.

### Why MLflow aliases?

Aliases decouple serving from a fixed model file or version. The API can load
`champion`, and operators can promote, roll back, and reload without changing
application code.

### Why keep legacy unversioned routes?

Backward compatibility. `/v1` is the stable product surface, but old routes keep
existing demos and tests working.

### Why not add Kubernetes?

Kubernetes would add operational surface area without proving the core ModelOps
concepts. For this portfolio project, Docker Compose is enough to demonstrate
service boundaries and local reproducibility. The production-hardening docs
explain when Kubernetes might be appropriate.

### Is API-key auth production-ready?

No. It is a local control-plane guard. Production would need OAuth/OIDC or an
identity-aware gateway, RBAC, rotation, centralized secrets, audit retention,
and stronger network controls.

### Why use PSI and KS for drift?

PSI is common for distribution stability checks and is easy to explain. KS gives
an additional numeric distribution-shift signal when SciPy is available. The
report also marks insufficient data so it does not overclaim on tiny samples.

### What breaks at 10x scale?

In-memory rate limiting is not shared across replicas, local JSONL audit logs
do not centralize, Compose is not highly available, and local MLflow/MinIO/
Postgres need hardened storage and backups. The system would need a managed
deployment target, centralized logs, distributed rate limits, secret management,
and alerting.

### How would you deploy this to staging?

Start with the documented single-VM Compose blueprint: HTTPS reverse proxy,
environment-specific `.env`, private admin services, persistent volumes,
backups, firewall rules, smoke tests, and rollback procedure. Then graduate to
a managed container platform or Kubernetes only if scale and operational needs
justify it.

## Tradeoffs

- Docker Compose is simple and reproducible, but not highly available.
- Local API keys are easy to demo, but not enterprise identity.
- JSONL audit logs are transparent, but not tamper-evident.
- PSI/KS drift checks are lightweight, but not a complete model-governance
  system.
- Keeping legacy routes increases surface area, but preserves compatibility.

## Production Improvements

- Replace demo credentials with secret-managed environment credentials.
- Add OAuth/OIDC, RBAC, and key rotation.
- Add TLS, ingress policy, and private service networking.
- Move audit logs to centralized tamper-evident storage.
- Add alert rules and incident routing.
- Store historical drift reports and define SLOs.
- Add signed image releases, provenance, and vulnerability exception policy.
- Validate promotion with automated smoke predictions and approval workflows.
