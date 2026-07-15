# Monitoring

Prometheus exposes serving, batch, job, and promotion metrics. Promotion
metrics use bounded labels such as policy ID, target alias, decision status, and
execution status; they do not include model versions, decision IDs, API keys, or
error text.

The statistical drift report remains an input to champion policy evaluation.
High drift blocks champion promotion by default and insufficient monitoring
data can require manual review. See [statistical drift monitoring](statistical-drift-monitoring.md)
and [automated promotion policies](automated-promotion-policies.md).
