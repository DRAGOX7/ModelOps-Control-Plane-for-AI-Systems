[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$BackupPath,
    [switch]$DryRun,
    [switch]$ConfirmRestore
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Write-Section {
    param([string]$Title)
    Write-Host ""
    Write-Host "== $Title =="
}

function Get-EnvOrDefault {
    param(
        [string]$Name,
        [string]$Default
    )

    $value = [Environment]::GetEnvironmentVariable($Name)
    if ([string]::IsNullOrWhiteSpace($value)) {
        return $Default
    }
    return $value
}

function Invoke-RestoreStep {
    param(
        [string]$Description,
        [scriptblock]$Action
    )

    Write-Host $Description
    if ($DryRun) {
        Write-Host "[DRY RUN] Skipped."
        return
    }

    & $Action
}

function Invoke-Native {
    param(
        [scriptblock]$Command,
        [string]$FailureMessage
    )

    & $Command
    if ($LASTEXITCODE -ne 0) {
        throw $FailureMessage
    }
}

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $repoRoot
$env:PYTHONPATH = (Join-Path $repoRoot "src")
$resolvedBackupPath = Resolve-Path $BackupPath
$postgresDb = Get-EnvOrDefault -Name "POSTGRES_DB" -Default "mlflow"
$postgresUser = Get-EnvOrDefault -Name "POSTGRES_USER" -Default "modelops"
$postgresDump = Join-Path $resolvedBackupPath "postgres\mlflow-postgres.dump"
$minioArtifactsDir = Join-Path $resolvedBackupPath "minio\mlflow-artifacts"
$auditBackup = Join-Path $resolvedBackupPath "reports\audit"
$batchBackup = Join-Path $resolvedBackupPath "reports\batch_predictions"

Write-Section "Restore Safety Check"
Write-Host "Backup path: $resolvedBackupPath"
Write-Host "Dry run: $DryRun"
Write-Host "Confirm restore: $ConfirmRestore"

python -m modelops.backup.artifacts verify --backup-dir $resolvedBackupPath

if (-not $DryRun -and -not $ConfirmRestore) {
    throw "Real restore refused. Re-run with -ConfirmRestore after reviewing the backup path."
}

Write-Host "Restore will not delete unrelated report files or unrelated MinIO objects."
Write-Host "PostgreSQL restore uses pg_restore --clean --if-exists for objects included in the dump."

Invoke-RestoreStep "Restoring PostgreSQL MLflow metadata." {
    if (-not (Test-Path $postgresDump -PathType Leaf)) {
        throw "PostgreSQL dump missing from backup."
    }
    Invoke-Native -Command {
        docker cp $postgresDump modelops-postgres:/tmp/mlflow-postgres.dump
    } -FailureMessage "Failed to copy PostgreSQL dump into container."
    Invoke-Native -Command {
        docker compose exec -T postgres pg_restore --clean --if-exists -U $postgresUser -d $postgresDb /tmp/mlflow-postgres.dump
    } -FailureMessage "PostgreSQL restore failed."
    Invoke-Native -Command {
        docker compose exec -T postgres rm -f /tmp/mlflow-postgres.dump
    } -FailureMessage "Failed to remove temporary PostgreSQL restore file."
}

Invoke-RestoreStep "Restoring MinIO MLflow artifacts." {
    if (-not (Test-Path $minioArtifactsDir -PathType Container)) {
        throw "MinIO artifact directory missing from backup."
    }
    Invoke-Native -Command {
        docker cp $minioArtifactsDir modelops-minio:/data/
    } -FailureMessage "Failed to restore MinIO MLflow artifacts."
}

Invoke-RestoreStep "Restoring operational reports without deleting unrelated data." {
    $auditTarget = Join-Path $repoRoot "reports\audit"
    $batchTarget = Join-Path $repoRoot "reports\batch_predictions"
    New-Item -ItemType Directory -Force -Path $auditTarget, $batchTarget | Out-Null

    if (Test-Path $auditBackup) {
        Copy-Item -Path (Join-Path $auditBackup "*") -Destination $auditTarget -Recurse -Force -ErrorAction SilentlyContinue
    }
    if (Test-Path $batchBackup) {
        Copy-Item -Path (Join-Path $batchBackup "*") -Destination $batchTarget -Recurse -Force -ErrorAction SilentlyContinue
    }
}

Write-Section "Restore Complete"
if ($DryRun) {
    Write-Host "Dry run completed. No data was restored."
}
else {
    Write-Host "Restore completed. Verify /v1/health/ready and the MLflow champion model before resuming traffic."
}
