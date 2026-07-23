# API Consumer Guide

This guide covers the stable `/v1` API surface for local consumers of the
ModelOps Control Plane. The unversioned routes remain available for backward
compatibility, but new integrations should use `/v1`.

## Background Jobs

Long-running local reference work can be submitted through authenticated
`/v1/jobs` endpoints. Submit `deterministic_batch_inference`, poll its status,
then fetch the result. Jobs are single-node and bounded, not a distributed
queue. See [background jobs](background-jobs.md) for lifecycle and recovery.

## Base URL

Local Docker Compose default:

```text
http://localhost:8000
```

Interactive API docs are available at:

```text
http://localhost:8000/docs
```

## Authentication

The `/v1` API uses a simple header-based API key:

```text
X-API-Key: change-me-api-key
```

Local demo values from `.env.example`:

```text
MODELOPS_API_KEY=change-me-api-key
MODELOPS_ADMIN_API_KEY=change-me-admin-key
```

These are local demo credentials only. Replace them before using the API in any
shared environment.

For identity-backed deployments, set `MODELOPS_AUTH_MODE=hybrid` during
migration or `identity` after bootstrap. Identity credentials use
`mops_<credential_id>_<secret>` and are created once by
`scripts/bootstrap_identity.py`; the secret is not returned by later principal
reads. See [identity and authorization](identity-and-authorization.md) for
roles, permissions, scopes, job ownership, and credential rotation/revocation.

## Endpoint Access

Public endpoints do not require an API key:

- `GET /v1/health`
- `GET /v1/health/live`
- `GET /v1/health/ready`
- `GET /v1/metadata`

Protected endpoints require `MODELOPS_API_KEY` or the admin key:

- `GET /v1/models/info`
- `GET /v1/models/current`
- `GET /v1/models/versions`
- `GET /v1/models/aliases`
- `POST /v1/predictions`
- `POST /v1/predictions/batch`
- `POST /v1/predictions/batch/file`
- `GET /v1/predictions/batch/history`
- `GET /v1/predictions/batch/history/{batch_id}`
- `GET /v1/monitoring/predictions/summary`
- `GET /v1/monitoring/drift/report`

Admin endpoints require the corresponding identity permission or, in legacy
mode, `MODELOPS_ADMIN_API_KEY`:

- `POST /v1/models/reload`
- `POST /v1/models/rollback`
- `POST /v1/models/promote/staging`
- `POST /v1/models/promote/champion`
- `GET /v1/audit/events`

Identity administration routes are under `/v1/admin/` and require explicit
identity or role administration permissions. They never return secret hashes;
the plaintext API key is returned only by credential creation.

Prometheus metrics remain unversioned at `/metrics/` and are not part of the
product API auth surface.

## Rate And Payload Limits

The secured `/v1` API has basic local abuse-protection defaults:

| Setting | Default | Purpose |
| --- | ---: | --- |
| `MODELOPS_RATE_LIMIT_ENABLED` | `true` | Enables in-process per-key rate limiting. |
| `MODELOPS_RATE_LIMIT_REQUESTS` | `60` | Requests allowed per API key in one window. |
| `MODELOPS_RATE_LIMIT_WINDOW_SECONDS` | `60` | Sliding window size in seconds. |
| `MODELOPS_MAX_BATCH_ROWS` | `1000` | Maximum records accepted by JSON or CSV batch prediction. |
| `MODELOPS_MAX_CSV_UPLOAD_BYTES` | `1048576` | Maximum CSV upload size. |
| `MODELOPS_MAX_JSON_BODY_BYTES` | `1048576` | Maximum `/v1` JSON request body size, enforced from the declared or streamed body size. |
| `MODELOPS_REQUEST_TIMEOUT_SECONDS` | `30` | Maximum application request execution time before HTTP `504`. |
| `MODELOPS_DRIFT_PSI_THRESHOLD_LOW` | `0.1` | PSI threshold where medium drift begins. |
| `MODELOPS_DRIFT_PSI_THRESHOLD_HIGH` | `0.25` | PSI threshold where high drift begins. |
| `MODELOPS_DRIFT_KS_P_VALUE_THRESHOLD` | `0.05` | KS p-value threshold for possible distribution shift. |
| `MODELOPS_DRIFT_MIN_RECORDS` | `20` | Minimum inference records before the report makes a drift conclusion. |

Rate-limited requests return HTTP `429` with `RATE_LIMIT_EXCEEDED`. Oversized
payloads return HTTP `413` with either `PAYLOAD_TOO_LARGE` or
`BATCH_SIZE_EXCEEDED`. Requests that exceed `MODELOPS_REQUEST_TIMEOUT_SECONDS`
return HTTP `504` with `REQUEST_TIMEOUT`.

The JSON byte limit applies even when a client omits `Content-Length` or uses
chunked transfer encoding. CSV uploads retain their separate upload-size and
row-count validation.

The timeout guard excludes lightweight operational endpoints: `/health`,
`/v1/health`, `/v1/health/live`, `/v1/health/ready`, `/metrics/`, `/docs`, and
`/openapi.json`. A timeout cancels the HTTP response path, but synchronous model
or filesystem work may continue briefly while the server unwinds the request.

These production-safety settings are validated at API startup. Invalid values
such as zero limits, `MODELOPS_DRIFT_PSI_THRESHOLD_HIGH` less than or equal to
the low threshold, or an empty audit log path with audit logging enabled cause
startup to fail instead of silently running with broken controls.

The limiter is intentionally simple and local: counters are stored in the API
process memory, reset on process restart, and are not shared across multiple API
replicas.

## Common Workflows

Start the local stack:

```powershell
docker compose up -d api prometheus grafana
```

Set local request headers in PowerShell:

```powershell
$headers = @{ "X-API-Key" = "change-me-api-key" }
$adminHeaders = @{ "X-API-Key" = "change-me-admin-key" }
```

Check health and metadata:

```powershell
Invoke-RestMethod http://localhost:8000/v1/health
Invoke-RestMethod http://localhost:8000/v1/health/live
Invoke-RestMethod http://localhost:8000/v1/health/ready
Invoke-RestMethod http://localhost:8000/v1/metadata
```

`/v1/health/live` is a process liveness check. `/v1/health/ready` verifies the
champion model-serving path can load and returns `MODEL_NOT_READY` with HTTP
`503` until model-backed requests are ready.

Inspect the currently loaded model:

```powershell
Invoke-RestMethod `
  -Uri http://localhost:8000/v1/models/current `
  -Headers $headers
```

List MLflow model versions:

```powershell
Invoke-RestMethod `
  -Uri http://localhost:8000/v1/models/versions `
  -Headers $headers
```

List current MLflow alias targets:

```powershell
Invoke-RestMethod `
  -Uri http://localhost:8000/v1/models/aliases `
  -Headers $headers
```

Run a single prediction:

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

Run batch prediction:

```powershell
$batchPayload = @{
  records = @(
    $payload | ConvertFrom-Json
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

Upload a CSV batch:

```powershell
Invoke-RestMethod `
  -Uri http://localhost:8000/v1/predictions/batch/file `
  -Method Post `
  -Headers $headers `
  -Form @{ file = Get-Item .\path\to\batch.csv }
```

Read the statistical drift report:

```powershell
Invoke-RestMethod `
  -Uri http://localhost:8000/v1/monitoring/drift/report `
  -Headers $headers
```

The report includes PSI, optional KS statistic/p-value, relative mean
difference, severity, thresholds, top drifted features, reference data path, and
inference record count. If there are fewer than `MODELOPS_DRIFT_MIN_RECORDS`
records, it returns `insufficient_data=true`.

Reload the model after registry changes:

```powershell
Invoke-RestMethod `
  -Uri http://localhost:8000/v1/models/reload `
  -Method Post `
  -Headers $adminHeaders
```

Rollback the `champion` alias to a previous model version:

```powershell
$rollbackPayload = @{
  target_version = "1"
  reason = "Restore previous champion after validation."
  reload_after_rollback = $true
} | ConvertTo-Json

Invoke-RestMethod `
  -Uri http://localhost:8000/v1/models/rollback `
  -Method Post `
  -ContentType "application/json" `
  -Headers $adminHeaders `
  -Body $rollbackPayload
```

Rollback mutates MLflow registry state. The demo script does not run rollback
unless `-RollbackVersion` is provided.

Promote a model version to `staging`, then promote `staging` to `champion`:

```powershell
$stagingPayload = @{
  target_version = "2"
  reason = "Validation passed."
  reload_after_promotion = $false
} | ConvertTo-Json

Invoke-RestMethod `
  -Uri http://localhost:8000/v1/models/promote/staging `
  -Method Post `
  -ContentType "application/json" `
  -Headers $adminHeaders `
  -Body $stagingPayload

$championPayload = @{
  reason = "Promote staging to champion after validation."
  reload_after_promotion = $true
} | ConvertTo-Json

Invoke-RestMethod `
  -Uri http://localhost:8000/v1/models/promote/champion `
  -Method Post `
  -ContentType "application/json" `
  -Headers $adminHeaders `
  -Body $championPayload
```

Promotion mutates MLflow registry aliases. Staging promotion does not reload the
serving model. Champion promotion reloads only when
`reload_after_promotion=true`.

## Python Client Example

The lightweight example client uses only the Python standard library:

```powershell
$env:BASE_URL = "http://localhost:8000"
$env:API_KEY = "change-me-api-key"
python examples/api_client.py
```

It demonstrates:

- `health()`
- `metadata()`
- `current_model()`
- `list_model_versions()`
- `predict()`
- `batch_predict()`

## Static API Artifacts

- OpenAPI schema: [docs/api/openapi.json](api/openapi.json)
- Postman collection: [docs/api/postman_collection.json](api/postman_collection.json)
- Error reference: [docs/api-error-reference.md](api-error-reference.md)
- Statistical drift monitoring: [docs/statistical-drift-monitoring.md](statistical-drift-monitoring.md)

## Reliability And Observability

The protected reliability API exposes read-only SLO evaluations and error
budgets:

```powershell
Invoke-RestMethod `
  -Uri "http://localhost:8000/v1/reliability/slos" `
  -Headers $headers

Invoke-RestMethod `
  -Uri "http://localhost:8000/v1/reliability/error-budgets" `
  -Headers $headers
```

These responses report typed `healthy`, `at_risk`, `breached`, or
`insufficient_data` evaluations. They are local engineering signals, not an
SLA or production capacity certification. Prometheus, Grafana, Alertmanager,
and Loki are operator-facing observability surfaces in the Compose stack.

## Audit Events

Admins can read recent local audit events:

```powershell
Invoke-RestMethod `
  -Uri "http://localhost:8000/v1/audit/events?limit=50" `
  -Headers $adminHeaders
```

The endpoint returns recent JSONL audit events from
`reports/audit/audit-log.jsonl`. Raw API keys are not stored or returned.

Regenerate the OpenAPI schema after route or schema changes:

```powershell
python scripts/export-openapi.py
```

## Limitations

### Policy-controlled model promotion

Read the [automated promotion policy guide](automated-promotion-policies.md) for
the `/v1/models/{model_name}/promotion/*` routes. Evaluation requires a regular
API key and is a dry run. Execution requires the admin key, references one exact
decision, and returns a background job ID. Champion promotion may require a
separate manual approval. Legacy promotion routes remain for compatibility.

- This is local API-key authentication, not OAuth, OIDC, or enterprise identity
  management.
- No generated SDK package is published.
- Rate limiting is in-process only; no distributed quotas or billing are
  implemented.
- CSV upload expects the canonical 30 breast-cancer feature columns.
- Admin endpoints mutate local MLflow registry state and should be treated as
  operational actions.
- Audit logs are local JSONL files and are not tamper-evident or centralized.

### Deployment Rollback Administration

Deployment routes require the deployment permissions and are intended for
operators, not normal prediction consumers. Use `GET /v1/admin/deployments/releases`
to inspect immutable release evidence, then create a non-mutating plan with
`POST /v1/admin/deployments/rollback/plan`. Execution submits the existing
`deployment_rollback` job and requires an independent approver when separation
of duties is enabled. The API never performs destructive schema downgrades.

