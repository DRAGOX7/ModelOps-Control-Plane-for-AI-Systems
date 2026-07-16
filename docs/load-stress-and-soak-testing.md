# Load, Stress, And Soak Testing

The repository includes reproducible local k6 scenarios and bounded orchestration
for the production-style local ModelOps control plane. Results describe only the
tested Windows/Docker Desktop environment. They are not production capacity,
availability, or SLA guarantees.

## Scenario Model

| Scenario | Purpose | Default traffic | Safety boundary |
|---|---|---|---|
| Smoke | Validate correctness and the harness | 1 RPS, 10 seconds | 2 VUs |
| Baseline | Establish a stable reference | 3 RPS, 5 minutes | 20 VUs |
| Load | Exercise expected sustained traffic | 20 RPS, 5 minutes | 100 VUs |
| Stress | Find the first measurable limit | 5 to 40 RPS ramp | 100 VUs |
| Spike | Exercise sudden growth and recovery | 5 to 75 RPS | 100 VUs |
| Soak | Detect gradual resource/state growth | 5 RPS, 30 minutes | 30 VUs |
| Recovery | Check serving after a controlled interruption | 5 RPS | 20 VUs |
| Multi-replica | Split traffic across ports 8000/8001 | 10 RPS | 50 VUs |
| Jobs | Submit, poll, and read deterministic jobs | 2 RPS | 20 VUs |
| Auth | Valid and denied authorization traffic | 5 RPS | 20 VUs |
| Mixed API | Exercise the control plane mix | 5 RPS | 30 VUs |

The prediction-heavy profile is 70% single predictions, 15% JSON batches, 10%
monitoring reads, and 5% readiness/reliability reads. The mixed profile also
includes bounded jobs, identity/audit reads, and promotion policy evaluation only.
It never executes a promotion or changes an MLflow alias.

## Fixtures And Thresholds

Fixtures in `performance/data/` are deterministic, non-sensitive, and bounded:
the breast-cancer feature payload, a three-record deterministic job, and safe RAG
questions. No production data or credentials are committed.

Initial engineering thresholds are:

- general API p95 below 500 ms;
- single prediction p95 below 1,000 ms;
- job submission p95 below 500 ms;
- HTTP error rate below 1%;
- timeout rate below 0.5%;
- readiness remains healthy and no unplanned container restart occurs.

These are starting acceptance thresholds. They must be calibrated against a
representative staging environment before being used as service objectives.

## Running Tests

```powershell
python scripts/run_performance_suite.py --scenario smoke --duration 10s --rate 1 --max-vus 2
python scripts/run_performance_suite.py --scenario baseline --duration 1m --rate 3 --max-vus 20
python scripts/run_performance_suite.py --scenario load --duration 1m --rate 10 --max-vus 50
python scripts/run_performance_suite.py --scenario spike --duration 2m --rate 10 --max-vus 50
python scripts/run_performance_suite.py --scenario multi-replica --duration 1m --rate 5 --max-vus 20
```

`--all-safe` runs smoke, baseline, load, spike, and multi-replica in sequence.
`--keep-stack` retains containers for diagnosis; normal cleanup uses
`docker compose down --remove-orphans` and never deletes volumes. Identity
provisioning is opt-in with `--provision-identities`; the temporary credential is
revoked and its principal disabled afterward. Job records are retained because
the API intentionally has no destructive job-delete route.

Environment overrides are available through `.env` or process variables:

```text
MODELOPS_LOAD_BASE_URL=http://localhost:8000
MODELOPS_LOAD_SECONDARY_URL=http://localhost:8001
MODELOPS_LOAD_DURATION=5m
MODELOPS_LOAD_RATE=20
MODELOPS_LOAD_MAX_VUS=100
MODELOPS_LOAD_REPORT_DIR=reports/performance
```

To keep application rate limiting from becoming an accidental capacity
confounder, the runner sets a local Compose-only request bound of at least 120
requests per minute per configured RPS. The `jobs` scenario uses 600 per RPS
because each iteration submits and polls several endpoints. The runner does not
disable the limiter. Measure the default 60-request window separately with the
auth/rate-limit checks before interpreting a high-rate capacity result.

## Reports And Bottlenecks

Each run writes `summary.json`, `report.md`, `k6-summary.json`,
`container-stats.json`, and `prometheus-snapshot.json` under a timestamped
directory in `reports/performance/`. Reports include throughput, successful
throughput, p50/p95/p99 latency, error rate, status/check information, SLO
context, resource samples, cleanup result, and an evidence-based first-bottleneck
heuristic. Credentials are redacted and generated output is Git-ignored.

Investigate failed thresholds with API logs, Prometheus/Grafana, Loki, PostgreSQL
connection and query metrics, MinIO/MLflow health, queue depth, and container
CPU/memory. Do not tune pools, workers, timeouts, or histogram buckets based only
on a guess; repeat the same profile before and after one isolated change.

## CI And Limits

Pull-request CI runs only a short k6 smoke scenario. The manual
`.github/workflows/performance.yml` workflow accepts a scenario, duration, rate,
and VU limit and uploads reports. Full stress, spike, soak, recovery, and
multi-replica runs are manually triggered, not run on every pull request.

The multi-replica profile explicitly alternates requests between ports 8000 and
8001. It does not imply that a load balancer is configured. Rate limiting remains
process-local, local Docker resource limits are unknown, and short soak runs do
not prove the absence of leaks. Dependency interruption recovery still requires
an operator-controlled drill; the recovery scenario does not stop services
automatically.

## Capacity Envelope

Only measured reports may populate a capacity statement:

> On the tested Windows laptop and Docker Desktop environment, the platform
> sustained X requests per second for Y minutes with p95 latency of Z ms and an
> error rate of N%. This is a local benchmark, not a cloud or production capacity
> guarantee.

Record the maximum stable prediction and mixed RPS, safe job rate and queue depth,
worker concurrency, database pool usage, memory peak, and recovery time. Do not
extrapolate beyond the tested model, dataset, CPU limits, Docker settings, or
Compose topology.
