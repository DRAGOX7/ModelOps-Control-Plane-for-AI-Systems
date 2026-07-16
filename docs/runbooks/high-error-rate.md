# High Error Rate or Authentication Spike

Check `modelops:sli_api_error_ratio:ratio`, `modelops_api_errors_total`, authentication counters, and the Grafana security dashboard. Separate expected validation/authentication denials from 5xx dependency failures. Review audit events without exposing credentials. Correct caller configuration or dependency health, then confirm the alert clears.
