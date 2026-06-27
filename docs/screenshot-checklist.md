# Screenshot Checklist

Use this checklist when preparing the GitHub README, portfolio case study, or
interview presentation. Do not create fake screenshots; every image should come
from a real local or CI run.

## Existing Screenshots

These screenshots are already referenced from the README:

| Screenshot | Evidence |
| --- | --- |
| `docs/assets/fastapi-docs.png` | FastAPI inference and lifecycle API. |
| `docs/assets/mlflow-training-run.png` | MLflow training run with metrics and tags. |
| `docs/assets/mlflow-champion-model.png` | Registered model and `champion` alias evidence. |
| `docs/assets/prometheus-targets.png` | Prometheus scraping `modelops-api`. |
| `docs/assets/grafana-dashboard.png` | Grafana serving, latency, and batch metrics. |
| `docs/assets/demo-script-output.png` | Demo script completing the showcase flow. |
| `docs/assets/github-actions-ci.png` | GitHub Actions quality gates and Compose smoke test. |

## Recommended Additional Screenshots

Capture these when refreshing portfolio evidence:

- FastAPI `/v1/predictions` response with probabilities.
- `/v1/predictions/batch/history` response.
- `/v1/monitoring/drift/report` showing PSI, KS, severity, and
  `insufficient_data`.
- `/v1/models/aliases` showing `staging` and `champion`.
- `/v1/audit/events` with safe hashed actor fields.
- GitHub Actions security job artifact list with SBOM/security reports.
- Imported Postman collection with `/v1` requests.
- OpenAPI schema page showing `/v1` endpoints.

## Capture Rules

- Use local demo credentials only.
- Redact or avoid real secrets.
- Do not imply cloud deployment, Kubernetes, autoscaling, enterprise auth, or
  production security.
- Prefer screenshots that prove behavior: actual responses, CI checks, MLflow
  aliases, Prometheus targets, Grafana panels, and generated artifacts.
