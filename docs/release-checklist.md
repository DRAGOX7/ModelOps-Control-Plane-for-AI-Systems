# Release Checklist

Use this checklist before tagging a public release.

- Review [LLM/RAG contract design](llm-rag-contract-design.md) and the
  [deterministic RAG reference](deterministic-rag-reference.md); confirm the
  fixture is described as offline and deterministic, not as a production LLM.

## v0.3.0 Checklist

- [ ] Evaluate a safe candidate without alias mutation.
- [ ] Verify approved staging execution and `model_promotion` job result.
- [ ] Verify champion manual approval and stale-decision rejection.
- [ ] Verify rollback-aware failure evidence and `PROMOTION_*` audit events.
- [ ] Verify bounded promotion metrics and no secret/path leakage.

- Verify [background jobs](background-jobs.md) remain documented as bounded
  single-node workers, not a distributed queue.
- If validating multi-replica mode, run the PostgreSQL/MinIO coordination
  rehearsal with `scripts/validate-multi-replica.ps1` and record the unique
  instance IDs and cleanup result.
- Confirm SQLite remains the default local backend and PostgreSQL state schema
  initialization is idempotent before documenting a multi-replica rehearsal.

- Confirm `pyproject.toml`, FastAPI metadata, and OpenAPI metadata are set to
  `0.3.0`.
- Review [docs/releases/v0.3.0.md](releases/v0.3.0.md) for accurate release
  summary, operational impact, security impact, recovery evidence, limitations,
  upgrade notes, and verification commands.
- Export the current OpenAPI schema:

```powershell
python scripts/export-openapi.py
```

- Verify JSON artifacts parse and OpenAPI still exposes liveness/readiness and
  existing `/v1` routes:

```powershell
Get-Content docs/api/openapi.json -Raw | ConvertFrom-Json | Out-Null
Get-Content docs/api/postman_collection.json -Raw | ConvertFrom-Json | Out-Null
```

- Run quality gates:

```powershell
ruff check . --fix
ruff format .
pytest
mypy src tests
dvc dag
docker compose config
```

- Validate all supported generated Template v2 serving paths:

```powershell
python scripts/validate_generated_runtime.py --workload tabular
python scripts/validate_generated_runtime.py --workload image
python scripts/validate_generated_runtime.py --workload text
python scripts/validate_generated_runtime.py --workload rag
```

- Confirm the `generated-project-runtime` GitHub Actions matrix is green and
  [generated runtime CI](generated-runtime-ci.md) remains accurate.

- Verify generated projects render the workload-aware CI/CD workflow described
  in [generated-project-cicd](generated-project-cicd.md), including quality,
  security, Docker, and runtime jobs without dangling dependencies.

- For the optional DenseNet121 profile, verify export metadata, ONNX checker
  validation, checksum, label provenance, and explicit staging registration.
  Do not require or claim a real-weight export when network or export
  dependencies are unavailable.

- Run Bandit/security checks needed for this release:

```powershell
bandit -r src tests --skip B101
```

- Run Docker build, readiness, and operational smoke checks:

```powershell
docker compose build api
docker compose up -d api prometheus grafana
docker compose ps
powershell -ExecutionPolicy Bypass -File scripts/smoke-check.ps1
docker compose stop api
docker compose down
```

- Confirm `/v1/health/live` and `/v1/health/ready` both respond during runtime
  smoke testing.
- Confirm `REQUEST_TIMEOUT` is documented and `MODELOPS_REQUEST_TIMEOUT_SECONDS`
  validates at startup.
- Confirm the API container has a `30s` stop grace period and stops cleanly.
- Confirm audit rotation settings are documented and generated audit JSONL files
  remain ignored by Git.
- Confirm backup and restore docs are current:
  [docs/backup-and-restore.md](backup-and-restore.md) and
  [docs/restore-drill.md](restore-drill.md).
- Verify backup evidence if preparing an operational release rehearsal:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/backup-modelops.ps1 -DryRun
powershell -ExecutionPolicy Bypass -File scripts/verify-backup.ps1 `
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ
```

- Reference existing isolated restore-drill evidence if already documented. Do
  not run destructive restores during release packaging.
- Confirm no generated `backups/`, `security-reports/`, `sbom/`, or temporary
  restore-drill files are tracked.
- Confirm GitHub Actions is green after pushing.
- Confirm README links and Mermaid architecture source still render in GitHub
  preview.
- For Phase 78 identity verification, run the SQLite identity unit tests and the
  PostgreSQL hybrid runtime matrix. Confirm viewer job denial, owned-job access,
  cross-principal denial, reviewer/approver separation, credential rotation and
  revocation, role-removal visibility across replicas, disabled-principal
  rejection, final-administrator protection, and absence of plaintext keys in
  audit/API logs.

Tag command:

```powershell
git tag -a v0.3.0 -m "Release ModelOps Control Plane v0.3.0"
git push origin v0.3.0
```

## Phase 81 Staging Package Checks

- [ ] Validate `deploy/staging/docker-compose.staging.yml` with a generated
  non-secret env file; do not use `docker compose down -v`.
- [ ] Run `bash -n deploy/staging/scripts/*.sh` and the host bootstrap/firewall
  scripts in dry-run mode.
- [ ] Confirm the staging image is non-root, the API image tag is immutable, and
  the Nginx package keeps `/metrics` private.
- [ ] Review the deployment manifest schema, release metadata, backup manifest,
  and diagnostics redaction behavior.
- [ ] Run the manual deployment workflow only against an approved staging VM;
  remote deployment is not claimed by this repository until that evidence exists.

## v0.2.0 Checklist

- Confirm `pyproject.toml` and FastAPI OpenAPI metadata are set to `0.2.0`.
- Confirm README links for API docs, screenshots, template validation,
  reliability limits, security scanning, and production hardening work.
- Confirm portfolio docs are linked and current:
  - `docs/portfolio-case-study.md`
  - `docs/interview-walkthrough.md`
  - `docs/architecture-diagram.md`
  - `docs/screenshot-checklist.md`
- Export the current OpenAPI schema:

```powershell
python scripts/export-openapi.py
```

- Verify JSON artifacts parse:

```powershell
Get-Content docs/api/openapi.json -Raw | ConvertFrom-Json | Out-Null
Get-Content docs/api/postman_collection.json -Raw | ConvertFrom-Json | Out-Null
```

- Run quality gates:

```powershell
ruff check . --fix
ruff format .
pytest
mypy src tests
dvc dag
docker compose config
```

- Run security scans:

```powershell
python -m pip install --upgrade "pip" "setuptools==83.0.0" "wheel>=0.46.2"
pip-audit
bandit -r src tests
gitleaks detect --source .
trivy fs .
trivy image modelops-api
```

- Generate local release/security artifacts when preparing a release bundle:

```powershell
mkdir security-reports
mkdir sbom
python scripts/run_pip_audit_gate.py `
  --output security-reports/pip-audit-report.json `
  --ignore-vuln CVE-2025-69872
bandit -r src tests --skip B101 --format json --output security-reports/bandit-report.json
trivy fs --format json --output security-reports/trivy-fs-report.json .
trivy image --format json --output security-reports/trivy-image-report.json modelops-api:latest
syft . -o spdx-json=sbom/syft-sbom.spdx.json
```

- Confirm CI uploads `security-and-sbom-artifacts` from the `security` job.
- Verify generated artifact folders remain ignored locally:
  `security-reports/` and `sbom/`.
- Review [docs/release-artifacts.md](release-artifacts.md).

- Run Docker Compose smoke and local demo checks:

```powershell
docker compose build api trainer mlflow
docker compose up -d api prometheus grafana
powershell -ExecutionPolicy Bypass -File scripts/smoke-check.ps1
powershell -ExecutionPolicy Bypass -File scripts/demo.ps1
powershell -ExecutionPolicy Bypass -File scripts/load-test.ps1 -Mode smoke
docker compose down
```

- In CI, run k6 smoke only after API health checks, training data preparation,
  trainer bootstrap, model reload, and a successful `/v1/health/ready`
  readiness check.
- Confirm request timeout settings are valid, `REQUEST_TIMEOUT` is documented,
  and `docker compose stop api` exits cleanly within the API `30s` stop grace
  period.
- Verify `docs/api/postman_collection.json` imports into Postman with
  `base_url`, `api_key`, and `admin_api_key` variables.
- Verify `examples/api_client.py` is linked from README and documented in
  `docs/api-consumer-guide.md`.
- Review [docs/staging-deployment.md](staging-deployment.md) and
  [docs/operations-runbook.md](operations-runbook.md).
- Review [docs/backup-and-restore.md](backup-and-restore.md).
- Run backup automation dry-run before release:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/backup-modelops.ps1 -DryRun
```

- If preparing an operational release rehearsal, create and verify a local
  backup:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/backup-modelops.ps1
powershell -ExecutionPolicy Bypass -File scripts/verify-backup.ps1 `
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ
powershell -ExecutionPolicy Bypass -File scripts/restore-modelops.ps1 `
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ `
  -DryRun
```

- Run an isolated restore drill when Docker is available:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/restore-drill.ps1 `
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ
```

- Confirm the restore drill removes temporary resources unless
  `-KeepEnvironment` was intentionally used.
- Confirm generated `backups/` output remains ignored by Git.
- Confirm `.env.staging.example` contains placeholders only and no real secrets.
- Render Mermaid diagrams in README and
  [docs/architecture-diagram.md](architecture-diagram.md) in GitHub preview.
- Review README for honest language:
  `production-style local ModelOps control plane`, not fully production-ready.
- Confirm final portfolio screenshots are captured or listed as pending in
  [docs/screenshot-checklist.md](screenshot-checklist.md).
- Confirm the release tag exists or is explicitly planned.
- Confirm the GitHub Actions workflow passes after pushing.

Tag command:

```powershell
git tag -a v0.2.0 -m "Release ModelOps Control Plane v0.2.0"
```

## Performance Evidence Checks

- [ ] Run the bounded smoke performance scenario and preserve summary.json.
- [ ] Run baseline, load, and spike evidence with explicit duration, rate, and VU bounds.
- [ ] Run multi-replica traffic only with the isolated Compose topology and record
  that the harness used round-robin distribution.
- [ ] Review p50/p95/p99, error/timeout rates, queue depth, resource peaks, and
  first-bottleneck evidence before any tuning.
- [ ] Keep stress and soak runs manual or scheduled; do not add them to pull-request CI.
- [ ] Confirm performance reports contain no API keys, credentials, production
  data, or machine-specific secrets.

## Scope

- Confirm the release still represents a production-style local MLOps system,
  not a fully production-deployed platform.
- Confirm no cloud deployment, Kubernetes, OAuth/JWT, autoscaling, TLS, or
  secret manager support is claimed as implemented.
- Confirm demo credentials remain documented as local-only values.

## v0.1.0 Validation

Run:

```powershell
ruff check .
ruff format --check .
pytest
mypy src tests
dvc dag
docker compose config
docker compose build api trainer mlflow
docker compose up -d api prometheus grafana
powershell -ExecutionPolicy Bypass -File scripts/demo.ps1
docker compose down
```

## Evidence

- Confirm every screenshot referenced from `README.md` exists under
  `docs/assets/`.
- Confirm `scripts/demo.ps1` reaches prediction, batch prediction, CSV upload,
  monitoring, drift, metrics, and service URL sections.
- Confirm the GitHub Actions workflow passes after pushing.

## Release Commands

```powershell
git status
git add .
git commit -m "Prepare ModelOps Control Plane v0.3.0 release"
git tag -a v0.3.0 -m "Release ModelOps Control Plane v0.3.0"
git push
git push origin v0.3.0
```

## v0.3.0 Observability Checks

- [ ] Validate Prometheus recording and alert rules with `promtool` where available.
- [ ] Start the full local Compose observability profile.
- [ ] Run `python scripts/validate_observability.py`.
- [ ] Confirm `/v1/reliability/slos` and `/v1/reliability/error-budgets` return typed data.
- [ ] Confirm Grafana provisions Prometheus and Loki data sources.
- [ ] Preserve evidence for readiness, alert evaluation, centralized log correlation, and secret redaction.

## Phase 82 Infrastructure Security Checks

- [ ] Copy `.env.staging.example` without adding secret values to the env file.
- [ ] Generate and validate `/opt/modelops/secrets` with 0700/0600 permissions.
- [ ] Run `python scripts/validate_infrastructure_security.py`.
- [ ] Verify staging Compose uses four networks, only the proxy publishes ports,
  and services receive only their required secret files.
- [ ] Review PostgreSQL role grants and MinIO policy JSON before deployment.
- [ ] Build the digest-pinned staging API image and record its digest.
- [ ] Run `verify-image.sh`; require Cosign verification when the staging policy
  enables it.
- [ ] Confirm CI blocks critical/high findings, uploads API/MLflow SBOMs, and
  retains security artifacts for a bounded period.
- [ ] Run an encrypted backup and `restore-check.sh` when `age` is available.
- [ ] Inspect diagnostics archive contents and confirm no secret/key paths are
  included.

## Phase 83 Deployment Rollback Checks

- [ ] Record release metadata with image digest, checksums, schema versions,
  OpenAPI metadata, backup reference, and verification result.
- [ ] Confirm release history pagination is deterministic and contains no secrets.
- [ ] Create a rollback plan and verify the plan fingerprint is current.
- [ ] Verify backup and image signature gates before execution.
- [ ] Confirm separation of duties and deployment permissions.
- [ ] Run the rollback job only through the existing job framework.
- [ ] Verify maintenance mode, checkpoints, health, smoke, metrics, and audit events.
- [ ] Confirm no down migration or volume deletion command is present.
- [ ] Exercise the local dry-run rollback rehearsal without deleting volumes.

## Phase 84 Kubernetes Evaluation Checks

- [ ] Review [docs/kubernetes-readiness-assessment.md](kubernetes-readiness-assessment.md).
- [ ] Confirm the decision is `KUBERNETES_DEFERRED` for the current release.
- [ ] Confirm Docker Compose remains the recommended single-host deployment.
- [ ] Confirm no Kubernetes manifests, cluster credentials, or real Secret
  objects were added without an approved implementation decision.
- [ ] Review [docs/kubernetes-operational-cost.md](kubernetes-operational-cost.md)
  and record any changed traffic, availability, staffing, or cost assumptions.
- [ ] Reopen Kubernetes adoption only after a documented trigger and measured
  capacity/availability evidence exist.
