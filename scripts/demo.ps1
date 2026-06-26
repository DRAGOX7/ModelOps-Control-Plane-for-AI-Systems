param(
    [switch]$Train,
    [string]$RollbackVersion = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$ApiBaseUrl = "http://localhost:8000"
$ApiKey = if ($env:MODELOPS_API_KEY) { $env:MODELOPS_API_KEY } else { "change-me-api-key" }
$AdminApiKey = if ($env:MODELOPS_ADMIN_API_KEY) { $env:MODELOPS_ADMIN_API_KEY } else { "change-me-admin-key" }

function Write-Section {
    param([string]$Title)

    Write-Host ""
    Write-Host "== $Title ==" -ForegroundColor Cyan
}

function Invoke-CommandChecked {
    param(
        [string]$FilePath,
        [string[]]$Arguments
    )

    & $FilePath @Arguments

    if ($LASTEXITCODE -ne 0) {
        throw "Command failed with exit code ${LASTEXITCODE}: $FilePath $($Arguments -join ' ')"
    }
}

function Convert-ToPrettyJson {
    param([object]$Value)

    Write-Host ($Value | ConvertTo-Json -Depth 20)
}

function Invoke-JsonGet {
    param(
        [string]$Path,
        [string]$ApiKeyHeader = ""
    )

    $headers = @{}
    if ($ApiKeyHeader) {
        $headers["X-API-Key"] = $ApiKeyHeader
    }

    $response = Invoke-RestMethod -Method Get -Uri "$ApiBaseUrl$Path" -Headers $headers
    Convert-ToPrettyJson $response
    return $response
}

function Invoke-JsonPost {
    param(
        [string]$Path,
        [object]$Body = $null,
        [string]$ApiKeyHeader = ""
    )

    $headers = @{}
    if ($ApiKeyHeader) {
        $headers["X-API-Key"] = $ApiKeyHeader
    }

    if ($null -eq $Body) {
        $response = Invoke-RestMethod -Method Post -Uri "$ApiBaseUrl$Path" -Headers $headers
    }
    else {
        $jsonBody = $Body | ConvertTo-Json -Depth 20
        $response = Invoke-RestMethod `
            -Method Post `
            -Uri "$ApiBaseUrl$Path" `
            -ContentType "application/json" `
            -Headers $headers `
            -Body $jsonBody
    }

    Convert-ToPrettyJson $response
    return $response
}

function Wait-ForApi {
    $maxAttempts = 60

    for ($attempt = 1; $attempt -le $maxAttempts; $attempt++) {
        try {
            $health = Invoke-RestMethod -Method Get -Uri "$ApiBaseUrl/v1/health"

            if ($health.status -eq "ok") {
                Write-Host "API is ready."
                return
            }
        }
        catch {
            Write-Host "Waiting for API... attempt $attempt/$maxAttempts"
            Start-Sleep -Seconds 2
        }
    }

    throw "API did not become ready at $ApiBaseUrl/v1/health."
}

function Invoke-Trainer {
    Write-Section "Training and Champion Promotion"
    Write-Host "Running: docker compose run --rm trainer"
    Invoke-CommandChecked "docker" @("compose", "run", "--rm", "trainer")
}

function New-BreastCancerSample {
    return [ordered]@{
        "mean radius" = 17.99
        "mean texture" = 10.38
        "mean perimeter" = 122.8
        "mean area" = 1001.0
        "mean smoothness" = 0.1184
        "mean compactness" = 0.2776
        "mean concavity" = 0.3001
        "mean concave points" = 0.1471
        "mean symmetry" = 0.2419
        "mean fractal dimension" = 0.07871
        "radius error" = 1.095
        "texture error" = 0.9053
        "perimeter error" = 8.589
        "area error" = 153.4
        "smoothness error" = 0.006399
        "compactness error" = 0.04904
        "concavity error" = 0.05373
        "concave points error" = 0.01587
        "symmetry error" = 0.03003
        "fractal dimension error" = 0.006193
        "worst radius" = 25.38
        "worst texture" = 17.33
        "worst perimeter" = 184.6
        "worst area" = 2019.0
        "worst smoothness" = 0.1622
        "worst compactness" = 0.6656
        "worst concavity" = 0.7119
        "worst concave points" = 0.2654
        "worst symmetry" = 0.4601
        "worst fractal dimension" = 0.1189
    }
}

function Convert-SampleToCsvLine {
    param([System.Collections.Specialized.OrderedDictionary]$Sample)

    $values = foreach ($key in $Sample.Keys) {
        [string]$Sample[$key]
    }

    return $values -join ","
}

function New-DemoCsv {
    param(
        [System.Collections.Specialized.OrderedDictionary]$Sample,
        [string]$Path
    )

    $header = $Sample.Keys -join ","
    $row = Convert-SampleToCsvLine $Sample
    $secondRow = Convert-SampleToCsvLine $Sample

    Set-Content -Path $Path -Value @($header, $row, $secondRow) -Encoding UTF8
}

Write-Section "Docker Availability"
Invoke-CommandChecked "docker" @("--version")
Invoke-CommandChecked "docker" @("compose", "version")

Write-Section "Docker Compose Config"
Invoke-CommandChecked "docker" @("compose", "config")

Write-Section "Start API, Prometheus, and Grafana"
Invoke-CommandChecked "docker" @("compose", "up", "-d", "api", "prometheus", "grafana")
Wait-ForApi

if ($Train) {
    Invoke-Trainer
}

Write-Section "GET /v1/health"
Invoke-JsonGet "/v1/health" | Out-Null

Write-Section "GET /v1/metadata"
Invoke-JsonGet "/v1/metadata" | Out-Null

Write-Section "GET /v1/models/current"
Invoke-JsonGet "/v1/models/current" $ApiKey | Out-Null

Write-Section "GET /v1/models/versions"
Invoke-JsonGet "/v1/models/versions" $ApiKey | Out-Null

if ($RollbackVersion) {
    Write-Section "POST /v1/models/rollback"
    Write-Host "Rolling champion alias back to model version: $RollbackVersion"
    $rollbackPayload = @{
        target_version = $RollbackVersion
        reason = "Explicit demo rollback requested with -RollbackVersion."
        reload_after_rollback = $true
    }
    Invoke-JsonPost "/v1/models/rollback" $rollbackPayload $AdminApiKey | Out-Null
}

Write-Section "POST /v1/models/reload"
try {
    Invoke-JsonPost "/v1/models/reload" $null $AdminApiKey | Out-Null
}
catch {
    if ($Train) {
        throw
    }

    Write-Host "Champion model was not available. Running one-time trainer bootstrap."
    Write-Host "This registers a model version only because the demo cannot serve predictions without one."
    Invoke-Trainer
    Invoke-JsonPost "/v1/models/reload" $null $AdminApiKey | Out-Null
}

$sample = New-BreastCancerSample

Write-Section "POST /v1/predictions"
Invoke-JsonPost "/v1/predictions" $sample $ApiKey | Out-Null

Write-Section "POST /v1/predictions/batch"
$batchPayload = @{
    records = @(
        $sample
        $sample
    )
}
Invoke-JsonPost "/v1/predictions/batch" $batchPayload $ApiKey | Out-Null

Write-Section "POST /v1/predictions/batch/file"
$tempCsvPath = Join-Path ([System.IO.Path]::GetTempPath()) "modelops-demo-batch.csv"
New-DemoCsv -Sample $sample -Path $tempCsvPath
Write-Host "Uploading temporary CSV: $tempCsvPath"
Invoke-CommandChecked "curl.exe" @(
    "--fail",
    "--silent",
    "--show-error",
    "-H",
    "X-API-Key: $ApiKey",
    "-X",
    "POST",
    "-F",
    "file=@$tempCsvPath",
    "$ApiBaseUrl/v1/predictions/batch/file"
)

Write-Section "GET /v1/predictions/batch/history"
Invoke-JsonGet "/v1/predictions/batch/history" $ApiKey | Out-Null

Write-Section "GET /v1/monitoring/predictions/summary"
Invoke-JsonGet "/v1/monitoring/predictions/summary" $ApiKey | Out-Null

Write-Section "GET /v1/monitoring/drift/report"
Invoke-JsonGet "/v1/monitoring/drift/report" $ApiKey | Out-Null

Write-Section "GET /metrics/"
$metricsResponse = Invoke-WebRequest -Uri "$ApiBaseUrl/metrics/" -UseBasicParsing
Write-Host "Metrics status: $($metricsResponse.StatusCode)"
Write-Host ($metricsResponse.Content.Substring(0, [Math]::Min(500, $metricsResponse.Content.Length)))

Write-Section "Service URLs"
Write-Host "FastAPI docs: http://localhost:8000/docs"
Write-Host "MLflow:       http://localhost:5000"
Write-Host "MinIO:        http://localhost:9001"
Write-Host "Prometheus:   http://localhost:9090"
Write-Host "Grafana:      http://localhost:3000"

Write-Section "Cleanup"
Write-Host "The stack is still running."
Write-Host "To stop it without deleting volumes, run:"
Write-Host "docker compose down"
