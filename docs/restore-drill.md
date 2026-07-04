# Isolated Restore Drill

`scripts/restore-drill.ps1` verifies that a previously verified backup can
restore into a temporary Docker Compose environment without touching the normal
ModelOps containers, networks, or volumes.

This is a local Docker recovery test. It is not full disaster-recovery
certification, high-availability validation, or proof of cloud production
readiness.

## Command

```powershell
powershell -ExecutionPolicy Bypass -File scripts/restore-drill.ps1 `
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ
```

Keep the temporary environment for debugging:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/restore-drill.ps1 `
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ `
  -KeepEnvironment
```

When `-KeepEnvironment` is used, the script prints the exact cleanup command.

## Isolation Strategy

The drill creates a unique Compose project name:

```text
modelops-restore-drill-<timestamp>
```

It writes a temporary Compose file under:

```text
tmp/restore-drills/<project-name>/
```

The temporary Compose file:

- does not use the normal `docker-compose.yml` `container_name` values,
- uses project-scoped temporary volumes,
- restores PostgreSQL into an isolated `postgres_data` volume,
- restores MinIO artifacts into an isolated `minio_data` volume,
- mounts temporary restored reports, data, and configs,
- avoids the normal `modelops_postgres_data`, `modelops_minio_data`, and
  `modelops_grafana-data` volumes.

## Verification Checks

The drill verifies:

- backup manifest and SHA-256 checksums before starting Docker changes,
- isolated resource names are not normal ModelOps project resources,
- PostgreSQL dump restores into the isolated database,
- MinIO MLflow artifacts restore into the isolated object store,
- operational files restore into the temporary report directory,
- MLflow is reachable from the isolated API container,
- `GET /v1/health/live` returns successfully inside the isolated API container,
- `GET /v1/health/ready` returns successfully inside the isolated API container,
- registered model `baseline-classifier` exists,
- alias `champion` exists,
- the champion model can load through the readiness path,
- restored audit files are readable when included.

## Cleanup Behavior

By default, cleanup always runs in a `finally` block:

```powershell
docker compose -p <project-name> -f <temp-compose-file> down -v --remove-orphans
```

Then the temporary `tmp/restore-drills/<project-name>/` directory is removed.

`-KeepEnvironment` skips cleanup for debugging. Use it only when you intend to
inspect the temporary containers and volumes manually.

## Limitations

- Requires local Docker and the `modelops-api` and `modelops-mlflow` images.
- Tests local Docker restore mechanics, not cloud disaster recovery.
- Does not encrypt backups.
- Does not copy backups off-host.
- Does not validate long-term retention, RPO, RTO, or multi-region recovery.

Future production upgrades:

- scheduled restore drills in staging,
- encrypted off-host backup copies,
- restore metrics and audit events,
- database point-in-time recovery,
- object-storage replication validation,
- documented RPO/RTO targets and ownership.
