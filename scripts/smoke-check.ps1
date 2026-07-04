[CmdletBinding()]
param(
    [string]$BaseUrl = "http://localhost:8000",
    [string]$ApiKey = "change-me-api-key",
    [string]$AdminApiKey = "change-me-admin-key",
    [string]$BackupPath = "",
    [switch]$JsonOutput,
    [switch]$SkipPrediction
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $repoRoot
$env:PYTHONPATH = (Join-Path $repoRoot "src")

$results = [System.Collections.Generic.List[object]]::new()
$secretValues = @($ApiKey, $AdminApiKey) | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }

function Redact-Secrets {
    param([string]$Value)

    $redacted = $Value
    foreach ($secret in $secretValues) {
        if (-not [string]::IsNullOrWhiteSpace($secret)) {
            $redacted = $redacted.Replace($secret, "[REDACTED]")
        }
    }
    return $redacted
}

function Add-SmokeResult {
    param(
        [string]$Name,
        [bool]$Passed,
        [string]$Message = ""
    )

    $results.Add([pscustomobject]@{
        name = $Name
        passed = $Passed
        message = (Redact-Secrets $Message)
    })
}

function Invoke-SmokeCheck {
    param(
        [string]$Name,
        [scriptblock]$Action
    )

    try {
        $message = & $Action
        if ([string]::IsNullOrWhiteSpace($message)) {
            $message = "ok"
        }
        Add-SmokeResult -Name $Name -Passed $true -Message $message
    }
    catch {
        Add-SmokeResult -Name $Name -Passed $false -Message $_.Exception.Message
    }
}

function Invoke-NativeChecked {
    param(
        [scriptblock]$Command,
        [string]$FailureMessage
    )

    $output = & $Command
    if ($LASTEXITCODE -ne 0) {
        throw $FailureMessage
    }
    return $output
}

function Invoke-HttpStatus {
    param(
        [string]$Uri,
        [hashtable]$Headers = @{}
    )

    $response = Invoke-WebRequest -Uri $Uri -Headers $Headers -UseBasicParsing -TimeoutSec 10
    if ($response.StatusCode -lt 200 -or $response.StatusCode -ge 300) {
        throw "Unexpected HTTP status $($response.StatusCode) from $Uri"
    }
    return "HTTP $($response.StatusCode)"
}

function Invoke-JsonGet {
    param(
        [string]$Path,
        [hashtable]$Headers = @{}
    )

    return Invoke-RestMethod -Method Get -Uri "$BaseUrl$Path" -Headers $Headers -TimeoutSec 10
}

function Invoke-JsonPost {
    param(
        [string]$Path,
        [object]$Body,
        [hashtable]$Headers = @{}
    )

    $jsonBody = $Body | ConvertTo-Json -Depth 20
    return Invoke-RestMethod `
        -Method Post `
        -Uri "$BaseUrl$Path" `
        -ContentType "application/json" `
        -Headers $Headers `
        -Body $jsonBody `
        -TimeoutSec 20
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

$apiHeaders = @{ "X-API-Key" = $ApiKey }
$adminHeaders = @{ "X-API-Key" = $AdminApiKey }
$requiredServices = @("api", "postgres", "minio", "mlflow", "prometheus", "grafana")

Invoke-SmokeCheck "Docker daemon" {
    Invoke-NativeChecked -Command { docker info --format "{{.ServerVersion}}" } -FailureMessage "Docker daemon is unavailable."
}

Invoke-SmokeCheck "Required Compose containers" {
    $runningServices = Invoke-NativeChecked -Command {
        docker compose ps --services --status running
    } -FailureMessage "Could not inspect Docker Compose services."
    $missing = $requiredServices | Where-Object { $runningServices -notcontains $_ }
    if (@($missing).Count -gt 0) {
        throw "Missing running service(s): $($missing -join ', ')"
    }
    "running: $($requiredServices -join ', ')"
}

Invoke-SmokeCheck "API container health" {
    $health = Invoke-NativeChecked -Command {
        docker inspect --format "{{.State.Health.Status}}" modelops-api
    } -FailureMessage "Could not inspect modelops-api health."
    if ($health -ne "healthy") {
        throw "modelops-api health is $health"
    }
    "healthy"
}

Invoke-SmokeCheck "API liveness" {
    Invoke-HttpStatus -Uri "$BaseUrl/v1/health/live"
}

Invoke-SmokeCheck "API readiness" {
    Invoke-HttpStatus -Uri "$BaseUrl/v1/health/ready"
}

Invoke-SmokeCheck "MLflow reachability" {
    Invoke-HttpStatus -Uri "http://localhost:5000"
}

Invoke-SmokeCheck "Registered model" {
    $versions = Invoke-JsonGet -Path "/v1/models/versions" -Headers $apiHeaders
    if ($versions.model_name -ne "baseline-classifier") {
        throw "Unexpected model name: $($versions.model_name)"
    }
    if ($versions.versions.Count -lt 1) {
        throw "No registered model versions returned."
    }
    "baseline-classifier versions=$($versions.versions.Count)"
}

Invoke-SmokeCheck "Champion alias" {
    $currentModel = Invoke-JsonGet -Path "/v1/models/current" -Headers $apiHeaders
    if ($currentModel.model_name -ne "baseline-classifier") {
        throw "Unexpected model name: $($currentModel.model_name)"
    }
    if ($currentModel.model_alias -ne "champion") {
        throw "Unexpected model alias: $($currentModel.model_alias)"
    }
    "baseline-classifier@champion"
}

if (-not $SkipPrediction) {
    Invoke-SmokeCheck "Authenticated prediction" {
        $prediction = Invoke-JsonPost `
            -Path "/v1/predictions" `
            -Body (New-BreastCancerSample) `
            -Headers $apiHeaders
        if ($null -eq $prediction.prediction_label) {
            throw "Prediction response did not include prediction_label."
        }
        "prediction_label=$($prediction.prediction_label)"
    }
}

Invoke-SmokeCheck "Prometheus reachability" {
    Invoke-HttpStatus -Uri "http://localhost:9090/-/ready"
}

Invoke-SmokeCheck "Grafana reachability" {
    Invoke-HttpStatus -Uri "http://localhost:3000/api/health"
}

Invoke-SmokeCheck "Audit endpoint" {
    $events = Invoke-JsonGet -Path "/v1/audit/events?limit=1" -Headers $adminHeaders
    if ($null -eq $events) {
        throw "Audit endpoint returned no response."
    }
    "reachable"
}

if (-not [string]::IsNullOrWhiteSpace($BackupPath)) {
    Invoke-SmokeCheck "Backup manifest" {
        Invoke-NativeChecked -Command {
            python -m modelops.backup.artifacts verify --backup-dir $BackupPath
        } -FailureMessage "Backup manifest verification failed."
    }
}

$failed = @($results | Where-Object { $_.passed -eq $false }).Count
$passed = $results.Count - $failed
$summary = [ordered]@{
    overall_status = if ($failed -eq 0) { "PASS" } else { "FAIL" }
    passed = $passed
    failed = $failed
    total = $results.Count
}

if ($JsonOutput) {
    [ordered]@{
        summary = $summary
        checks = $results
    } | ConvertTo-Json -Depth 10
}
else {
    foreach ($result in $results) {
        $status = if ($result.passed) { "PASS" } else { "FAIL" }
        Write-Host "$status $($result.name) - $($result.message)"
    }
    Write-Host "SUMMARY $($summary.overall_status) passed=$passed failed=$failed total=$($results.Count)"
}

if ($failed -gt 0) {
    exit 1
}

exit 0
