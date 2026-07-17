# Deployment and Infrastructure Rollback

ModelOps now has a typed, auditable rollback boundary for application releases and versioned deployment configuration. It is a production-style local control-plane capability, not a claim of transactional rollback across Docker, PostgreSQL, MinIO, DNS, TLS, or host infrastructure.

## Rollback Scopes

Supported planning scopes are application images, Compose configuration, environment configuration, deployment metadata, service configuration, observability configuration, secret rotation references, and artifact references. Database schema changes are assessed for compatibility but are never downgraded automatically.

## Release History and Fingerprints

Release evidence is persisted in `reports/deployments/releases.sqlite3` locally and in the shared PostgreSQL state schema when `MODELOPS_STATE_BACKEND=postgres`. Records contain release IDs, Git and image references, checksums, schema versions, OpenAPI metadata, verification status, backup references, and revision numbers. Secret values and raw environment files are excluded. Fingerprints cover image, Compose, proxy, monitoring, migration, environment-key, and secret-reference inputs.

## Planner and Executor

The planner produces deterministic ordered steps and does not mutate infrastructure. It gates stale source state, missing verified backups, unavailable or unsigned target images, missing secret references, and unknown/incompatible schemas. The executor persists checkpoints and uses the existing SQLite/PostgreSQL coordination lock so only one rollback can run per environment. Infrastructure mutation is delegated to the approved staging runner or workflow; the API never runs arbitrary shell commands or destructive database downgrades.

Rollback outcomes are typed: `rollback_planned`, `rollback_in_progress`, `rollback_succeeded`, `rollback_partially_succeeded`, `rollback_failed`, `rollback_blocked`, and `manual_intervention_required`.

## API and Jobs

Protected routes are:

- `GET /v1/admin/deployments/releases`
- `GET /v1/admin/deployments/releases/{release_id}`
- `POST /v1/admin/deployments/rollback/plan`
- `POST /v1/admin/deployments/rollback/execute`
- `GET /v1/admin/deployments/rollback/{rollback_id}`

Execution submits the existing `deployment_rollback` background job. Deployment reads, planning, and execution use separate permissions. When separation of duties is enabled, the requester cannot be the sole approver.

## Maintenance and Recovery

Rollback enters file-backed maintenance mode at `MODELOPS_MAINTENANCE_MODE_FILE`. Mutable `/v1` operations are rejected with `503 DEPLOYMENT_MAINTENANCE`; liveness, readiness, and read-only status routes remain available. Every staging rollback must verify or create a backup first. Database restore is a separate explicit operation using the backup/restore tooling.

The staging scripts provide dry-run planning and verification:

```bash
deploy/staging/scripts/plan-rollback.sh --target-release=release.json --reason='Restore known-good release' --dry-run
deploy/staging/scripts/execute-rollback.sh --plan=runtime/rollback-plan.json --approval-principal=independent-operator --dry-run
deploy/staging/scripts/verify-release.sh --release=release.json
deploy/staging/scripts/list-releases.sh
```

The manual GitHub Actions workflow `.github/workflows/rollback-staging.yml` is protected by the staging environment, pinned actions, SSH host-key verification, bounded execution time, and rollback report upload.

## Explicit Boundaries

The system does not automatically reverse destructive schema migrations, host OS or Docker Engine changes, firewall/DNS/TLS changes, database engine upgrades, or cloud infrastructure. These require a verified snapshot and documented operator runbook. A rollback is therefore auditable and checkpointed, but not a cross-system transaction.

## Kubernetes Boundary

Phase 84 deferred Kubernetes adoption. The current rollback source of truth is
the application and single-VM staging workflow documented here; Kubernetes
rollout undo is not implemented or treated as sufficient rollback evidence.
Any future cluster package must preserve release metadata, compatibility gates,
verified backups, maintenance mode, approval, and post-rollback verification.
