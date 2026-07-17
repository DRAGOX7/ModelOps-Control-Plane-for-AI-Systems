# Operational Smoke Check

`scripts/smoke-check.ps1` is a safe read-oriented health check for the main
local ModelOps stack. It verifies Docker, Compose service state, API readiness,
MLflow registry state, serving, monitoring, and audit access from one command.

The script does not start or stop Docker services. Start the stack first:

```powershell
docker compose up -d api prometheus grafana
```

Run the smoke check:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/smoke-check.ps1
```

## Parameters

```powershell
powershell -ExecutionPolicy Bypass -File scripts/smoke-check.ps1 `
  -BaseUrl http://localhost:8000 `
  -ApiKey change-me-api-key `
  -AdminApiKey change-me-admin-key `
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ `
  -JsonOutput `
  -SkipPrediction
```

- `-BaseUrl`: FastAPI base URL. Default: `http://localhost:8000`.
- `-ApiKey`: regular `/v1` API key. Default: local demo key.
- `-AdminApiKey`: admin `/v1` API key. Default: local demo admin key.
- `-BackupPath`: optional backup folder to verify with `manifest.json`.
- `-JsonOutput`: emits machine-readable JSON instead of text.
- `-SkipPrediction`: skips the authenticated prediction request.

API keys are never printed. Known key values are redacted from failure messages.

Before recording the required results, the script uses a bounded startup barrier
with a 150-second maximum wait. The barrier checks API liveness, API readiness,
API container health, MLflow, Prometheus, and Grafana. Each HTTP request uses a
15-second attempt timeout and at most four attempts with bounded exponential
backoff. Only connection/startup errors, timeouts, and HTTP 502/503/504 are
retryable. Authentication, authorization, schema, prediction, and model-state
failures are reported immediately.

## Checks

The script prints `PASS` or `FAIL` for:

- Docker daemon availability.
- Required Compose services running.
- API container health.
- `GET /v1/health/live`.
- `GET /v1/health/ready`.
- MLflow reachability.
- `baseline-classifier` model version listing.
- `champion` alias resolution.
- One authenticated `POST /v1/predictions`, unless `-SkipPrediction` is used.
- Prometheus reachability.
- Grafana reachability.
- Admin-protected audit endpoint reachability.
- Optional backup manifest and checksum verification when `-BackupPath` is set.

Exit code is `0` only when all required checks pass. Any failed check returns a
non-zero exit code.

The normal run reports exactly 12 required checks. The optional backup manifest
verification is an additional check only when `-BackupPath` is supplied; it does
not replace any required check.

## CI And Operations Use

Human-readable output:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/smoke-check.ps1
```

JSON output:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/smoke-check.ps1 -JsonOutput
```

Prediction-free check:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/smoke-check.ps1 -SkipPrediction
```

Backup-aware check:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/smoke-check.ps1 `
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ
```

## Limitations

- It checks the currently running local stack only.
- It does not start, stop, or repair services.
- The default prediction check exercises the real serving route and may produce
  normal prediction telemetry.
- It does not replace k6 load tests, restore drills, security scans, or
  production monitoring.
- It assumes local default service URLs for MLflow, Prometheus, and Grafana.
