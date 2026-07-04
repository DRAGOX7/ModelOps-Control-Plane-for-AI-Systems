[CmdletBinding()]
param(
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Write-Section {
    param([string]$Title)
    Write-Host ""
    Write-Host "== $Title =="
}

function Invoke-Step {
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

function Add-ArtifactFiles {
    param(
        [string]$Path,
        [System.Collections.Generic.List[string]]$Artifacts
    )

    if (Test-Path $Path -PathType Leaf) {
        $Artifacts.Add((Resolve-Path $Path).Path)
    }
    elseif (Test-Path $Path -PathType Container) {
        Get-ChildItem -Path $Path -Recurse -File | ForEach-Object {
            $Artifacts.Add($_.FullName)
        }
    }
}

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $repoRoot
$env:PYTHONPATH = (Join-Path $repoRoot "src")

$timestampForFolder = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
$timestampUtc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
$backupDir = Join-Path $repoRoot "backups\modelops-backup-$timestampForFolder"
$postgresDir = Join-Path $backupDir "postgres"
$minioDir = Join-Path $backupDir "minio"
$reportsDir = Join-Path $backupDir "reports"
$postgresDump = Join-Path $postgresDir "mlflow-postgres.dump"
$minioArtifactsDir = Join-Path $minioDir "mlflow-artifacts"
$postgresDb = Get-EnvOrDefault -Name "POSTGRES_DB" -Default "mlflow"
$postgresUser = Get-EnvOrDefault -Name "POSTGRES_USER" -Default "modelops"

Write-Section "Backup Plan"
Write-Host "Backup path: $backupDir"
Write-Host "Dry run: $DryRun"
Write-Host "Included: PostgreSQL MLflow metadata, MinIO MLflow artifacts, reports/audit, reports/batch_predictions"
Write-Host "Excluded: .env files, API keys, passwords, source code"

if (-not $DryRun) {
    New-Item -ItemType Directory -Force -Path $postgresDir, $minioDir, $reportsDir | Out-Null
}

Invoke-Step "Backing up PostgreSQL with pg_dump." {
    Invoke-Native -Command {
        docker compose exec -T postgres pg_dump -U $postgresUser -d $postgresDb -Fc -f /tmp/mlflow-postgres.dump
    } -FailureMessage "pg_dump failed."
    Invoke-Native -Command {
        docker cp modelops-postgres:/tmp/mlflow-postgres.dump $postgresDump
    } -FailureMessage "Failed to copy PostgreSQL dump from container."
    Invoke-Native -Command {
        docker compose exec -T postgres rm -f /tmp/mlflow-postgres.dump
    } -FailureMessage "Failed to remove temporary PostgreSQL dump from container."
}

Invoke-Step "Backing up MinIO MLflow artifacts." {
    Invoke-Native -Command {
        docker cp modelops-minio:/data/mlflow-artifacts $minioDir
    } -FailureMessage "Failed to copy MinIO MLflow artifacts from container."
}

Invoke-Step "Copying operational reports." {
    $auditSource = Join-Path $repoRoot "reports\audit"
    $batchSource = Join-Path $repoRoot "reports\batch_predictions"
    $auditTarget = Join-Path $reportsDir "audit"
    $batchTarget = Join-Path $reportsDir "batch_predictions"
    New-Item -ItemType Directory -Force -Path $auditTarget, $batchTarget | Out-Null

    if (Test-Path $auditSource) {
        Copy-Item -Path (Join-Path $auditSource "*") -Destination $auditTarget -Recurse -Force -ErrorAction SilentlyContinue
    }
    if (Test-Path $batchSource) {
        Copy-Item -Path (Join-Path $batchSource "*") -Destination $batchTarget -Recurse -Force -ErrorAction SilentlyContinue
    }
}

if ($DryRun) {
    Write-Section "Dry Run Complete"
    Write-Host "No backup files were created."
    exit 0
}

$artifacts = [System.Collections.Generic.List[string]]::new()
Add-ArtifactFiles -Path $postgresDump -Artifacts $artifacts
Add-ArtifactFiles -Path $minioArtifactsDir -Artifacts $artifacts
Add-ArtifactFiles -Path (Join-Path $reportsDir "audit") -Artifacts $artifacts
Add-ArtifactFiles -Path (Join-Path $reportsDir "batch_predictions") -Artifacts $artifacts

Write-Section "Manifest"
$artifactArgs = $artifacts.ToArray()
python -m modelops.backup.artifacts write-manifest `
    --backup-dir $backupDir `
    --timestamp-utc $timestampUtc `
    --files $artifactArgs

Write-Section "Backup Complete"
Write-Host "Backup created: $backupDir"
Write-Host "Verify with: powershell -ExecutionPolicy Bypass -File scripts/verify-backup.ps1 -BackupPath `"$backupDir`""
