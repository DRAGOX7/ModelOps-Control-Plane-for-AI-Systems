# Production Hardening Plan

This project is a production-style local MLOps control plane with a tabular
reference workload. It demonstrates many of the engineering boundaries used in
production ML platforms, but it is not fully
production-ready. It does not currently implement cloud deployment,
Kubernetes, production identity management, autoscaling, TLS termination,
centralized secret management, or production alerting.

The repository includes a deterministic offline RAG reference workload in
addition to the LLM/RAG contracts. It is not a production provider, vector
database, streaming API, or semantic evaluation. Any future
deployment would need provider governance, prompt/version review, context and
token budgets, cancellation behavior, privacy controls, retrieval evaluation,
citation validation, cost monitoring, and safety/abuse testing.

The text reference workload is intentionally a deterministic fixture. Future
NLP hardening should add representative language evaluation, tokenizer/model
version pinning, privacy review, multilingual coverage, and semantic-quality
monitoring before treating text predictions as production evidence.

## Current System Status

Implemented today:

- FastAPI inference service with health, metadata, model reload, single
  prediction, JSON batch prediction, CSV batch prediction, batch history,
  monitoring, drift, and metrics endpoints.
- Separate `/v1/health/live` and `/v1/health/ready` checks so local operations
  can distinguish API process liveness from model-serving readiness.
- Bounded application request execution with `MODELOPS_REQUEST_TIMEOUT_SECONDS`
  and standardized HTTP `504` `REQUEST_TIMEOUT` responses.
- Graceful API shutdown logging plus a Docker `30s` stop grace period for local
  Compose operation.
- Startup validation for production-safety configuration such as rate limits,
  payload limits, audit log path, API keys, and drift thresholds.
- Explicit reusable platform, application composition, and breast-cancer tabular
  task package boundaries documented in [platform-boundaries.md](platform-boundaries.md).
- Dedicated Docker Compose trainer service for model training and MLflow
  registry promotion.
- MLflow tracking and model registry backed by PostgreSQL and MinIO.
- DVC data pipeline for local data preparation stages.
- Prometheus metrics and a provisioned Grafana dashboard.
- GitHub Actions quality gates and Docker Compose smoke testing.
- Baseline CI security reports and Syft SBOM artifact generation.
- Local PowerShell demo script for a reproducible showcase flow.
- Unified operational smoke check for local service health, readiness, registry,
  prediction, monitoring, audit, and optional backup verification.
- Reusable Copier-style ModelOps template scaffold.
- Documentation blueprint for a simple single-VM staging deployment.

Current scope:

- Local-first portfolio system.
- Demo credentials in `.env.example`.
- Docker Compose runtime, not a production orchestrator.
- Staging deployment documentation is a blueprint, not an active hosted
  environment.
- Simple local API-key authentication exists for the `/v1` API, but there is no
  enterprise identity management, external secrets, TLS, autoscaling, or
  managed cloud infrastructure.
- Phase 78 adds local principals, fixed permissions, built-in roles, scoped job
  ownership, scrypt-backed credential lifecycle, hybrid/identity migration
  modes, and PostgreSQL-backed authorization state for the small replica
  rehearsal. This remains application-level local identity, not OAuth/OIDC,
  enterprise SSO, gateway policy, or production IAM.

## What Is Already Production-Style

- Clear separation of training, serving, registry, monitoring, and data
  pipeline concerns.
- Typed FastAPI request and response contracts.
- Centralized feature contract for the concrete breast cancer model under `modelops.tasks.tabular_breast_cancer`, with legacy domain imports preserved.
- Structured error responses for validation and CSV upload failures.
- Model registry alias flow using `baseline-classifier@champion`.
- Dedicated trainer runtime instead of training inside the API container.
- Prometheus metrics for serving operations.
- Grafana dashboard provisioning.
- Docker Compose smoke test in CI.
- API container healthcheck based on model-serving readiness.
- Fail-fast settings validation for local abuse-protection, audit, and drift
  controls.
- Local reproducibility through DVC, Docker Compose, and `scripts/demo.ps1`.
- Operator-oriented smoke validation through `scripts/smoke-check.ps1`.
- Central permission dependencies for protected `/v1` routes, with explicit
  administrator, operator, reviewer, approver, viewer, and service-account
  boundaries.

## What Is Still Local/Demo-Only

- Credentials are local demo values, not production secrets.
- Docker Compose services expose ports directly on localhost.
- MLflow, MinIO, PostgreSQL, Grafana, and legacy unversioned FastAPI routes are
  not protected by production authentication in this repo.
- No TLS termination or certificate management is implemented.
- No production network segmentation or ingress policy is implemented.
- Local backup, verification, and restore automation exists for PostgreSQL
  MLflow metadata, MinIO MLflow artifacts, audit logs, and batch prediction
  reports.
- An isolated local restore drill validates backups in temporary Docker volumes
  without touching normal ModelOps volumes.
- No encrypted off-host backup, scheduled backup, or production disaster
  recovery system is implemented.
- No autoscaling, rollout controller, blue/green deployment, or canary release
  mechanism is implemented.
- No alert routing to email, Slack, PagerDuty, or incident systems is
  implemented.

## Production Readiness Matrix

| Area | Current state | Production requirement | Priority |
| --- | --- | --- | --- |
| API serving | FastAPI service with local Compose runtime and API container healthcheck | Hardened deployment target, readiness checks, resource limits, rollout strategy | High |
| Authentication | Local `/v1` API-key auth only | AuthN/AuthZ for API, MLflow, Grafana, and MinIO | High |
| Secrets | Demo `.env.example` values | Secret manager or sealed deployment secrets with rotation | High |
| TLS/networking | Plain local HTTP | TLS termination, ingress policy, private service networking | High |
| Database | Local PostgreSQL container | Managed or hardened PostgreSQL with backup, retention, monitoring | High |
| Object storage | Local MinIO container | Hardened bucket policies, encryption, lifecycle rules, backup plan | High |
| Registry | MLflow local service | Access control, registry audit trail, model approval workflow | High |
| Monitoring | Prometheus and Grafana dashboards | Alert rules, SLOs, notification routing, retention | High |
| Logging | Local logs and reports | Centralized structured logs with correlation IDs and audit retention | Medium |
| CI/CD | Quality gates and Compose smoke test | Build provenance, image scanning, deploy workflows, rollback gates | Medium |
| Data/drift | Local PSI/KS drift report | Scheduled drift jobs, validated baselines, thresholds, alerting, retraining policy | Medium |
| Performance | No load test gate | Load tests, latency budgets, capacity plans, resource limits | Medium |
| Backups | Local PowerShell backup, verification, and restore scripts | Encrypted off-host backups, scheduled restore drills, RPO/RTO ownership | High |
| Cost | Local Docker only | Resource quotas, budgets, utilization dashboards | Low |

## Security Hardening

Required before production:

- Add a threat model for deployed infrastructure and data flows.
- Expand baseline CI security checks into a maintained security program:
  dependency scanning, SAST, secret scanning, container scanning, SBOM
  generation, vulnerability triage, and accepted-risk tracking.
- Preserve release evidence such as SBOMs and scanner reports as CI artifacts.
- Add DAST against a staging deployment once one exists.
- Restrict file upload handling to known-safe CSV inputs with size limits,
  content-type checks, row limits, and scanning if required by the environment.
- Add explicit CORS policy for real clients.
- Add request size, timeout, and rate limits.
- Keep startup validation strict so invalid rate limits, payload limits, audit
  paths, API keys, or drift thresholds stop the service before it accepts
  traffic.
- Use least-privilege service accounts for API, trainer, MLflow, object storage,
  and database access.
- Run containers as non-root where practical.
- Add image signing or provenance verification if the deployment environment
  requires it.

## Authentication And Authorization

Current state:

- The stable `/v1` product API uses simple local API-key authentication with
  `X-API-Key`.
- The `/v1` API has in-process rate limiting and stream-aware JSON request-size
  limits for local abuse protection; the JSON limit is enforced even when a
  client omits `Content-Length`.
- `/v1/health` and `/v1/metadata` are public.
- `/v1/models/reload` requires the admin API key.
- `/v1/models/rollback` requires the admin API key because it mutates the
  MLflow `champion` alias.
- `/v1/models/promote/staging` and `/v1/models/promote/champion` require the
  admin API key because they mutate MLflow aliases.
- Legacy unversioned routes remain unprotected for backward compatibility.
- This is not enterprise identity management.

For a remote deployment, retain application-level limits and also enforce
request-body limits at the reverse proxy or gateway. The local in-process guard
is intentionally single-instance and is not a substitute for distributed edge
controls.

Production options:

- Put the API behind an identity-aware gateway or reverse proxy.
- Add OAuth2/OIDC integration for user-facing API access.
- Use service-to-service credentials for trainer, API, MLflow, and storage.
- Define role boundaries:
  - inference caller,
  - batch operator,
  - model trainer,
  - model approver,
  - platform administrator.
- Protect MLflow, Grafana, MinIO, and PostgreSQL administrative access.
- Add key rotation, audit logs, gateway-level controls, and RBAC before exposing
  the API outside a local or private environment.
- Replace the in-memory limiter with Redis, an API gateway, or another
  distributed limiter before running multiple API replicas.

## Secret Management

Current state:

- `.env.example` contains local demo credentials.
- Docker Compose resolves those values for local development.

Production requirements:

- Store credentials in a secret manager or deployment-native secret mechanism.
- Rotate database, object storage, API, and registry credentials.
- Avoid printing secrets in logs, CI output, or demo scripts.
- Use separate credentials per environment: local, staging, production.
- Use short-lived credentials where the platform supports them.

## TLS And Networking

Production requirements:

- Terminate TLS at a trusted ingress, reverse proxy, or load balancer.
- Keep PostgreSQL, MinIO, MLflow, and Prometheus on private networks.
- Expose only required public API routes.
- Restrict administrative UIs by VPN, private network, SSO, or allowlists.
- Add network policies or firewall rules between services.

## Deployment Options

This repo does not implement any production deployment target. Plausible paths:

- Single VM or internal server with hardened Docker Compose for a small internal
  deployment.
- Managed container platform for the API and trainer jobs.
- Kubernetes for teams that need scaling, rollout controls, service accounts,
  network policies, and managed secrets.
- Managed MLflow-compatible service or hosted tracking backend if operations
  cost matters more than self-hosting control.

Pick the smallest deployment target that satisfies uptime, security, compliance,
and team operations requirements.

The current staging plan is documented in
[staging-deployment.md](staging-deployment.md). It uses a single-VM Docker
Compose blueprint with HTTPS handled by a reverse proxy, environment-specific
configuration, persistent volumes, smoke tests, backups, and firewall guidance.

## Database And Object Storage Hardening

PostgreSQL requirements:

- Persistent storage outside ephemeral containers.
- Automated backups with tested restore procedures.
- Connection limits and pooling.
- Version upgrades and patching process.
- Monitoring for disk, CPU, memory, slow queries, connection saturation, and
  backup health.

Object storage requirements:

- Bucket-level least privilege.
- Server-side encryption if required.
- Lifecycle policies for old artifacts.
- Backup or replication strategy.
- Artifact retention policy tied to model governance needs.

## MLflow Registry Hardening

Required before production:

- Protect the MLflow UI and API with authentication.
- Restrict who can register models and move aliases.
- Record model approval metadata.
- Keep immutable links between model version, training data version, code
  version, metrics, and artifacts.
- Add governance around alias changes such as `staging`, `champion`,
  `candidate`, and `rollback`.

## Model Rollback Strategy

Current state:

- Serving loads `baseline-classifier@champion`.
- API supports model version listing, admin-protected alias rollback, and model
  reload.
- Local JSONL audit events are written for reload and rollback requests,
  successes, and failures.
- Local JSONL audit logs rotate by size and retain a bounded number of backup
  files.

Production strategy:

- Keep the previous production model version discoverable.
- Use explicit aliases such as `champion`, `previous_champion`, and `candidate`.
- Add an approval workflow before changing production aliases.
- Emit audit logs for rollback actor, reason, source version, target version,
  timestamp, and reload outcome.
- Validate rollback with smoke predictions before switching traffic.
- Alert when the production alias changes or rollback reload fails.
- Log every alias update with actor, reason, metrics, and timestamp.
- Document manual and automated rollback steps.
- Require staged promotion policy checks before a rollback target can become
  `champion`.
- Add a deployment gate that blocks promotion if evaluation, latency, or drift
  thresholds fail.

## Model Promotion Strategy

The local reference system now includes typed, evidence-based promotion
evaluation with dry-run decisions, stale-state checks, manual champion approval,
and rollback-aware MLflow alias execution. This remains a single-instance
workflow. Production hardening would require stronger identity and separation
of duties, signed evidence and artifacts, distributed locking, approval expiry,
centralized audit storage, and an independently verified post-promotion gate.

Current state:

- API supports regular-key alias inspection through `/v1/models/aliases`.
- API supports admin-protected promotion from a specific model version to
  `staging`.
- API supports admin-protected promotion from `staging` to `champion`.
- Champion promotion reloads serving only when requested.
- Local JSONL audit events are written for promotion requests, successes, and
  failures.

Production hardening:

- Require approval before moving `staging` to `champion`.
- Attach evaluation report, data version, code version, and approver metadata to
  every promotion decision.
- Run smoke predictions and latency checks after alias updates.
- Alert on `champion` alias changes and failed promotion reloads.
- Separate model trainer, model approver, and platform administrator roles.
- Keep an explicit promotion changelog for release review and incident response.

## Monitoring And Alerting

Current state:

- Prometheus metrics and Grafana dashboard exist.

Production additions:

- Define SLOs for availability, latency, error rate, and prediction freshness.
- Add alert rules for API down, high error rate, high latency, model reload
  failures, batch failures, stale predictions, drift, disk pressure, and failed
  scrapes.
- Route alerts to the team's incident process.
- Add retention planning for metrics.
- Track both platform metrics and model-quality metrics.

## Logging And Audit Trails

Production requirements:

- Centralized structured logs.
- Correlation/request IDs across API, batch jobs, and model reload events.
- Audit logs for model registration, alias changes, training runs, and batch
  uploads.
- Replace local JSONL rotation with database-backed or object-storage-backed
  audit retention.
- Add tamper-evident, centralized audit storage.
- Integrate audit events with SIEM, retention policy, and user identity/RBAC.
- Retention policies for logs and reports.
- Privacy review for inference records and uploaded data.

## Data Validation And Drift Monitoring Upgrades

Current state:

- CSV validation and a statistical drift report exist.
- Drift uses PSI, optional KS statistics, relative mean difference, severity,
  thresholds, and an insufficient-data guard.

Production additions:

- Versioned feature schemas.
- Dataset quality checks before training and before batch inference.
- Reference baseline management for drift comparisons.
- Scheduled drift monitoring.
- Threshold validation using representative production or staging traffic.
- Alerts when drift exceeds validated thresholds.
- Historical drift report storage and trend analysis.
- Segment-level drift analysis for important cohorts.
- Clear retraining and investigation policy.
- Data leakage checks and data retention rules.

## CI/CD Improvements

Current state:

- Ruff, pytest, mypy, DVC DAG validation, Docker Compose config validation, and
  Compose smoke testing are implemented.
- Template v2 has generated-project tests and a local validation script for
  tabular, image, text, and deterministic RAG CPU reference workloads.
- CI runtime smoke tests generate, install, start, and serve predictions from
  all four supported Template v2 workloads in isolated Linux jobs.
- Template v2 generated projects now render workload-aware quality, security,
  Docker build, and runtime smoke jobs with short-lived artifacts.

Production additions:

- Build and publish versioned container images.
- Pin and scan base images.
- Generate software bills of materials if required.
- Upload SBOM and security scan reports as release evidence.
- Add artifact attestation and signed provenance before production releases.
- Add deployment workflow with environment approvals.
- Add rollback workflow.

The optional DenseNet121 reference profile should remain subject to artifact
provenance, license review, checksum validation, model-quality validation, and
resource testing before any shared deployment. The current export and MLflow
registration scripts are local tooling, not a production model supply-chain
approval process.
- Run integration tests against staging.
- Run the operational smoke check after staging deploys and restores.
- Run contract tests against generated API schema.
- Run Template v2 generation validation in CI with `scripts/validate-template.ps1`.
- Add matrix template generation tests as additional image, text, and LLM
  reference workloads exist.
- Add semantic versioning and release notes for the template scaffold.
- Keep adapter-boundary validation in CI as additional concrete adapters are
  added; do not let reusable platform modules import concrete task packages or
  serving framework schemas. The deployed API still uses the tabular
  breast-cancer adapter; the image workload remains reference scaffold code.
- Preserve build artifacts and test reports.

## API Lifecycle Management

Current state:

- `/v1` is the stable productized API surface.
- Unversioned routes remain available for backward compatibility.
- `/metrics/` remains unversioned for Prometheus compatibility.

Future production work:

- Publish a formal API deprecation policy.
- Define how long unversioned routes are supported before removal.
- Add consumer onboarding docs with request examples, response schemas, and
  expected error contracts.
- Generate maintained SDKs from the OpenAPI contract once the API stabilizes.
- Publish an API changelog for response-contract and lifecycle changes.
- Write a version migration guide before introducing a future `/v2` API.
- Provide a developer portal or internal API catalog for consumers.
- Put the API behind an API gateway when quota enforcement, request routing,
  and centralized policy controls are required.
- Add authentication and authorization before exposing the API outside a local
  or private environment.
- Replace local demo API keys with secret-managed credentials and documented
  rotation.
- Add rate limits and quota policies for prediction and batch endpoints.
- Move rate-limit policy enforcement to a shared production control plane or API
  gateway when serving multiple replicas or external consumers.
- Plan future `/v2` migrations with contract tests and parallel support windows.

## Container Security Scanning

Current state:

- CI runs baseline Trivy scans against the repository filesystem and API image.

Recommended:

- Scan Docker images for known vulnerabilities.
- Fail CI for critical vulnerabilities without accepted exceptions.
- Define a container base image policy covering approved images, update cadence,
  severity thresholds, and exception expiry.
- Pin image versions and review base image updates.
- Prefer non-root containers.
- Minimize image contents and remove build-only tooling from runtime images.
- Generate and retain SBOMs for release images.
- Sign container images and release artifacts when a registry/release channel is
  selected.
- Define vulnerability exception ownership, severity thresholds, and expiry.

## Dependency Scanning

Current state:

- CI runs baseline `pip-audit` against the Python environment.

Recommended:

- Scan Python dependencies for vulnerabilities.
- Pin direct dependencies and review transitive updates.
- Add a scheduled dependency update workflow.
- Keep MLflow, FastAPI, Pydantic, scikit-learn, and container base images
  current with tested upgrades.
- Define a vulnerability triage process with ownership, severity rules,
  remediation timelines, and documented exceptions.

## Load Testing And Performance Testing

Current state:

- CI runs a short k6 smoke load test against the local `/v1` API.
- A moderate local k6 prediction test exists for developer-run checks.
- These tests are not production capacity certification.

Required before production:

- Define SLOs for availability, latency, error rate, and prediction freshness.
- Define p95 and p99 latency targets for single prediction, JSON batch
  prediction, and CSV upload paths.
- Load test `/v1/predictions`, `/v1/predictions/batch`, and CSV upload paths
  against a staging environment with representative traffic.
- Add stress tests, spike tests, and soak tests.
- Measure cold start, reload time, and model load time.
- Keep request timeouts aligned with endpoint workload budgets, then add
  worker/concurrency limits and broader failure-mode tests.
- Add autoscaling policy only after measuring real bottlenecks in the chosen
  deployment target.
- Alert on high p95/p99 latency, elevated error rate, saturation, failed reloads,
  and stale prediction activity.
- Add resource limits and capacity plans for CPU, memory, and storage.
- Test behavior with large CSV files, malformed files, concurrent uploads, and
  long-running synchronous model/file operations. The current timeout guard
  bounds the HTTP response path, but synchronous work may continue briefly while
  cancellation unwinds.

The repository includes bounded k6 scenarios and timestamped reports for
baseline, expected load, stress, spike, soak, recovery, jobs, authentication,
mixed API, and explicit two-replica traffic. These are local engineering
measurements only. Production hardening still needs representative staging
traffic, scheduled soak tests, formal capacity review, resource limits, and
owned SLOs before any capacity claim is made.

## Backup And Disaster Recovery

Current state:

- `scripts/backup-modelops.ps1` creates timestamped local backups under
  `backups/`.
- `scripts/verify-backup.ps1` validates the manifest, file sizes, and SHA-256
  checksums.
- `scripts/restore-modelops.ps1` verifies checksums first and refuses real
  restore unless `-ConfirmRestore` is supplied.
- `scripts/restore-drill.ps1` restores into an isolated temporary Compose
  project and verifies MLflow, API liveness/readiness, the registered model,
  and the `champion` alias.
- Backups include PostgreSQL MLflow metadata, MinIO MLflow artifacts, audit
  logs, and batch prediction reports.
- Backups exclude `.env` files, API keys, passwords, and source code.
- The restore drill is local Docker recovery evidence, not production disaster
  recovery certification.

Required:

- Encrypt backup artifacts.
- Copy backups off-host.
- Schedule backups.
- Define backup retention.
- Preserve training configs, code version, and DVC metadata through Git and
  release artifacts.
- Test restore into a clean environment.
- Schedule restore drills in staging.
- Define recovery time objective and recovery point objective.
- Document ownership and escalation steps.

## Cost And Resource Management

Recommended:

- Set CPU and memory requests/limits in the deployment target.
- Track storage growth for model artifacts, reports, logs, metrics, and
  uploaded files.
- Define retention policies.
- Add dashboards for resource utilization.
- Review whether self-hosted MLflow, MinIO, and PostgreSQL are worth operating
  for the target use case.

## Operational Runbooks

Create runbooks for:

- Deploying a new model version.
- Promoting and rolling back a model alias.
- Investigating high prediction error rate.
- Investigating high latency.
- Handling failed batch CSV uploads.
- Restoring MLflow metadata and artifacts.
- Rotating secrets.
- Responding to drift alerts.
- Recovering from database or object storage outage.

## Suggested Staged Roadmap

### 1. Local Hardening

- Add request limits, file upload limits, and stricter CORS.
- Add structured request IDs and improved audit logs.
- Add image and dependency scanning in CI.
- Add load-test scripts for local Compose.
- Expand docs for rollback and incident response.

### 2. Secure Staging Deployment

- Choose a deployment target.
- Replace demo credentials with environment-managed secrets.
- Add TLS termination and restricted administrative access.
- Deploy PostgreSQL and object storage with persistent backup.
- Run integration, smoke, and load tests against staging.

### 3. Production Deployment

- Add authenticated API access.
- Add production monitoring, alerting, and on-call routing.
- Add formal model promotion and rollback workflow.
- Add backup and restore validation.
- Add deployment approvals and release notes.

### 4. Operational Maturity

- Add SLO reporting and error budget tracking.
- Automate rollback where safe.
- Add scheduled drift and data-quality jobs.
- Add cost dashboards and retention automation.
- Periodically rehearse incident, rollback, and disaster recovery runbooks.


### Serving Contract Hardening

The current `/v1` product API now routes prediction request conversion and response serialization through a serving-contract boundary. This is production-style separation, not a complete multi-workload platform. Future hardening should add contract-version compatibility tests, generated consumer examples per contract, explicit deprecation policy for schema changes, and adapter/contract matrix validation in CI before adding additional workloads.
### Monitoring Contract Hardening

The current task-monitoring boundary supports only the tabular breast-cancer workload. Future hardening should add CI matrix tests for each workload monitoring contract, scheduled drift jobs, reviewed task-specific quality metrics, alert routing for drift and data-quality regressions, and contract-version migration guidance before additional workloads are added.

### Background Job Hardening

The repository includes a single-node SQLite-backed job framework with bounded
workers and cooperative cancellation. Phase 77 adds a PostgreSQL/MinIO mode for
a small number of replicas: atomic claims, leases, heartbeats, revision checks,
scoped promotion locks, shared bounded artifacts, and explicit recovery rules.
This is not a distributed queue, exactly-once guarantee, or high-availability
deployment. Production deployment would still require a managed state service,
durable queue semantics or an approved worker platform, idempotency keys,
dead-letter policy, queue SLOs, centralized metrics, and a tested operational
capacity model.

### Distributed State Hardening

Current state:

- SQLite remains the documented default for local single-instance operation.
- PostgreSQL schema creation is idempotent and versioned, with no automatic
  destructive migrations.
- Job claims use deterministic ordering and PostgreSQL row locks; leases and
  heartbeats prevent indefinite `running` records after worker loss.
- Only explicitly idempotent handlers may be retried after lease expiry.
- Promotion locks are scoped by model and alias rather than global.
- Shared job artifacts use MinIO object keys and checksums in PostgreSQL mode.
- A Compose override and validator exercise two local API replicas without
  mutating the real champion alias.

Remaining requirements:

- Use managed PostgreSQL and object storage with encryption, backups, point-in-
  time recovery, connection policy, and operational ownership.
- Add migration compatibility tests, schema rollback procedures, and a formal
  state/data retention policy.
- Aggregate metrics across replicas and alert on lease expiry, ownership loss,
  queue depth, stale workers, and promotion lock contention.
- Prove capacity, failover, and recovery under controlled staging load before
  claiming any availability target.

### Phase 81 Single-VM Staging Package

The repository now contains a concrete Compose/Nginx/systemd staging package
under `deploy/staging/`. It adds non-root image construction, persistent host
paths, internal-only service networking, generated 0600 secrets, UFW guardrails,
pre-deployment backups, release metadata, verification, rollback, diagnostics,
and a manual deployment workflow. This is still a production-style local
control-plane package, not a verified cloud or production deployment. A real
staging rollout still requires an owned VM, DNS, TLS certificates, secret
delivery, firewall review, off-host backups, and an operator-approved change.

### Phase 82 Secrets And Infrastructure Hardening

The staging package now uses file-backed secrets, explicit source conflict
validation, restrictive secret-file permissions, PostgreSQL role separation,
MinIO least-privilege policies, four Compose networks, capability drops,
no-new-privileges, bounded PIDs, a non-root digest-pinned API image, and
diagnostics redaction. CI adds staging configuration checks, Trivy configuration
and image evidence, and API/MLflow SBOM artifacts. Optional Cosign verification
and `age` encrypted backups are structural capabilities that require an
operator-managed signing identity and encryption key.

This remains a production-style local ModelOps control plane with a staging
blueprint, not an independently audited or certified production security
environment. Remaining work includes managed secret delivery, key rotation
with verified credential overlap, signed provenance/attestations, immutable
off-host backups, centralized tamper-evident logs, host/VM hardening, external
TLS validation, and a formal vulnerability exception process.
## SLOs And Centralized Observability

Phase 79 adds configurable SLI/SLO definitions, explicit error-budget
calculations, burn-rate rules, a protected read-only reliability API, local
Alertmanager routing, provisioned Grafana dashboards, and Loki/Promtail
centralized logs. These are engineering objectives for local/staging use, not
independently verified production guarantees. Production work still needs
durable Prometheus/Loki retention, alert ownership and paging, independent SLO
measurement, log access controls, and trace export if distributed tracing is
required.

## Deployment Rollback Controls

The platform provides planned, auditable rollback of application images and versioned deployment configuration with release history, fingerprints, compatibility gates, verified-backup requirements, maintenance mode, distributed locking, checkpoints, and post-rollback verification. It does not automatically reverse destructive database or host infrastructure changes. Production hardening still requires signed release metadata, immutable off-host backups, staged rollback rehearsals, and infrastructure-as-code for host-level changes.

## Kubernetes Readiness Decision

Phase 84 evaluated Kubernetes against the current traffic, availability,
storage, staffing, observability, security, recovery, and deployment evidence.
The result is `KUBERNETES_DEFERRED`: the single-VM Compose package remains the
recommended deployment for this low-volume production-style local control plane.
The application contains no Kubernetes-specific runtime logic.

Kubernetes should be reconsidered only after measured requirements establish a
need for more than one host, independent API/worker scaling, automatic host
failure recovery, multiple controlled environments, stricter availability
targets, tenant isolation, or a managed cluster with an accountable operator.
See [kubernetes-readiness-assessment.md](kubernetes-readiness-assessment.md)
and [kubernetes-operational-cost.md](kubernetes-operational-cost.md).
