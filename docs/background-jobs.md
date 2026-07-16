# Background Jobs

The platform includes a single-node persistent background-job framework with
bounded local workers and cooperative cancellation. It is not a distributed
queue and does not provide multi-replica coordination.

## Performance Testing

The \`jobs\` performance scenario submits deterministic batches, polls status, and
reads completed artifacts at a bounded arrival rate. It measures submission
latency, queue wait, execution behavior, result availability, and queue depth
without deleting job records. See [load, stress, and soak testing](load-stress-and-soak-testing.md).

## Execution Model

The API creates one process-wide `JobService`. It uses a SQLite store and a
fixed worker pool with a bounded queue. The initial registered handler is
`deterministic_batch_inference`, a CPU-only fixture that processes numeric rows
incrementally and writes a deterministic JSON artifact under the configured job
artifact directory.

The job lifecycle is:

```text
queued -> running -> succeeded
queued -> cancelled
running -> failed
running -> cancel_requested -> cancelled
cancel_requested -> succeeded or failed
```

If a job finishes before cancellation is observed, success remains valid.
Cancellation is cooperative; running Python work is never force-killed.

## Persistence And Recovery

Defaults are:

```text
MODELOPS_JOB_STORE_PATH=reports/jobs/jobs.sqlite3
MODELOPS_JOB_MAX_WORKERS=2
MODELOPS_JOB_QUEUE_CAPACITY=100
MODELOPS_JOB_RETENTION_DAYS=30
MODELOPS_JOB_SHUTDOWN_GRACE_SECONDS=30
```

SQLite stores status, timestamps, progress, attempts, allowlisted payload
metadata, errors, result metadata, and an internal artifact reference. Raw
records and API keys are not stored in the job database. Queued jobs from a
previous process are marked `WORKER_RESTART_PAYLOAD_UNAVAILABLE`; running jobs
are marked `WORKER_RESTART_INTERRUPTED`. Jobs are not silently rerun.

Completed jobs can be cleaned through the service cleanup operation. Cleanup
only removes expired terminal job rows and artifacts below the configured
artifact root; queued and running jobs are never removed.

## API

In identity mode, submitted jobs record the authenticated principal ID as an
immutable owner. Ordinary principals list, read, and cancel only their own
jobs; `jobs:admin` permits broader access. Legacy jobs without an owner remain
compatibility records and are not silently assigned to a new identity.

All job endpoints use the regular `X-API-Key`:

```powershell
$headers = @{ "X-API-Key" = "change-me-api-key" }
$body = @{ job_type = "deterministic_batch_inference"; payload = @{ records = @(@{ x = 1.0 }, @{ x = -1.0 }) } } | ConvertTo-Json
Invoke-RestMethod http://localhost:8000/v1/jobs -Method Post -Headers $headers -Body $body -ContentType "application/json"
```

Use the returned job ID with `GET /v1/jobs`, `GET /v1/jobs/{job_id}`,
`POST /v1/jobs/{job_id}/cancel`, and `GET /v1/jobs/{job_id}/result`.

The queue is bounded. A full queue returns `JOB_QUEUE_FULL` rather than
creating unbounded threads or silently dropping work.

## Observability And Privacy

Audit events include submission, start, success, failure, cancellation, queue
full, and cleanup events. Prometheus exposes job submission/state counters,
running jobs, queue depth, and execution duration. Metrics and audit metadata
contain job type, counts, statuses, and checksums, not raw payloads.

## Limitations And Migration

SQLite mode is intended for a single local API process. PostgreSQL mode adds
database-backed claiming, leases, heartbeats, shared MinIO payload/artifact
storage, and multi-replica coordination for a small number of replicas. It has
no general-purpose distributed queue,
priority scheduling, hard cancellation, or scheduler. A production migration
would still require stronger idempotency keys, dead-letter handling, centralized
operations, and capacity testing. It does not provide exactly-once execution.
## Reliability Signals

Job submission, queue wait, execution time, terminal state, lease recovery, and
ownership conflicts are exposed through bounded Prometheus metrics. Correlation
fields are persisted in job metadata so a job can be linked to its submitting
request after the HTTP request has ended. Payload contents remain excluded.
