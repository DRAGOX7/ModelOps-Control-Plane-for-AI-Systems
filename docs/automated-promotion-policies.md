# Automated Promotion Policies

The platform can evaluate and execute policy-controlled MLflow alias promotions
with auditable evidence, explicit approval requirements, stale-decision
protection, and rollback handling. It is not a distributed approval system and
does not replace organizational model governance.

## Lifecycle

The policy engine permits only these transitions:

```text
candidate -> staging -> champion
```

`POST /v1/models/{model_name}/promotion/evaluate` is a dry-run operation. It
collects typed evidence, evaluates the configured policy, persists an immutable
decision, and never changes an MLflow alias. `POST
/v1/models/{model_name}/promotion/execute` references that exact decision and
requires the admin API key. Execution runs through the existing bounded job
service as `model_promotion`.

## Evidence and policy

The initial `tabular-classifier-v1` policy checks candidate existence, an
evaluation report and dataset fingerprint, accuracy/precision/recall/F1
thresholds, artifact readability, model checksum, input schema evidence,
signature, and inference smoke evidence. Optional trusted CI/security evidence
is evaluated when explicitly supplied. Champion promotion also checks drift and
requires manual approval by default.

The default thresholds are configured through `MODELOPS_PROMOTION_*` variables
in `.env`, rather than embedded in policy code. Missing required evidence is a
clear rejection. Insufficient drift data can require review instead of making
a strong automatic conclusion.

## Safety controls

Every decision stores a redacted evidence fingerprint, evaluated alias state,
candidate version, timestamp, policy version, and requester label. Before
mutation the service rereads the registry and evidence. A changed alias,
candidate, or evidence fingerprint produces `PROMOTION_DECISION_STALE` and
requires a fresh evaluation. Champion execution preserves the previous version;
if post-promotion verification fails, the service attempts to restore it and
records whether rollback succeeded.

Decision records are stored in the separate local SQLite database at
`reports/promotions/decisions.sqlite3`. API keys, raw artifacts, and internal
filesystem paths are not persisted in decision responses.

## API examples

```powershell
curl http://localhost:8000/v1/models/baseline-classifier/promotion/evaluate `
  -H "X-API-Key: change-me-api-key" `
  -H "Content-Type: application/json" `
  -d '{"candidate_version":"2","source_alias":"candidate","target_alias":"staging"}'

curl -X POST http://localhost:8000/v1/models/baseline-classifier/promotion/execute `
  -H "X-API-Key: change-me-admin-key" `
  -H "Content-Type: application/json" `
  -d '{"decision_id":"<decision-id>"}'
```

For champion promotion, include a manual approval object with a different
approver identity when separation of duties is enabled. The normal legacy
promotion and rollback routes remain available for backward compatibility.

In `hybrid` or `identity` mode, requester and approver identities are derived
from authenticated principal IDs rather than trusted request-body text. The
reviewer role can evaluate evidence, while the approver role can execute an
approved decision. Same-principal approval is rejected when separation of
duties is enabled.

## Limitations

SQLite remains the local single-instance default. PostgreSQL mode adds shared
decision persistence and row-based promotion locks scoped by model and alias.
This provides at-most-one active lock holder, not transactional guarantees
across PostgreSQL, MLflow, MinIO, and the serving cache. Production hardening
should still add an approval service, centralized evidence, stronger identity,
signed artifacts, and operational rollback validation.
## Promotion Reliability

Promotion evaluation and execution counters and latency histograms feed the
promotion SLI and its burn-rate alerts. Request, decision, job, model, and alias
correlation fields remain operational metadata; they are not Prometheus labels.
