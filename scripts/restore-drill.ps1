[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$BackupPath,
    [switch]$KeepEnvironment
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Write-Section {
    param([string]$Title)
    Write-Host ""
    Write-Host "== $Title =="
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

function Wait-ForExec {
    param(
        [string]$Description,
        [scriptblock]$Command,
        [int]$Attempts = 60,
        [int]$DelaySeconds = 2
    )

    for ($attempt = 1; $attempt -le $Attempts; $attempt++) {
        try {
            & $Command
            if ($LASTEXITCODE -eq 0) {
                Write-Host "$Description succeeded."
                return
            }
        }
        catch {
            Write-Host "$Description waiting... attempt $attempt/$Attempts"
        }
        Start-Sleep -Seconds $DelaySeconds
    }

    throw "$Description did not become ready."
}

function Copy-IfPresent {
    param(
        [string]$Source,
        [string]$Destination
    )

    New-Item -ItemType Directory -Force -Path $Destination | Out-Null
    if (Test-Path $Source) {
        Copy-Item -Path (Join-Path $Source "*") -Destination $Destination -Recurse -Force -ErrorAction SilentlyContinue
    }
}

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $repoRoot
$env:PYTHONPATH = (Join-Path $repoRoot "src")
$resolvedBackupPath = Resolve-Path $BackupPath
$timestamp = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ").ToLowerInvariant()
$projectName = "modelops-restore-drill-$timestamp"
$drillRoot = Join-Path $repoRoot "tmp\restore-drills\$projectName"
$composePath = Join-Path $drillRoot "docker-compose.restore-drill.yml"
$reportsPath = Join-Path $drillRoot "reports"
$dataPath = Join-Path $drillRoot "data"
$configsPath = Join-Path $drillRoot "configs"
$reportsMount = $reportsPath.Replace("\", "/")
$dataMount = $dataPath.Replace("\", "/")
$configsMount = $configsPath.Replace("\", "/")
$postgresDump = Join-Path $resolvedBackupPath "postgres\mlflow-postgres.dump"
$minioArtifactsDir = Join-Path $resolvedBackupPath "minio\mlflow-artifacts"
$auditBackup = Join-Path $resolvedBackupPath "reports\audit"
$batchBackup = Join-Path $resolvedBackupPath "reports\batch_predictions"
$resourceNames = @(
    "${projectName}_postgres_data",
    "${projectName}_minio_data",
    "${projectName}_grafana-data"
)
$cleanupRequired = -not $KeepEnvironment

Write-Section "Restore Drill Safety"
Write-Host "Backup path: $resolvedBackupPath"
Write-Host "Project name: $projectName"
Write-Host "Temporary root: $drillRoot"
Write-Host "Keep environment: $KeepEnvironment"
Write-Host "Temporary volumes:"
$resourceNames | ForEach-Object { Write-Host "  $_" }

python -m modelops.backup.artifacts verify --backup-dir $resolvedBackupPath
python -m modelops.backup.artifacts check-restore-drill-resources `
    --project-name $projectName `
    --resource-names $resourceNames

if ($projectName -eq "modelops" -or $projectName.StartsWith("modelops_")) {
    throw "Restore drill refused unsafe Compose project name: $projectName"
}

New-Item -ItemType Directory -Force -Path $drillRoot, $reportsPath, $dataPath, $configsPath | Out-Null
Copy-Item -Path (Join-Path $repoRoot "configs\*") -Destination $configsPath -Recurse -Force
Copy-Item -Path (Join-Path $repoRoot "data\*") -Destination $dataPath -Recurse -Force -ErrorAction SilentlyContinue
Copy-IfPresent -Source $auditBackup -Destination (Join-Path $reportsPath "audit")
Copy-IfPresent -Source $batchBackup -Destination (Join-Path $reportsPath "batch_predictions")

@"
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_USER: modelops
      POSTGRES_PASSWORD: modelops
      POSTGRES_DB: mlflow
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U modelops -d mlflow"]
      interval: 5s
      timeout: 5s
      retries: 20

  minio:
    image: minio/minio:latest
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER: modelops
      MINIO_ROOT_PASSWORD: modelops123
    volumes:
      - minio_data:/data
    healthcheck:
      test: ["CMD", "mc", "ready", "local"]
      interval: 5s
      timeout: 5s
      retries: 20

  create-mlflow-bucket:
    image: minio/mc:latest
    depends_on:
      minio:
        condition: service_healthy
    entrypoint: >
      /bin/sh -c "
      sleep 2;
      mc alias set local http://minio:9000 modelops modelops123;
      mc mb -p local/mlflow-artifacts || true;
      mc anonymous set none local/mlflow-artifacts;
      exit 0;
      "

  mlflow:
    image: modelops-mlflow
    depends_on:
      postgres:
        condition: service_healthy
      create-mlflow-bucket:
        condition: service_completed_successfully
    environment:
      AWS_ACCESS_KEY_ID: modelops
      AWS_SECRET_ACCESS_KEY: modelops123
      AWS_DEFAULT_REGION: us-east-1
      MLFLOW_S3_ENDPOINT_URL: http://minio:9000
    command:
      - mlflow
      - server
      - --backend-store-uri
      - postgresql://modelops:modelops@postgres:5432/mlflow
      - --default-artifact-root
      - s3://mlflow-artifacts
      - --host
      - 0.0.0.0
      - --port
      - "5000"
      - --allowed-hosts
      - mlflow,localhost,127.0.0.1,0.0.0.0,mlflow:5000,localhost:5000,127.0.0.1:5000

  api:
    image: modelops-api
    depends_on:
      mlflow:
        condition: service_started
      minio:
        condition: service_healthy
    environment:
      APP_ENV: restore-drill
      APP_HOST: 0.0.0.0
      APP_PORT: "8000"
      LOG_LEVEL: INFO
      MLFLOW_TRACKING_URI: http://mlflow:5000
      MLFLOW_S3_ENDPOINT_URL: http://minio:9000
      AWS_ACCESS_KEY_ID: modelops
      AWS_SECRET_ACCESS_KEY: modelops123
      AWS_DEFAULT_REGION: us-east-1
      MODEL_NAME: baseline-classifier
      MODEL_ALIAS: champion
      MODELOPS_API_KEY: change-me-api-key
      MODELOPS_ADMIN_API_KEY: change-me-admin-key
      MODELOPS_RATE_LIMIT_ENABLED: "false"
      MODELOPS_AUDIT_LOG_ENABLED: "true"
      MODELOPS_AUDIT_LOG_PATH: reports/audit/audit-log.jsonl
      MODELOPS_AUDIT_LOG_MAX_BYTES: "5242880"
      MODELOPS_AUDIT_LOG_BACKUP_COUNT: "5"
      MODELOPS_MAX_BATCH_ROWS: "1000"
      MODELOPS_MAX_CSV_UPLOAD_BYTES: "1048576"
      MODELOPS_MAX_JSON_BODY_BYTES: "1048576"
      MODELOPS_DRIFT_PSI_THRESHOLD_LOW: "0.1"
      MODELOPS_DRIFT_PSI_THRESHOLD_HIGH: "0.25"
      MODELOPS_DRIFT_KS_P_VALUE_THRESHOLD: "0.05"
      MODELOPS_DRIFT_MIN_RECORDS: "20"
    volumes:
      - ${reportsMount}:/app/reports
      - ${dataMount}:/app/data
      - ${configsMount}:/app/configs
    healthcheck:
      test:
        [
          "CMD-SHELL",
          "python -c \"import urllib.request; urllib.request.urlopen('http://localhost:8000/v1/health/ready', timeout=2).read()\"",
        ]
      interval: 5s
      timeout: 5s
      retries: 20
      start_period: 10s

volumes:
  postgres_data:
  minio_data:
  grafana-data:
"@ | Set-Content -Path $composePath -Encoding UTF8

try {
    Write-Section "Start Isolated Restore Environment"
    Invoke-Native -Command {
        docker compose -p $projectName -f $composePath up -d postgres minio create-mlflow-bucket
    } -FailureMessage "Failed to start isolated storage services."

    Write-Section "Restore Data"
    if (-not (Test-Path $postgresDump -PathType Leaf)) {
        throw "PostgreSQL dump missing from backup."
    }
    if (-not (Test-Path $minioArtifactsDir -PathType Container)) {
        throw "MinIO artifacts missing from backup."
    }

    Invoke-Native -Command {
        docker compose -p $projectName -f $composePath cp $postgresDump postgres:/tmp/mlflow-postgres.dump
    } -FailureMessage "Failed to copy PostgreSQL dump into isolated container."
    Invoke-Native -Command {
        docker compose -p $projectName -f $composePath exec -T postgres pg_restore --clean --if-exists -U modelops -d mlflow /tmp/mlflow-postgres.dump
    } -FailureMessage "Failed to restore PostgreSQL dump in isolated container."
    Invoke-Native -Command {
        docker compose -p $projectName -f $composePath cp $minioArtifactsDir minio:/data/
    } -FailureMessage "Failed to restore MinIO artifacts in isolated container."

    Write-Section "Start MLflow And API"
    Invoke-Native -Command {
        docker compose -p $projectName -f $composePath up -d mlflow api
    } -FailureMessage "Failed to start isolated MLflow/API services."

    Write-Section "Readiness Checks"
    Wait-ForExec -Description "MLflow reachability" -Command {
        docker compose -p $projectName -f $composePath exec -T api python -c "import urllib.request; urllib.request.urlopen('http://mlflow:5000', timeout=3).read()"
    }
    Wait-ForExec -Description "API liveness" -Command {
        docker compose -p $projectName -f $composePath exec -T api python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/v1/health/live', timeout=3).read()"
    }
    Wait-ForExec -Description "API readiness" -Command {
        docker compose -p $projectName -f $composePath exec -T api python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/v1/health/ready', timeout=3).read()"
    }

    Write-Section "Registry Verification"
    Invoke-Native -Command {
        docker compose -p $projectName -f $composePath exec -T api python -c "import json, mlflow; from mlflow.tracking import MlflowClient; mlflow.set_tracking_uri('http://mlflow:5000'); client=MlflowClient(); client.get_registered_model('baseline-classifier'); versions=[{'version': v.version, 'aliases': list(getattr(v, 'aliases', []))} for v in client.search_model_versions() if v.name == 'baseline-classifier']; client.get_model_version_by_alias('baseline-classifier', 'champion'); print(json.dumps(versions))"
    } -FailureMessage "Restored MLflow registry check failed."
    Write-Host "Restored MLflow registry contains baseline-classifier and champion alias."

    Write-Section "Operational File Verification"
    python -m modelops.backup.artifacts verify --backup-dir $resolvedBackupPath
    $auditRestorePath = Join-Path $reportsPath "audit"
    if (Test-Path $auditRestorePath) {
        Get-ChildItem -Path $auditRestorePath -Recurse -File | ForEach-Object {
            [void](Get-Content -Path $_.FullName -Raw -ErrorAction Stop)
        }
        Write-Host "Restored audit files are readable."
    }
    else {
        Write-Host "No audit files were included in the backup."
    }

    Write-Section "Restore Drill Complete"
    Write-Host "Verified isolated restore for project: $projectName"
}
finally {
    if ($cleanupRequired) {
        Write-Section "Cleanup"
        docker compose -p $projectName -f $composePath down -v --remove-orphans
        if (Test-Path $drillRoot) {
            Remove-Item -LiteralPath $drillRoot -Recurse -Force
        }
        Write-Host "Removed temporary restore drill containers, network, volumes, and files."
    }
    else {
        Write-Host "Keeping restore drill environment for debugging: $projectName"
        Write-Host "Cleanup command: docker compose -p $projectName -f `"$composePath`" down -v --remove-orphans"
    }
}
