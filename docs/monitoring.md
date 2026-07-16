# Monitoring

Prometheus exposes serving, batch, job, and promotion metrics. Promotion
metrics use bounded labels such as policy ID, target alias, decision status, and
execution status; they do not include model versions, decision IDs, API keys, or
error text.

PostgreSQL mode also exposes bounded coordination signals including job claims,
lease renewals and recoveries, ownership/revision conflicts, active leased jobs,
coordination errors, and promotion lock acquisitions. These metrics are emitted
per process, so a multi-replica deployment must aggregate them at the Prometheus
query layer. They are not a distributed queue or an exactly-once execution proof.

The statistical drift report remains an input to champion policy evaluation.
High drift blocks champion promotion by default and insufficient monitoring
data can require manual review. See [statistical drift monitoring](statistical-drift-monitoring.md)
and [automated promotion policies](automated-promotion-policies.md).

Identity and authorization telemetry is bounded and low-cardinality:
`modelops_authentication_attempts_total`,
`modelops_authorization_decisions_total`,
`modelops_legacy_auth_usage_total`, and
`modelops_identity_credential_events_total`. These metrics identify outcomes,
permissions, auth mode, principal type, or lifecycle event only; they do not
contain credentials, principal display names, job IDs, or request payloads.

## SLOs And Centralized Observability

See [SLOs and observability](slos-and-observability.md) for explicit SLI
populations, configurable objectives, error budgets, burn-rate rules, and
read-only reliability routes. Prometheus recording and alert rules are mounted
from `infra/prometheus/`. Alertmanager is a local grouped receiver without
external paging. Loki and Promtail collect structured container logs with
bounded labels only.
