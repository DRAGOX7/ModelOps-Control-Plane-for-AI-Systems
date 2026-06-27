# Model Promotion Workflow

ModelOps Control Plane supports a controlled MLflow alias promotion path:

```text
model version -> staging -> champion
```

The workflow is local and admin-protected. It updates MLflow registered model
aliases for the configured model, `baseline-classifier`, and does not change
model training or prediction behavior.

## Aliases

| Alias | Purpose |
| --- | --- |
| `staging` | Candidate model version selected for validation before serving. |
| `champion` | Serving alias loaded by the FastAPI inference process. |

`champion` is the configured `MODEL_ALIAS`. The API uses this alias when loading
the serving model from MLflow.

## Endpoints

List current alias targets:

```powershell
Invoke-RestMethod `
  -Uri http://localhost:8000/v1/models/aliases `
  -Headers @{ "X-API-Key" = "change-me-api-key" }
```

Promote an explicit model version to `staging`:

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
  -Headers @{ "X-API-Key" = "change-me-admin-key" } `
  -Body $stagingPayload
```

Promote the current `staging` alias to `champion`:

```powershell
$championPayload = @{
  reason = "Promote staging to champion after validation."
  reload_after_promotion = $true
} | ConvertTo-Json

Invoke-RestMethod `
  -Uri http://localhost:8000/v1/models/promote/champion `
  -Method Post `
  -ContentType "application/json" `
  -Headers @{ "X-API-Key" = "change-me-admin-key" } `
  -Body $championPayload
```

## Behavior

- `GET /v1/models/aliases` requires a regular API key or admin key.
- Promotion endpoints require the admin API key.
- Promotion requests require a non-empty `reason`.
- Staging promotion validates that `target_version` exists before setting the
  `staging` alias.
- Staging promotion does not reload the serving model.
- Champion promotion validates that the `staging` alias exists, points
  `champion` to that version, and reloads the serving model only when
  `reload_after_promotion=true`.
- Rollback remains separate: `/v1/models/rollback` points `champion` to a
  specific existing version for recovery.

## Audit Events

Promotion writes local JSONL audit events for requested, succeeded, and failed
operations:

- `MODEL_PROMOTE_STAGING_REQUESTED`
- `MODEL_PROMOTE_STAGING_SUCCEEDED`
- `MODEL_PROMOTE_STAGING_FAILED`
- `MODEL_PROMOTE_CHAMPION_REQUESTED`
- `MODEL_PROMOTE_CHAMPION_SUCCEEDED`
- `MODEL_PROMOTE_CHAMPION_FAILED`

Raw API keys are not stored in audit records.

## Local Limitations

This workflow is a local production-style prototype. Before using a similar
promotion flow in production, add an approval workflow, smoke validation after
alias changes, centralized audit logging, alerting, and role-based access
control around registry mutation.
