# Performance Test Package

This package contains deterministic k6 scenarios and report helpers for the
production-style local ModelOps control plane. It measures the current host
and Docker Desktop configuration; it does not certify cloud or production
capacity.

## Scenarios

| Scenario | Purpose | Default profile |
|---|---|---|
| `smoke` | Script and correctness check | 1 RPS for 10 seconds |
| `baseline` | Low stable reference | 3 RPS for 5 minutes |
| `load` | Expected sustained prediction load | 20 RPS for 5 minutes |
| `stress` | Bounded ramp to a first limit | 5 to 40 RPS |
| `spike` | Sudden increase and recovery | 5 RPS to a bounded spike |
| `soak` | Gradual resource/state growth | 5 RPS for 30 minutes |
| `recovery` | Readiness and serving after recovery | 5 RPS |
| `multi-replica` | Explicit 8000/8001 round-robin split | 10 RPS |
| `jobs` | Job submission, polling, and result reads | 2 RPS |
| `auth` | Valid and denied authorization traffic | 5 RPS |
| `mixed-api` | Control-plane workload mix | 5 RPS |

Use `scripts/run_performance_suite.py` to validate prerequisites, start the
selected Compose topology, wait for readiness, run k6, collect summaries and
resource snapshots, and stop Compose without deleting volumes.

## Data and safety

Fixtures under `performance/data/` are deterministic and non-sensitive. API
keys are read from environment variables and are never placed in reports.
Identity-backed load is opt-in with `--provision-identities`; generated
credentials are temporary and redacted. Promotion traffic is evaluation-only.
There is no load-test path that mutates a model alias.

Generated output is written below `reports/performance/` and ignored by Git.
