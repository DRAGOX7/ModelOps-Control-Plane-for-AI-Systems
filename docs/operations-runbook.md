# Operations Runbook

This runbook is for local or simple staging operation of ModelOps Control Plane.
It assumes Docker Compose and PowerShell or a compatible shell are available.

The supported operational path remains Docker Compose on one host. Kubernetes
was evaluated and deferred in Phase 84; this runbook does not assume a cluster,
`kubectl`, or Kubernetes-specific recovery behavior. See the
[Kubernetes readiness assessment](kubernetes-readiness-assessment.md) before
proposing a new deployment target.

## Background Jobs

Submit and inspect the deterministic reference job with the regular API key:

```powershell
$headers = @{ "X-API-Key" = "change-me-api-key" }
$body = @{ job_type = "deterministic_batch_inference"; payload = @{ records = @(@{ x = 1.0 }) } } | ConvertTo-Json
Invoke-RestMethod http://localhost:8000/v1/jobs -Method Post -Headers $headers -Body $body -ContentType "application/json"
Invoke-RestMethod http://localhost:8000/v1/jobs -Headers $headers
```

Poll the returned job ID, fetch `/result`, or request `/cancel`. Running jobs
interrupted by restart are marked `WORKER_RESTART_INTERRUPTED`; queued jobs
whose payload is not retained are marked `WORKER_RESTART_PAYLOAD_UNAVAILABLE`.

## Start Stack

```powershell
docker compose up -d api prometheus grafana
docker compose ps
```

The API validates production-safety settings at startup. If the API exits
immediately, check `docker compose logs api` for invalid `MODELOPS_*` values
such as zero rate limits, zero payload limits, a zero request timeout, invalid
drift thresholds, blank configured API keys, or an empty audit log path while
audit logging is enabled.

## Identity Bootstrap And Rotation

Use `hybrid` mode while migrating the local demo key to identity credentials.
The legacy administrator key is accepted only as a bootstrap bridge; do not
print it or commit it. The bootstrap utility prints a credential only when
explicitly requested:

```powershell
$env:MODELOPS_AUTH_MODE = "hybrid"
python scripts/bootstrap_identity.py --principal-name "ModelOps Admin" --output-key-once
python scripts/bootstrap_identity.py --list
python scripts/bootstrap_identity.py --rotate <credential-id> --output-key-once
python scripts/bootstrap_identity.py --revoke <credential-id>
```

After verifying the administrator credential, use `MODELOPS_AUTH_MODE=identity`
and restart the API. Readiness fails closed in identity mode until an enabled
administrator exists. Run `python scripts/validate_identity_access.py` against
the hybrid PostgreSQL replica rehearsal to verify ownership, revocation,
role-removal visibility, separation of duties, and secret redaction.

## Stop Stack

```powershell
docker compose stop api
docker compose down
```

The API service has a `30s` Docker `stop_grace_period`, and Uvicorn is configured
with a matching graceful shutdown timeout. This gives in-flight cleanup, audit
writes, batch report writes, and model lifecycle operations a bounded window to
finish when the API container receives a normal stop signal.

Use `docker compose down -v` only when intentionally deleting local volumes.

## Check Logs

```powershell
docker compose logs api
docker compose logs mlflow
docker compose logs postgres
docker compose logs minio
docker compose logs prometheus
docker compose logs grafana
docker compose logs alertmanager loki promtail
```

## Check Health

```powershell
docker compose ps
Invoke-RestMethod http://localhost:8000/v1/health
Invoke-RestMethod http://localhost:8000/v1/health/live
Invoke-RestMethod http://localhost:8000/v1/health/ready
Invoke-RestMethod http://localhost:8000/v1/metadata
```

`docker compose ps` should show the `modelops-api` container as healthy after
startup. `/v1/health/live` confirms the FastAPI process is alive.
`/v1/health/ready` confirms the champion model-serving path can load. The API
Compose healthcheck uses readiness so traffic and k6 smoke checks wait for
model-backed requests, not only the web process.

## Run Demo Smoke Test

```powershell
powershell -ExecutionPolicy Bypass -File scripts/demo.ps1
```

The demo does not retrain or roll back by default.

## Run Operational Smoke Check

Use this when the stack is already running and you want a quick PASS/FAIL view
without starting or stopping services:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/smoke-check.ps1
```

The smoke check verifies Docker availability, required Compose services,
container health, `/v1/health/live`, `/v1/health/ready`, MLflow registry state,
the `champion` alias, one authenticated prediction, Prometheus, Grafana, and
the admin audit endpoint. Add `-JsonOutput` for machine-readable output or
`-SkipPrediction` when you do not want to call the prediction route.

A request that exceeds `MODELOPS_REQUEST_TIMEOUT_SECONDS` returns HTTP `504`
with `REQUEST_TIMEOUT`. Check API logs for the method, route, configured timeout,
and request ID when one was supplied. API keys and request bodies are not logged
by the timeout handler.

## Validate Generated Template Runtimes

Run the supported generated workload smoke tests without starting the main
Docker Compose stack:

```powershell
python scripts/validate-generated-runtime.py --workload tabular
python scripts/validate-generated-runtime.py --workload image
```

Each command generates an isolated temporary project, starts Uvicorn, exercises
the serving path, and removes it by default. Use `--keep-output` only for
failure investigation. See [generated-runtime-ci.md](generated-runtime-ci.md).

## Run k6 Smoke Test

```powershell
powershell -ExecutionPolicy Bypass -File scripts/load-test.ps1 -Mode smoke
```

## Run Performance Scenarios

Use the bounded runner for reproducible local evidence. Example commands:

    python scripts/run_performance_suite.py --scenario smoke --duration 10s --rate 1 --max-vus 2
    python scripts/run_performance_suite.py --scenario baseline --duration 1m --rate 3 --max-vus 20
    python scripts/run_performance_suite.py --scenario load --duration 1m --rate 10 --max-vus 50

Reports are written under reports/performance. Stress, spike, soak, recovery,
jobs, authentication, and multi-replica runs require deliberate bounds and
review. The runner never uses docker compose down -v; use --keep-stack only for
debugging. For multi-replica evidence, state that the harness, not a load
balancer, split the traffic.

## Check MLflow

Open:

```text
http://localhost:5000
```

Confirm the registered model `baseline-classifier` and expected aliases.

## Check Prometheus And Grafana

Open:

```text
http://localhost:9090
http://localhost:3000
```

Confirm Prometheus can scrape the API target and Grafana shows the ModelOps
dashboard.

## Single-VM Staging Package

The Phase 81 package is under `deploy/staging/`. On an Ubuntu/Debian VM, use
the dry-run host checks and generated 0600 environment file before deployment:

```bash
deploy/staging/scripts/bootstrap-host.sh --dry-run
deploy/staging/scripts/generate-secrets.sh --output=/opt/modelops/staging/.env.staging
deploy/staging/scripts/deploy.sh --env-file=/opt/modelops/staging/.env.staging --dry-run
deploy/staging/scripts/verify.sh --env-file=/opt/modelops/staging/.env.staging --base-url=https://staging.example.com
```

The deployment script creates a backup when an existing stack is detected,
does not delete volumes, and records redacted release metadata. Use the Bash
backup, restore-check, rollback, and diagnostics scripts in the package for
staging operations. This is a single-VM blueprint; remote execution remains
pending in this repository.

## SLO And Observability Validation

```powershell
docker compose up -d
python scripts/validate_observability.py
Invoke-RestMethod http://localhost:9093/api/v1/status
Invoke-RestMethod http://localhost:3000/api/health
Invoke-RestMethod http://localhost:3100/ready
```

Review `docs/slos-and-observability.md` before interpreting an alert. The SLO
routes are read-only and return typed `insufficient_data` evaluations when local
traffic or retention is not sufficient. Synthetic validation uses invalid
authentication requests only; it never changes model aliases or identity state.

## Reload Model

```powershell
$adminHeaders = @{ "X-API-Key" = "change-me-admin-key" }

Invoke-RestMethod `
  -Uri http://localhost:8000/v1/models/reload `
  -Method Post `
  -Headers $adminHeaders
```

## Roll Back Model

```powershell
$rollbackPayload = @{
  target_version = "1"
  reason = "Operational rollback after validation."
  reload_after_rollback = $true
} | ConvertTo-Json

Invoke-RestMethod `
  -Uri http://localhost:8000/v1/models/rollback `
  -Method Post `
  -ContentType "application/json" `
  -Headers $adminHeaders `
  -Body $rollbackPayload
```

## Promote Staging To Champion

```powershell
$promotionPayload = @{
  reason = "Promote staging after smoke validation."
  reload_after_promotion = $true
} | ConvertTo-Json

Invoke-RestMethod `
  -Uri http://localhost:8000/v1/models/promote/champion `
  -Method Post `
  -ContentType "application/json" `
  -Headers $adminHeaders `
  -Body $promotionPayload
```

## Inspect Audit Logs

```powershell
Invoke-RestMethod `
  -Uri "http://localhost:8000/v1/audit/events?limit=50" `
  -Headers $adminHeaders
```

Local file path:

```text
reports/audit/audit-log.jsonl
reports/audit/audit-log.jsonl.1
reports/audit/audit-log.jsonl.2
```

The current log rotates by size. `.1` is the newest rotated file, and older
files shift upward until `MODELOPS_AUDIT_LOG_BACKUP_COUNT` is reached. Change
`MODELOPS_AUDIT_LOG_MAX_BYTES` and `MODELOPS_AUDIT_LOG_BACKUP_COUNT` in the
environment to adjust local retention.

## Backup Volumes

Use the local backup script for PostgreSQL MLflow metadata, MinIO MLflow
artifacts, audit logs, and batch prediction reports:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/backup-modelops.ps1 -DryRun
powershell -ExecutionPolicy Bypass -File scripts/backup-modelops.ps1
```

Verify the generated backup before relying on it:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/verify-backup.ps1 `
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ
```

Backups are written under `backups/`, which is ignored by Git. They include a
`manifest.json` file with sizes and SHA-256 checksums. They do not include
`.env`, API keys, passwords, source code, or virtual environments.

For staging, stop write-heavy activity before taking simple filesystem backups.
For production, use encrypted off-host backups plus database-native and
object-storage-native backup tooling.

## Restore Notes

Preview restore operations first:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/restore-modelops.ps1 `
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ `
  -DryRun
```

Real restore is refused unless `-ConfirmRestore` is supplied:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/restore-modelops.ps1 `
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ `
  -ConfirmRestore
```

After restore:

1. Run `/v1/health/ready`.
2. Confirm `/v1/models/current` returns the expected MLflow champion model.
3. Run a prediction
   smoke test.

## Isolated Restore Drill

Run a restore drill before trusting a backup for recovery:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/restore-drill.ps1 `
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ
```

The drill uses a temporary Compose project named
`modelops-restore-drill-<timestamp>` and isolated volumes. It restores
PostgreSQL metadata, MinIO MLflow artifacts, audit logs, and batch reports into
temporary resources, verifies MLflow, `/v1/health/live`, `/v1/health/ready`,
`baseline-classifier`, and the `champion` alias, then removes temporary
containers, networks, volumes, and files.

Use `-KeepEnvironment` only when debugging a failed drill. Clean it up afterward
with the command printed by the script.

## Incident Checklist

## Secrets And Infrastructure Checks

Before a staging start or rotation:

```bash
deploy/staging/scripts/validate-secrets.sh --secret-dir=/opt/modelops/secrets
python scripts/validate_infrastructure_security.py
deploy/staging/scripts/verify-image.sh --image="$MODELOPS_API_IMAGE"
```

Rotate with an explicit operator action. The script backs up a running stack,
writes 0600 files atomically, and prints no values:

```bash
deploy/staging/scripts/rotate-secrets.sh \
  --env-file=/opt/modelops/staging/.env.staging \
  --secret-dir=/opt/modelops/secrets
```

Inspect the archive contents before sharing diagnostics. The diagnostics script
explicitly excludes secret directories, environment files, key material, and
redacts API authorization headers. Treat Docker socket access and the staging
deployment account as high-trust operations.

### Distributed State Rehearsal

For the optional PostgreSQL/MinIO multi-replica mode, verify that each replica
has a stable unique `MODELOPS_INSTANCE_ID`, that the state schema is initialized,
and that both replicas use the same `MODELOPS_STATE_DATABASE_URL` and artifact
bucket. Run the isolated validator without mutating model aliases:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/validate-multi-replica.ps1
```

Inspect lease recovery, ownership conflicts, and coordination errors in
`/metrics/`. Keep the default SQLite mode for the normal one-process local demo.

## Policy Promotion Workflow

1. Evaluate a safe candidate with the regular API key.
2. Inspect the immutable decision and rule results.
3. Execute an approved staging transition with the admin API key.
4. For champion, obtain separate manual approval and include it in execution.
5. Poll the returned `model_promotion` job and inspect its result.
6. If the decision is stale, evaluate again instead of retrying the old ID.

Promotion execution preserves the previous champion when possible and emits
`PROMOTION_*` audit events. It is local single-node coordination, not an
organizational approval workflow.

1. Confirm API health.
2. Check API, MLflow, PostgreSQL, and MinIO logs.
3. Check Prometheus target health.
4. Confirm current model alias and model URI.
5. Run a single authenticated prediction.
6. Inspect recent audit events.
7. If model behavior is bad, roll back `champion`.
8. If infrastructure is bad, restore the last known-good stack or volume
   backup.
9. Record timeline, commands run, and follow-up fixes.

## Deployment Rollback

1. Confirm the target release, image digest, compatibility assessment, and verified backup.
2. Create a dry-run plan with `deploy/staging/scripts/plan-rollback.sh`.
3. Obtain an independent deployment approval when separation of duties is enabled.
4. Execute through the protected rollback workflow or `POST /v1/admin/deployments/rollback/execute`.
5. Watch rollback checkpoints, liveness, readiness, smoke checks, Prometheus, Grafana, and audit events.
6. Do not run down migrations. Use the separate restore procedure if schema recovery is required.

Rollback maintenance mode blocks mutable `/v1` operations while leaving health and read-only status checks available.

