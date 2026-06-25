# Release Checklist

Use this checklist before tagging a public release.

## Scope

- Confirm the release still represents a production-style local MLOps system,
  not a fully production-deployed platform.
- Confirm no cloud deployment, Kubernetes, authentication, autoscaling, TLS, or
  secret manager support is claimed as implemented.
- Confirm demo credentials remain documented as local-only values.

## Validation

Run:

```powershell
ruff check .
ruff format --check .
pytest
mypy src tests
dvc dag
docker compose config
docker compose build api trainer mlflow
docker compose up -d api prometheus grafana
powershell -ExecutionPolicy Bypass -File scripts/demo.ps1
docker compose down
```

## Evidence

- Confirm every screenshot referenced from `README.md` exists under
  `docs/assets/`.
- Confirm `scripts/demo.ps1` reaches prediction, batch prediction, CSV upload,
  monitoring, drift, metrics, and service URL sections.
- Confirm the GitHub Actions workflow passes after pushing.

## Release Commands

```powershell
git status
git add .
git commit -m "Prepare ModelOps Control Plane v0.1.0 release"
git tag -a v0.1.0 -m "Release ModelOps Control Plane v0.1.0"
git push
git push origin v0.1.0
```
