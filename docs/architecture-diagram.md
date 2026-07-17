# Architecture Diagram

The application composition also wires a process-wide SQLite-backed job service
with bounded local workers. It is a single-node extension for long-running
operations, not a distributed queue.

This diagram is source documentation for the production-style local ModelOps
Control Plane. It describes implemented local components plus CI/release
evidence flows. It does not claim cloud production deployment.

Kubernetes was evaluated in Phase 84 and deferred. No Kubernetes workload is
shown as an implemented runtime component; the deployment boundary remains the
single-VM Compose package.

```mermaid
flowchart LR
    user["API consumer or demo script"] --> api["FastAPI /v1 API"]

    subgraph api_layers["API control layers"]
        api --> auth["X-API-Key auth"]
        auth --> permissions["Principal roles and permissions"]
        permissions --> limits["Rate limits and payload guards"]
        limits --> audit["Audit logging"]
    end

    permissions --> identity_state["SQLite or PostgreSQL identity state\nprincipals, hashes, roles, revisions"]

    audit --> serving["Model serving"]
    adapters["ModelAdapter contract and registry\nselected tabular adapter"]
    contracts["ServingContract base\nselected tabular API contract"]
    monitoring_contract["MonitoringContract base\nselected tabular monitoring contract"]
    adapters --> serving
    contracts --> serving
    monitoring_contract --> serving
    task_contract["Selected task contract\ntabular, image, or text reference"] --> serving
    serving --> model_loader["Champion model loader"]
    model_loader --> mlflow_registry["MLflow registry\nbaseline-classifier aliases"]
    mlflow_registry --> postgres["PostgreSQL\nMLflow backend store"]
    mlflow_registry --> minio["MinIO\nmodel artifact store"]

    subgraph shared_state["Optional shared operational state"]
        state_contracts["Repository contracts"] --> state_db["PostgreSQL\njobs, leases, revisions, locks"]
        state_contracts --> job_artifacts["MinIO\njob payloads and results"]
        state_db --> replicas["API replica A / API replica B"]
        job_artifacts --> replicas
    end

    task_contract --> training["Training and evaluation"]
    trainer["Dockerized trainer service"] --> training
    training --> mlflow_registry
    training --> reports["Evaluation reports"]

    dvc["DVC pipeline\ningest, validate, split"] --> data["Processed data"]
    data --> training
    data --> drift["Statistical drift report\nPSI, KS, mean diff"]

    serving --> predictions["Prediction responses"]
    serving --> batch["JSON batch and workload-specific file inference"]
    serving --> prediction_logs["Prediction logs"]
    prediction_logs --> summary["Prediction summary"]
    prediction_logs --> drift

    serving --> metrics["Prometheus /metrics"]
    metrics --> prometheus["Prometheus"]
    prometheus --> grafana["Grafana dashboard"]

    admin["Admin operator"] --> lifecycle["Model lifecycle API"]
    lifecycle --> reload["Reload champion"]
    lifecycle --> rollback["Rollback champion alias"]
    lifecycle --> promotion["Promote version -> staging -> champion"]
    reload --> model_loader
    rollback --> mlflow_registry
    promotion --> mlflow_registry
    lifecycle --> audit

    ci["GitHub Actions CI"] --> quality["Ruff, pytest, mypy, DVC, Compose config"]
    ci --> compose["Docker Compose smoke"]
    ci --> load["k6 smoke load test"]
    ci --> security["pip-audit, Bandit, Gitleaks, Trivy"]
    ci --> sbom["Syft SBOM and security artifacts"]

    quality --> api
    compose --> api
    load --> api
    security --> release_artifacts["CI release evidence"]
    sbom --> release_artifacts
```

The operational path also includes Prometheus recording and alert rules,
Alertmanager, Grafana dashboards, and Loki/Promtail centralized logs. Request,
job, promotion, and audit records share safe correlation fields without using
high-cardinality IDs as metric labels.

Future generation/RAG composition follows a separate path: a versioned prompt
contract and retriever feed a generation adapter through a transport-neutral
RAG pipeline. It is contract-only today and is not connected to the deployed
tabular API.

## Main Boundaries

```mermaid
flowchart LR
    Client[Operator] --> Evaluate[Promotion evaluate]
    Evaluate --> Evidence[Typed evidence collector]
    Evidence --> Policy[Registered policy]
    Policy --> Decision[(SQLite decision store)]
    Client --> Execute[Admin execute]
    Execute --> Job[Existing job service]
    Job --> Gateway[MLflow registry gateway]
    Gateway --> Aliases[staging / champion aliases]
    Gateway --> Rollback[Previous champion rollback]
    Policy --> Metrics[Prometheus promotion metrics]
    Policy --> Audit[JSONL audit events]
```

- **Platform boundary:** auth, rate limits, audit, errors, metrics, registry lifecycle, backup helpers, timeouts, and the generic adapter contract do not import the task package.
- **Task boundary:** the breast-cancer feature and label contract lives under `modelops.tasks.tabular_breast_cancer` as the current tabular reference workload.
- **Adapter boundary:** the existing tabular breast-cancer workload now runs
  through the `ModelAdapter` contract. A separate lightweight ONNX image
reference workload exists for Template v2, but it is not wired into the
  deployed breast-cancer API.
- **Serving-contract boundary:** the selected tabular contract owns request conversion, CSV validation, response serialization, and batch report serialization while preserving current API behavior.
- **Training boundary:** data preparation and model registration are separate
  from serving.
- **Serving boundary:** FastAPI exposes stable `/v1` product routes and keeps
  Prometheus metrics unversioned.
- **Lifecycle boundary:** reload, rollback, and promotion are admin-protected
  operational controls.
- **Monitoring boundary:** metrics, prediction logs, summaries, and drift
  reports are separate from prediction execution.
- **Release boundary:** CI quality gates, security scans, SBOMs, and smoke tests
  provide reviewable evidence for releases.

- **Distributed-state boundary:** the application selects SQLite/local artifacts
  for the default single-node workflow or PostgreSQL/MinIO repositories for a
  small coordinated replica rehearsal. Job leases, state revisions, and
  promotion locks are shared; process-local metrics still require aggregation.

- **Monitoring-contract boundary:** operational telemetry stays generic; tabular observations, summaries, PSI/KS drift, and drift report formatting live behind the selected monitoring contract.
- **Template v2 boundary:** generated projects receive a workload manifest plus
  explicit adapter, serving-contract, monitoring-contract, task, and composition
packages for the supported tabular and image ONNX reference workloads.

## Staging Security Overlays

The staging package adds four explicit Docker networks: `edge`,
`application`, `state`, and `observability`. Secrets enter services through
individual read-only mounts. PostgreSQL and MinIO remain off the edge network;
only the reverse proxy publishes host ports. This is Compose segmentation on a
single VM, not a replacement for host firewalling or a service mesh.

## Deployment Rollback Boundary

The deployment service records release evidence in the shared state backend,
builds deterministic plans, checks compatibility and backups, acquires the
deployment lock, persists checkpoints, and delegates infrastructure mutation to
the approved staging runner. Maintenance mode pauses mutable API traffic while
health and read-only operational checks remain available.
