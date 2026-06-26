# Reliability Limits

This project includes baseline k6 load tests for the local `/v1` API. These
tests are smoke and development checks, not production capacity certification.

## What Is Tested

`tests/load/k6-smoke.js` uses very low load and checks:

- `GET /v1/health` without an API key.
- `GET /v1/metadata` without an API key.
- `GET /v1/models/current` with `X-API-Key`.
- `POST /v1/predictions` with `X-API-Key`.

`tests/load/k6-predictions.js` sends moderate local traffic to:

- `POST /v1/predictions`

The prediction test uses thresholds:

- `http_req_failed < 1%`
- `p95 latency < 1000ms`

## Local Commands

Start the stack first:

```powershell
docker compose up -d api prometheus grafana
```

Run the CI-style smoke load test:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/load-test.ps1 -Mode smoke
```

Run the local prediction load test:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/load-test.ps1 -Mode predictions
```

Override the target or key when needed:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/load-test.ps1 `
  -Mode smoke `
  -BaseUrl http://localhost:8000 `
  -ApiKey change-me-api-key
```

## CI Behavior

GitHub Actions runs only `tests/load/k6-smoke.js` after the API Compose stack
starts and basic `/health`, `/metadata`, and `/metrics/` checks pass. CI does
not run the moderate prediction load test.

## Current Limitations

- The tests run against a local Docker Compose stack.
- There is no autoscaling or horizontal scaling.
- There is no production SLA or SLO.
- There are no p99 latency targets yet.
- There are no stress, spike, or soak tests yet.
- There are no request timeout or backpressure policies validated by these
  tests.
- Results depend on local machine resources, Docker Desktop state, and whether
  the champion model is already loaded.

## Future Work

- Define SLOs for availability, latency, error rate, and freshness.
- Add staging load tests with representative traffic and data.
- Add stress, spike, and soak tests.
- Track p95 and p99 latency by endpoint.
- Add request timeouts, concurrency limits, and alerting.
- Evaluate scaling options only after real traffic and reliability targets are
  known.
