# SLOs And Observability

ModelOps now has a measurable reliability layer for the production-style local
control plane. These objectives are engineering targets for local and staging
environments, not independently verified production availability guarantees.

## SLIs And Population Rules

| SLI | Numerator | Denominator | Exclusions |
|---|---|---|---|
| API availability | eligible successful HTTP responses | eligible HTTP responses | liveness/readiness, metrics, docs, expected 400/401/403/404/409/422, and 429 |
| Prediction availability | successful prediction requests | eligible prediction requests | expected client errors and 429 responses |
| API latency | requests below 500 ms | eligible API requests | same API population as availability |
| Prediction latency | requests below 1,000 ms | prediction requests | expected client errors |
| Job reliability | succeeded terminal jobs | succeeded plus failed terminal jobs | caller-requested cancellations |
| Promotion reliability | successful executions | promotion execution attempts | policy evaluation-only requests |

Server-side failures, dependency failures, and timeouts count against availability.
Expected client validation and authorization failures do not. Rate limits are
tracked separately and are excluded from the availability denominator so a
client burst cannot improve or degrade the service objective by classification.

## Initial Objectives

| Objective | Target | Window | Minimum data |
|---|---:|---|---:|
| API successful-request availability | 99.5% | 30 days | `MODELOPS_SLO_MIN_REQUESTS` |
| Prediction successful-request availability | 99.0% | 30 days | `MODELOPS_SLO_MIN_REQUESTS` |
| API p95 latency | below 500 ms | 30 days | `MODELOPS_SLO_MIN_REQUESTS` |
| Prediction p95 latency | below 1,000 ms | 30 days | `MODELOPS_SLO_MIN_REQUESTS` |
| Job successful completion | 99.0% | 30 days | `MODELOPS_SLO_MIN_REQUESTS` |
| Promotion execution success | 99.0% | 30 days | `MODELOPS_SLO_MIN_REQUESTS` |

The reliability API returns `insufficient_data` when a window has too few
events or Prometheus has no complete numerator and denominator. It does not
convert missing data into a healthy result.

## Error Budgets And Burn

For a ratio objective, allowed bad events are:

```text
window events * (1 - objective target)
```

The API reports observed bad events, remaining budget, consumed percentage, and
burn rate. The recording rules provide short-window ratios and budget proxies;
they do not claim 30-day reliability if local retention is shorter. Alert rules
use minimum-traffic safeguards and fast/slow burn windows before firing.

## Surfaces

- `GET /v1/reliability/slos`
- `GET /v1/reliability/slos/{slo_id}`
- `GET /v1/reliability/error-budgets`
- Prometheus recording rules in `infra/prometheus/recording-rules.yml`
- Prometheus alerts in `infra/prometheus/alerts.yml`
- Grafana overview, jobs, promotions/security, and serving dashboards
- Alertmanager local grouped receiver
- Loki and Promtail local log collection
- `scripts/validate_observability.py`

The Prometheus client is allowlisted and bounded. Users cannot submit arbitrary
PromQL through the API, and no credentials are returned by reliability routes.

## Correlation And Redaction

Requests receive safe `X-Request-ID`, `X-Correlation-ID`, and `X-Trace-ID`
response headers. A safe W3C-style `traceparent` is accepted for correlation,
but spans are not exported. Job metadata persists correlation IDs without raw
payloads; promotion and audit events inherit the same context where available.
JSON logs and JSONL audit events exclude API keys, secret hashes, database URLs,
object-storage credentials, prediction payloads, prompts, and generated answers.

Promtail uses only bounded labels: `service`, `environment`, `instance`,
`stream`, `level`, and `component`. Request IDs, principal IDs, job IDs, and
decision IDs remain searchable fields, not labels.

## Local Limitations

Alertmanager has no external paging receiver. Loki is a single local instance
with a seven-day retention target. Prometheus data retention is not a proof of
the configured 30-day objective. Metrics are aggregated per process and should
be interpreted through Prometheus across replicas. Trace context is correlation
only, not full distributed tracing. Production deployment still needs durable
central logging, managed retention, SLO ownership, paging integration, and
independent availability measurement.

## Performance Validation

Phase 80 supplies deterministic smoke, baseline, load, stress, spike, soak,
recovery, job, authentication, mixed-API, and explicit multi-replica profiles.
Use their reports to compare latency, error-budget burn, queue depth, readiness,
and resource saturation. The local reports do not convert the modeled SLOs into
production guarantees.

Prometheus, Loki, and Alertmanager remain internal staging services. They do
not receive published host ports in the hardened Compose topology, and
diagnostics archives redact authorization headers and exclude secret/key
paths. Production use still requires retention, access control, and alert
ownership review.

Rollback metrics use bounded labels only: result, step, and compatibility status. Release IDs, rollback IDs, Git SHAs, and user IDs are never metric labels.
