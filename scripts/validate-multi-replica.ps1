param(
    [switch]$KeepEnvironment
)

$ErrorActionPreference = "Stop"
$projectName = "modelops-multi-replica"
$composeArgs = @("-p", $projectName, "-f", "docker-compose.yml", "-f", "docker-compose.multi-replica.yml")

try {
    New-Item -ItemType Directory -Force -Path "tmp/multi-replica-reports" | Out-Null
    docker compose @composeArgs config | Out-Null
    docker compose @composeArgs up -d postgres minio mlflow
    docker compose @composeArgs run --rm --build trainer
    docker compose @composeArgs up -d api-a api-b
    $env:MODELOPS_REPLICA_A_URL = "http://localhost:8000"
    $env:MODELOPS_REPLICA_B_URL = "http://localhost:8001"
    python scripts/validate_multi_replica.py
}
finally {
    if (-not $KeepEnvironment) {
        docker compose @composeArgs down --volumes --remove-orphans
    } else {
        Write-Host "Keeping isolated Compose project $projectName for debugging."
    }
}
