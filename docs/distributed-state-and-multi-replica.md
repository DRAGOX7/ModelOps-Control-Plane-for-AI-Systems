# Distributed State And Multi-Replica Coordination

The default stack remains a production-style local ModelOps control plane with
SQLite and local artifacts for one API process. Phase 77 adds an explicit
PostgreSQL/MinIO mode for a small number of API replicas.

## Why The Boundary Exists

SQLite files, in-memory worker registries, local queues, process-local gauges,
and local artifact paths are not shared safely by independent API processes.
Without coordination, two replicas could claim the same queued job or mutate
the same MLflow alias concurrently.

## Backend Selection

Use `MODELOPS_STATE_BACKEND=sqlite` for the default local workflow. Use
`MODELOPS_STATE_BACKEND=postgres` with a stable unique `MODELOPS_INSTANCE_ID`
per replica and a PostgreSQL `MODELOPS_STATE_DATABASE_URL`.

PostgreSQL initialization creates the versioned `modelops_state.schema_version`,
`modelops_state.jobs`, `modelops_state.job_events`,
`modelops_state.promotion_decisions`, and `modelops_state.coordination_locks`
tables under a transaction-scoped advisory lock. The dedicated schema avoids
colliding with MLflow tables in the shared database. Initialization is idempotent
and never drops tables. Migration rollback is intentionally manual because
schema changes are not destructive or automatically reversible.

## Jobs

PostgreSQL workers claim queued jobs with `FOR UPDATE SKIP LOCKED`. A claim
records the worker instance, lease expiry, heartbeat, attempt count, and state
revision. One bounded coordinator loop renews active leases and recovers
expired leases. Only idempotent handlers that explicitly opt into retry may be
requeued; non-idempotent work is marked interrupted rather than silently rerun.

The deterministic reference job is idempotent and has a bounded retry budget.
The guarantee is **at-most-one active lease holder with idempotent recovery where
explicitly safe**, not exactly-once execution across arbitrary failures.

## Promotions

Before MLflow alias mutation, promotion execution acquires a row-based lock
scoped to `promotion:{model_name}:{target_alias}`. Locks have an owner and
expiry, allow recovery after owner failure, and do not serialize unrelated
models or aliases. The service rereads the decision and registry state after
normal stale checks and releases the lock on success or failure.

## Shared Artifacts

SQLite uses a validated local artifact store. PostgreSQL mode uses the existing
private MinIO bucket with object keys under `modelops-jobs/{job_id}/`. Payloads
and result artifacts carry bounded JSON reads, checksums, content types, and no
local filesystem path is returned through the API. Job IDs are validated before
they become object keys.

## Readiness And Metrics

Liveness remains process-only. Readiness checks the model-serving path plus the
selected coordination and artifact stores. PostgreSQL mode exposes bounded
coordination metrics for claims, lease renewals, recoveries, ownership/revision
conflicts, lock attempts, and coordination errors. Prometheus metrics remain
process-local and must be aggregated across replicas by Prometheus.

## Migration

Existing SQLite records remain readable in SQLite mode. Migration is explicit:

```powershell
python scripts/migrate_state_to_postgres.py `
  --database-url $env:MODELOPS_STATE_DATABASE_URL `
  --dry-run --jobs --promotions --verify
```

After reviewing the dry run, remove `--dry-run` to import. The source SQLite
files are never deleted. Duplicate IDs are not overwritten. Local artifact
paths and payloads that were never stored by the SQLite-era implementation
must be copied to the shared MinIO layout separately; the migration tool does
not pretend that an unavailable payload is recoverable.

## Multi-Replica Validation

The isolated Compose override adds `api-a` on port 8000 and `api-b` on port
8001, both using PostgreSQL state and MinIO artifacts:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/validate-multi-replica.ps1
```

The validator first trains the reference model into the isolated MLflow and
MinIO services, so readiness does not depend on the developer's normal model
registry. Evaluation output and replica operational files use the ignored
`tmp/multi-replica-reports/` directory. It then submits deterministic jobs
through both replicas and intentionally does not mutate a real champion alias.
Temporary containers, networks, and named volumes are removed on completion;
use `-KeepEnvironment` only for debugging. This is a local coordination drill,
not a general-purpose distributed task queue or disaster-recovery
certification.

Identity mode stores principals, scrypt credential hashes, roles, assignments,
revisions, and revocation state in the same shared PostgreSQL state schema.
Credential revocation, principal disablement, role removal, and job ownership
decisions are therefore re-read by both replicas instead of relying on a
process-local authorization cache. SQLite remains the default single-process
identity backend.

The Phase 80 multi-replica performance scenario uses explicit round-robin traffic
from the test harness to ports 8000 and 8001. It verifies both replicas receive
requests and share PostgreSQL/MinIO state, but it does not claim that a load
balancer or automatic failover is configured.
## Multi-Replica Observability

Prometheus aggregates bounded per-replica request, job, promotion, dependency,
and authorization metrics. Correlation IDs are searchable in centralized logs
and persisted job metadata, but are deliberately not metric labels. The local
Loki/Promtail setup is a single-instance development collector, not a durable
multi-replica logging service.
