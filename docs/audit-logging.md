# Audit Logging

ModelOps Control Plane writes a local append-only JSONL audit log for important
control-plane and protected `/v1` API lifecycle events.

## Configuration

Default local settings:

```text
MODELOPS_AUDIT_LOG_ENABLED=true
MODELOPS_AUDIT_LOG_PATH=reports/audit/audit-log.jsonl
```

The log directory is created automatically. Generated JSONL audit files are not
intended to be committed.

## What Is Logged

Audit events are written for:

- failed authentication
- rate-limit rejection
- oversized JSON or CSV payload rejection
- batch row-limit rejection
- admin model reload requested, succeeded, or failed
- admin model rollback requested, succeeded, or failed
- admin model promotion requested, succeeded, or failed

Event types include:

- `AUTH_FAILED`
- `RATE_LIMIT_EXCEEDED`
- `MODEL_RELOAD_REQUESTED`
- `MODEL_RELOAD_SUCCEEDED`
- `MODEL_RELOAD_FAILED`
- `MODEL_ROLLBACK_REQUESTED`
- `MODEL_ROLLBACK_SUCCEEDED`
- `MODEL_ROLLBACK_FAILED`
- `MODEL_PROMOTE_STAGING_REQUESTED`
- `MODEL_PROMOTE_STAGING_SUCCEEDED`
- `MODEL_PROMOTE_STAGING_FAILED`
- `MODEL_PROMOTE_CHAMPION_REQUESTED`
- `MODEL_PROMOTE_CHAMPION_SUCCEEDED`
- `MODEL_PROMOTE_CHAMPION_FAILED`
- `PAYLOAD_REJECTED`
- `BATCH_REJECTED`

## What Is Not Logged

The audit log does not record every normal prediction request. Existing
prediction and batch reports remain separate operational records.

The audit log does not store raw API keys. When an API key is available, the log
stores a short SHA-256 hash prefix such as `sha256:...`; missing keys are labeled
without exposing a secret.

## Event Shape

Each line is one JSON object with fields such as:

```json
{
  "event_id": "uuid",
  "timestamp_utc": "2026-06-26T00:00:00+00:00",
  "event_type": "MODEL_RELOAD_SUCCEEDED",
  "actor_type": "api_key",
  "actor_key_hash": "sha256:...",
  "actor_key_label": null,
  "route": "/v1/models/reload",
  "method": "POST",
  "status": "succeeded",
  "reason": null,
  "metadata": {}
}
```

## Audit Endpoint

Admins can inspect recent local events:

```powershell
Invoke-RestMethod `
  -Uri "http://localhost:8000/v1/audit/events?limit=50" `
  -Headers @{ "X-API-Key" = "change-me-admin-key" }
```

`limit` defaults to `50` and is bounded to `1..200`.

## Local Prototype Limitations

This is a local JSONL audit log, not a production audit subsystem.

- Local files can be modified by anyone with filesystem access.
- Logs are not tamper-evident.
- Logs are not centralized across multiple API replicas.
- There is no retention policy or archival workflow.
- Events are not linked to real user identity beyond a safe API-key hash.

## Future Production Upgrade

Production hardening should consider:

- database-backed audit storage
- tamper-evident or append-only log infrastructure
- SIEM integration
- retention and deletion policy
- correlation/request IDs
- user identity and RBAC integration
- alerting for reload, promotion, rollback, and repeated auth/rate-limit failures
