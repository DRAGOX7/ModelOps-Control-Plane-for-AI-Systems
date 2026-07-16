# Audit Logging

ModelOps Control Plane writes a local append-only JSONL audit log for important
control-plane and protected `/v1` API lifecycle events.

## Configuration

Default local settings:

```text
MODELOPS_AUDIT_LOG_ENABLED=true
MODELOPS_AUDIT_LOG_PATH=reports/audit/audit-log.jsonl
MODELOPS_AUDIT_LOG_MAX_BYTES=5242880
MODELOPS_AUDIT_LOG_BACKUP_COUNT=5
```

The log directory is created automatically. Generated JSONL audit files are not
intended to be committed.

`MODELOPS_AUDIT_LOG_MAX_BYTES` and `MODELOPS_AUDIT_LOG_BACKUP_COUNT` are
validated at startup. Max bytes must be greater than zero. Backup count must be
at least one.

## Rotation And Retention

Audit logging uses simple local size-based rotation before each append. The
incoming event size is included when deciding whether to rotate, so each line
stays a complete JSON object.

Default files:

```text
reports/audit/audit-log.jsonl
reports/audit/audit-log.jsonl.1
reports/audit/audit-log.jsonl.2
reports/audit/audit-log.jsonl.3
reports/audit/audit-log.jsonl.4
reports/audit/audit-log.jsonl.5
```

`.1` is the newest rotated file. Older files shift upward. Files beyond
`MODELOPS_AUDIT_LOG_BACKUP_COUNT` are deleted. With the local defaults, the
project retains about 30 MiB of audit data: one 5 MiB current file plus five
5 MiB rotated files.

The writer uses a process-local lock to avoid corrupting rotation inside a
single API process. Write or rotation failures are logged and do not crash the
API path that attempted to write an audit event.

## What Is Logged

Audit events are written for:

- failed authentication
- rate-limit rejection
- oversized JSON or CSV payload rejection
- batch row-limit rejection
- admin model reload requested, succeeded, or failed
- admin model rollback requested, succeeded, or failed
- admin model promotion requested, succeeded, or failed
- identity principal, credential, role, and administrator-protection events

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
- `PRINCIPAL_CREATED`
- `CREDENTIAL_CREATED`
- `CREDENTIAL_ROTATED`
- `CREDENTIAL_REVOKED`
- `ROLE_ASSIGNED`
- `ROLE_REMOVED`
- `FINAL_ADMIN_PROTECTION`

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

`limit` defaults to `50` and is bounded to `1..200`. The endpoint reads recent
events from the current file and rotated files, returning newest events first.

## Local Prototype Limitations

This is a local JSONL audit log, not a production audit subsystem.

- Local files can be modified by anyone with filesystem access.
- Logs are not tamper-evident.
- Logs are not centralized across multiple API replicas.
- Retention is local size-based rotation only, not compliance-grade archival.
- Events are not linked to real user identity beyond a safe API-key hash.
- Identity credentials are represented by principal IDs and bounded lifecycle
  metadata; plaintext keys are returned only once at issuance or rotation.

## Future Production Upgrade

Promotion decisions and execution also emit `PROMOTION_*` lifecycle events,
including evaluation, manual review, execution, and rollback outcomes. Event
metadata contains bounded IDs and aliases only; it does not contain raw API
keys, model artifacts, or full evidence payloads.

Production hardening should consider:

- database-backed audit storage
- tamper-evident or append-only log infrastructure
- SIEM integration
- database or object-storage retention
- retention policies by compliance requirement
- centralized log shipping
- correlation/request IDs
- user identity and RBAC integration
- multi-replica safe audit storage
- alerting for reload, promotion, rollback, and repeated auth/rate-limit failures
## Correlation Fields

When a request context exists, audit events carry safe `request_id`,
`correlation_id`, `trace_id`, `span_id`, and optional `parent_span_id` fields.
These fields support incident reconstruction without duplicating application
logs. Raw API keys, secret hashes, payloads, prompts, and generated answers are
not stored.
