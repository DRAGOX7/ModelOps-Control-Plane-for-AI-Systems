# API Down or Not Ready

## Impact
Model-backed requests may be unavailable. Liveness and readiness distinguish a process failure from a dependency/model failure.

## Immediate Checks

```powershell
docker compose ps
Invoke-RestMethod http://localhost:8000/v1/health/live
Invoke-RestMethod http://localhost:8000/v1/health/ready
docker compose logs --tail 100 api mlflow postgres minio
```

Check the `ModelOpsApiDown` or `ModelOpsReadinessFailing` alert and preserve timestamps, request IDs, and container logs.

## Recovery
Restart only the failed local service after reviewing logs. Confirm readiness and run `scripts/smoke-check.ps1`. Do not change the champion alias during an API availability incident unless the model-serving path is the confirmed cause.
