# Identity And Authorization

ModelOps now has an identity-backed authorization boundary while retaining the
legacy demo API keys during migration. The implementation is local and
transport-neutral: it supports principals, roles, fixed permissions, resource
scopes, API-key credentials, job ownership, and promotion separation of duties
with shared PostgreSQL state.

It does not yet provide OAuth, OIDC, SAML, enterprise directory integration, or
an interactive login experience.

## Authentication Modes

`MODELOPS_AUTH_MODE` is validated at startup:

| Mode | Behavior |
| --- | --- |
| `legacy` | Existing `MODELOPS_API_KEY` and `MODELOPS_ADMIN_API_KEY` behavior. This is the local default. |
| `hybrid` | Identity credentials and legacy keys are accepted. Legacy requests emit bounded `LEGACY_AUTH_USED` audit/metric evidence. |
| `identity` | Only `mops_<credential_id>_<secret>` credentials are accepted. Legacy keys are not silently promoted to administrator. |

Production hardening should use `identity` after a bootstrap and migration
rehearsal. The current local Compose default remains `legacy` so existing demo
commands and backward-compatible routes keep working.

## Principals, Roles, And Permissions

Principals are immutable-ID records with a type (`human`, `service`, or
`system`), enabled state, timestamps, and revision. Built-in roles are stable
and reconciled idempotently:

| Role | Main permissions |
| --- | --- |
| `viewer` | model read, monitoring read, owned job read |
| `operator` | predictions, job create/read/cancel, monitoring, model read, promotion evaluation |
| `model_reviewer` | model read, monitoring, promotion evaluation |
| `model_approver` | model read, promotion approval/execute, rollback |
| `administrator` | all fixed permissions and system-wide scope |
| `service_account` | no universal permission set; assign least privilege explicitly |

The permission registry is fixed in code. Routes do not construct permissions
from request input. Resource scopes support exact IDs, `*`, and `job:owned`;
malformed scopes are denied.

## API-Key Lifecycle

Identity credentials use this format:

```text
mops_<credential_id>_<secret>
```

The secret is generated with the standard-library cryptographic random source
and stored as a salted `scrypt-v1` hash. Only credential metadata is returned
after creation; plaintext is shown once. Expiration, revocation, rotation, and
last-used timestamps are persisted. Raw keys and secret hashes are excluded
from API responses, metrics, and audit metadata.

Bootstrap an administrator against the configured SQLite or PostgreSQL backend:

```powershell
python scripts/bootstrap_identity.py --principal-name "ModelOps Admin" --output-key-once
python scripts/bootstrap_identity.py --list
python scripts/bootstrap_identity.py --rotate <credential-id> --output-key-once
python scripts/bootstrap_identity.py --revoke <credential-id>
```

The script refuses to create a second bootstrap administrator after one enabled
administrator exists. Keep the one-time output out of shell history and CI
logs.

## Route Permission Matrix

| Route family | Permission |
| --- | --- |
| Public health and metadata | none |
| Model reads, aliases, versions | `models:read` |
| Predictions and batch inference | `predictions:invoke` |
| Monitoring | `monitoring:read` |
| Job submission | `jobs:create` |
| Job list/detail/result | `jobs:read` plus ownership unless `jobs:admin` |
| Job cancellation | `jobs:cancel` plus ownership unless `jobs:admin` |
| Promotion evaluation | `models:promote:evaluate` |
| Promotion execution | `models:promote:execute`; manual champion approval also requires `models:promote:approve` |
| Rollback/reload | `models:rollback` |
| Audit events | `audit:read` |
| Identity and credential administration | `admin:identity:read/write` |
| Role reads/changes | `admin:role:read/write` |

The legacy unversioned routes remain available without this new identity
requirement for backward compatibility. `/metrics/` remains unchanged for
Prometheus scraping.

## Ownership And Separation Of Duties

Identity-backed jobs persist the authenticated principal ID as immutable owner
metadata. Ordinary principals list, read, and cancel their own jobs; a principal
with `jobs:admin` may operate across owners. Legacy jobs without an owner are
not assigned to a new identity and are handled through legacy compatibility.

Promotion decisions use the authenticated requester principal. Manual approval
uses the authenticated approver principal rather than trusting a free-form
`approved_by` value. With
`MODELOPS_ENFORCE_PROMOTION_SEPARATION_OF_DUTIES=true`, a requester cannot
approve the same decision. Service accounts cannot receive approval authority
by default.

## Shared State And Limitations

SQLite is the local default. PostgreSQL stores principals, credentials, roles,
assignments, and schema version in the shared `modelops_state` schema, so
credential revocation and role changes become visible across the Phase 77
replica topology. No authorization cache is used, avoiding stale local
privilege retention at the cost of a repository read per authenticated request.

This remains a production-style local control plane. It has no external
identity provider, gateway policy, enterprise key rotation workflow, SIEM, or
browser login. Future work includes OIDC integration, stronger failed-auth
controls, policy administration, centralized audit retention, and a formal
credential migration/deprecation plan.

Staging identity credentials are file-backed and mounted only into the API or
operator paths that need them. The repository never stores generated identity
secrets; rotate them with the staging secret rotation script and validate the
secret directory before restarting the stack.
## Reliability Read Access

The fixed `reliability:read` permission allows built-in viewers and operational
roles to inspect SLO evaluations and error budgets. Reliability responses do not
expose Prometheus credentials, arbitrary PromQL, or identity secrets.

Deployment controls use `deployments:read`, `deployments:rollback:plan`, and `deployments:rollback:execute`. The `deployment_operator` role can plan and execute; administrator remains the full-access role. Separation of duties requires an independent approver for rollback execution.
