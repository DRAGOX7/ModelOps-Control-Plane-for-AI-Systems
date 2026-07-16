# Backup And Restore

This project includes local PowerShell automation for backing up and restoring
the Docker Compose ModelOps stack. It is designed for a single-instance local or
simple staging environment.

This is not a replacement for managed database backups, object-storage
replication, encrypted off-host storage, or a full disaster recovery program.

## What Is Backed Up

`scripts/backup-modelops.ps1` creates a timestamped folder under `backups/`:

```text
backups/modelops-backup-YYYYMMDDTHHMMSSZ/
  manifest.json
  postgres/mlflow-postgres.dump
  minio/mlflow-artifacts/
  reports/audit/
  reports/batch_predictions/
```

Included data:

- PostgreSQL MLflow backend metadata using `pg_dump`.
- MinIO MLflow artifact bucket data copied from the local container.
- Local audit logs under `reports/audit/`.
- Local batch prediction reports under `reports/batch_predictions/`.

Excluded data:

- `.env`, `.env.local`, `.env.staging`, and other secret-bearing files.
- API keys, admin API keys, database passwords, and MinIO credentials.
- Source code.
- Virtual environments, local caches, and generated CI/security artifacts.

## Manifest And Integrity Checks

Every real backup writes `manifest.json` with:

- UTC timestamp.
- Relative artifact paths.
- File sizes.
- SHA-256 checksums.

Verify a backup before restore:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/verify-backup.ps1 `
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ
```

Verification fails with a non-zero exit code when:

- `manifest.json` is missing.
- a listed artifact is missing.
- a file size changed.
- a SHA-256 checksum does not match.

## Create A Backup

Start the stack components first:

```powershell
docker compose up -d postgres minio mlflow api
```

Preview the backup without writing files:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/backup-modelops.ps1 -DryRun
```

Create a backup:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/backup-modelops.ps1
```

The script prints the generated backup path and the verification command.

## Restore A Backup

Always verify first:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/verify-backup.ps1 `
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ
```

Preview restore operations without changing data:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/restore-modelops.ps1 `
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ `
  -DryRun
```

Run a real restore only after reviewing the target backup path:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/restore-modelops.ps1 `
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ `
  -ConfirmRestore
```

Safety behavior:

- Real restore is refused unless `-ConfirmRestore` is supplied.
- Checksums are verified before restore.
- Report files are copied back without deleting unrelated report data.
- MinIO artifacts are extracted back into `/data` without deleting unrelated
  objects.
- PostgreSQL restore uses `pg_restore --clean --if-exists` for objects included
  in the dump.

## Recovery Verification

After restore, verify the stack before using it:

```powershell
Invoke-RestMethod http://localhost:8000/v1/health/ready
```

Then confirm the MLflow champion model:

```powershell
$headers = @{ "X-API-Key" = "change-me-api-key" }
Invoke-RestMethod `
  -Uri http://localhost:8000/v1/models/current `
  -Headers $headers
```

Run a prediction smoke test or the local demo script:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/demo.ps1
```

## Isolated Restore Drill

Use the restore drill to prove a verified backup can restore into temporary
Docker volumes without touching the normal ModelOps stack:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/restore-drill.ps1 `
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ
```

The drill creates a unique Compose project named
`modelops-restore-drill-<timestamp>`, restores PostgreSQL and MinIO into
isolated volumes, starts MLflow and the API against the restored data, verifies
`/v1/health/live`, `/v1/health/ready`, MLflow reachability, the
`baseline-classifier` registered model, and the `champion` alias, then removes
temporary containers, networks, volumes, and files.

For debugging, keep the temporary environment:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/restore-drill.ps1 `
  -BackupPath backups/modelops-backup-YYYYMMDDTHHMMSSZ `
  -KeepEnvironment
```

See [restore-drill.md](restore-drill.md) for isolation details and limitations.

## Limitations

- Backups are local by default and are ignored by Git.
- Backups are not encrypted.
- Backups are not automatically copied off-host.
- The scripts assume Docker Compose service names from this repository.
- The restore process is suitable for this local prototype and simple staging
  plan, not a multi-region production disaster recovery process.

Future production upgrades:

- Encrypted backups.
- Off-host or object-storage backup copies.
- Scheduled backup jobs.
- Restore drills in staging.
- Backup retention policies.
- Database-native point-in-time recovery.
- Object-storage replication or lifecycle policies.
- Signed backup manifests or tamper-evident backup metadata.

## Single-VM Staging Backup Package

For Linux staging, use the Bash package under `deploy/staging/scripts/`:

```bash
deploy/staging/scripts/backup.sh --env-file=/opt/modelops/staging/.env.staging
deploy/staging/scripts/restore-check.sh --backup-path=/opt/modelops/staging/backups/modelops-staging-YYYYMMDDTHHMMSSZ
```

The package backs up PostgreSQL MLflow metadata, MinIO artifacts, audit JSONL,
and batch reports, then writes a checksum manifest. It excludes `.env` files,
credentials, passwords, source code, and Docker volumes. `restore-check.sh`
only verifies readability and checksums; it does not mutate the live stack.

For staging, optionally encrypt the archive with `age`. Keep the recipient or
private key separate from the backup destination:

```bash
deploy/staging/scripts/backup.sh \
  --env-file=/opt/modelops/staging/.env.staging \
  --encrypt --age-recipient="$MODELOPS_BACKUP_AGE_RECIPIENT"
deploy/staging/scripts/restore-check.sh \
  --backup-path=/opt/modelops/staging/backups/modelops-staging-...tar.gz.age
```

The encrypted path removes the plaintext backup directory after successful
encryption. If `age` is unavailable, the command fails rather than silently
creating an unencrypted result. Local encryption does not provide off-host
disaster recovery; use separate least-privilege remote storage and verify
object existence, retention, and restore readability.

Deployment rollback requires a verified recent backup unless an authorized emergency override is explicitly recorded. A release rollback does not imply a database schema downgrade; use the separate restore workflow for database recovery.
