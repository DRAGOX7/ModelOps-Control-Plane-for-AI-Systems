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
$HttpAttemptTimeoutSeconds = 15
$HttpMaxAttempts = 4
$HttpInitialDelaySeconds = 2
$ReadinessMaxWaitSeconds = 150
$ReadinessPollSeconds = 5
$ReadinessAttemptTimeoutSeconds = 10
$TransientHttpStatuses = @(502, 503, 504)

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

function Get-HttpStatusCodeFromError {
    param(
        [object]$ErrorRecord
    )

    $response = $ErrorRecord.Exception.Response
    if ($null -eq $response) {
        return 0
    }
    $statusProperty = $response.PSObject.Properties["StatusCode"]
    if ($null -eq $statusProperty) {
        return 0
    }
    return [int]$statusProperty.Value
}

function Test-TransientModelOpsError {
    param(
        [int]$StatusCode = 0,
        [string]$Message = ""
    )

    if ($TransientHttpStatuses -contains $StatusCode) {
        return $true
    }

    return $Message -match "(?i)(timed out|timeout|connection refused|connection reset|actively refused|name or service not known|no such host|could not resolve|dns|underlying connection was closed|connection.*closed)"
}

function Get-TransientDelaySeconds {
    param(
        [int]$Attempt,
        [int]$InitialDelay = $HttpInitialDelaySeconds
    )

    return [Math]::Min(8, [int]([Math]::Pow(2, $Attempt - 1) * $InitialDelay))
}

function Invoke-ModelOpsRequest {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Uri,
        [ValidateSet("GET", "POST")]
        [string]$Method = "GET",
        [hashtable]$Headers = @{},
        [object]$Body = $null,
        [string]$ContentType = "",
        [int]$TimeoutSeconds = $HttpAttemptTimeoutSeconds,
        [int]$MaxAttempts = $HttpMaxAttempts,
        [int]$InitialDelaySeconds = $HttpInitialDelaySeconds,
        [int[]]$ExpectedStatusCodes = @(200)
    )

    if ($TimeoutSeconds -le 0 -or $MaxAttempts -le 0 -or $InitialDelaySeconds -lt 0) {
        throw "HTTP helper received invalid bounded retry settings."
    }

    $lastError = "no response"
    for ($attempt = 1; $attempt -le $MaxAttempts; $attempt++) {
        try {
            $requestParameters = @{
                Uri             = $Uri
                Method          = $Method
                Headers         = $Headers
                UseBasicParsing = $true
                TimeoutSec      = $TimeoutSeconds
            }
            if ($null -ne $Body) {
                $requestParameters.Body = $Body | ConvertTo-Json -Depth 20 -Compress
                $requestParameters.ContentType = if ([string]::IsNullOrWhiteSpace($ContentType)) {
                    "application/json"
                }
                else {
                    $ContentType
                }
            }

            $response = Invoke-WebRequest @requestParameters
            $statusCode = [int]$response.StatusCode
            if ($ExpectedStatusCodes -notcontains $statusCode) {
                $lastError = "Unexpected HTTP status $statusCode"
                if (-not (Test-TransientModelOpsError -StatusCode $statusCode)) {
                    throw "$lastError from $(Redact-Secrets $Uri)"
                }
                if ($attempt -ge $MaxAttempts) {
                    throw "$lastError from $(Redact-Secrets $Uri)"
                }
                $delaySeconds = Get-TransientDelaySeconds -Attempt $attempt -InitialDelay $InitialDelaySeconds
                Write-Host "Transient HTTP failure for $Method $(Redact-Secrets $Uri) (attempt $attempt/$MaxAttempts): $lastError. Retrying in ${delaySeconds}s."
                Start-Sleep -Seconds $delaySeconds
                continue
            }

            return [pscustomobject]@{
                StatusCode = $statusCode
                Content    = [string]$response.Content
            }
        }
        catch {
            $statusCode = Get-HttpStatusCodeFromError -ErrorRecord $_
            $lastError = Redact-Secrets $_.Exception.Message
            $isTransient = Test-TransientModelOpsError -StatusCode $statusCode -Message $lastError
            if (-not $isTransient -or $attempt -ge $MaxAttempts) {
                throw "HTTP $Method $(Redact-Secrets $Uri) failed after $attempt attempt(s): $lastError"
            }

            $delaySeconds = Get-TransientDelaySeconds -Attempt $attempt -InitialDelay $InitialDelaySeconds
            Write-Host "Transient HTTP failure for $Method $(Redact-Secrets $Uri) (attempt $attempt/$MaxAttempts): $lastError. Retrying in ${delaySeconds}s."
            Start-Sleep -Seconds $delaySeconds
        }
    }

    throw "HTTP $Method $(Redact-Secrets $Uri) failed after $MaxAttempts attempt(s): $lastError"
}

function Invoke-HttpStatus {
    param(
        [string]$Uri,
        [hashtable]$Headers = @{}
    )

    $response = Invoke-ModelOpsRequest -Uri $Uri -Headers $Headers
    return "HTTP $($response.StatusCode)"
}

function Invoke-JsonGet {
    param(
        [string]$Path,
        [hashtable]$Headers = @{}
    )

    $response = Invoke-ModelOpsRequest -Uri "$BaseUrl$Path" -Headers $Headers
    if ([string]::IsNullOrWhiteSpace($response.Content)) {
        return $null
    }
    return $response.Content | ConvertFrom-Json
}

function Invoke-JsonPost {
    param(
        [string]$Path,
        [object]$Body,
        [hashtable]$Headers = @{}
    )

    $response = Invoke-ModelOpsRequest `
        -Method POST `
        -Uri "$BaseUrl$Path" `
        -Headers $Headers `
        -Body $Body `
        -ContentType "application/json"
    if ([string]::IsNullOrWhiteSpace($response.Content)) {
        return $null
    }
    return $response.Content | ConvertFrom-Json
}

function Wait-ForStartupBarrier {
    $targets = @(
        [pscustomobject]@{ Key = "api_liveness"; Name = "API liveness"; Uri = "$BaseUrl/v1/health/live"; Kind = "http" }
        [pscustomobject]@{ Key = "api_readiness"; Name = "API readiness"; Uri = "$BaseUrl/v1/health/ready"; Kind = "http" }
        [pscustomobject]@{ Key = "api_health"; Name = "API container health"; Uri = ""; Kind = "container" }
        [pscustomobject]@{ Key = "mlflow"; Name = "MLflow"; Uri = "http://localhost:5000"; Kind = "http" }
        [pscustomobject]@{ Key = "prometheus"; Name = "Prometheus"; Uri = "http://localhost:9090/-/ready"; Kind = "http" }
        [pscustomobject]@{ Key = "grafana"; Name = "Grafana"; Uri = "http://localhost:3000/api/health"; Kind = "http" }
    )
    $ready = @{}
    $lastFailures = @{}
    $deadline = [DateTime]::UtcNow.AddSeconds($ReadinessMaxWaitSeconds)

    Write-Host "Waiting for bounded startup barrier (${ReadinessMaxWaitSeconds}s maximum)..."
    while ([DateTime]::UtcNow -lt $deadline) {
        foreach ($target in $targets) {
            if ($ready.ContainsKey($target.Key)) {
                continue
            }

            try {
                if ($target.Kind -eq "container") {
                    $health = docker inspect --format "{{.State.Health.Status}}" modelops-api 2>$null
                    if ($LASTEXITCODE -ne 0 -or $health -ne "healthy") {
                        throw "modelops-api health is $health"
                    }
                }
                else {
                    Invoke-ModelOpsRequest `
                        -Uri $target.Uri `
                        -TimeoutSeconds $ReadinessAttemptTimeoutSeconds `
                        -MaxAttempts 1 `
                        -InitialDelaySeconds 0 | Out-Null
                }
                $ready[$target.Key] = $true
                Write-Host "Startup barrier ready: $($target.Name)"
            }
            catch {
                $lastFailures[$target.Key] = Redact-Secrets $_.Exception.Message
            }
        }

        if ($ready.Count -eq $targets.Count) {
            Write-Host "Startup barrier passed."
            return @{}
        }

        $remaining = [int][Math]::Ceiling(($deadline - [DateTime]::UtcNow).TotalSeconds)
        if ($remaining -le 0) {
            break
        }
        Write-Host "Startup barrier waiting: $($ready.Count)/$($targets.Count) ready; ${remaining}s remaining."
        Start-Sleep -Seconds ([Math]::Min($ReadinessPollSeconds, $remaining))
    }

    foreach ($target in $targets) {
        if (-not $ready.ContainsKey($target.Key)) {
            $failure = if ($lastFailures.ContainsKey($target.Key)) {
                $lastFailures[$target.Key]
            }
            else {
                "no response before deadline"
            }
            Write-Host "Startup barrier failed: $($target.Name) - $failure"
        }
    }
    return @{
        api_liveness  = if (-not $ready.ContainsKey("api_liveness")) { $lastFailures["api_liveness"] } else { $null }
        api_readiness = if (-not $ready.ContainsKey("api_readiness")) { $lastFailures["api_readiness"] } else { $null }
        api_health    = if (-not $ready.ContainsKey("api_health")) { $lastFailures["api_health"] } else { $null }
        mlflow        = if (-not $ready.ContainsKey("mlflow")) { $lastFailures["mlflow"] } else { $null }
        prometheus    = if (-not $ready.ContainsKey("prometheus")) { $lastFailures["prometheus"] } else { $null }
        grafana       = if (-not $ready.ContainsKey("grafana")) { $lastFailures["grafana"] } else { $null }
    }
}

function Assert-StartupBarrierTarget {
    param(
        [string]$Key,
        [string]$Name
    )

    if ($startupBarrierFailures.ContainsKey($Key) -and $null -ne $startupBarrierFailures[$Key]) {
        throw "Startup barrier did not pass for $Name. Last failure: $($startupBarrierFailures[$Key])"
    }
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
$startupBarrierFailures = Wait-ForStartupBarrier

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
    Assert-StartupBarrierTarget -Key "api_health" -Name "API container health"
    $health = Invoke-NativeChecked -Command {
        docker inspect --format "{{.State.Health.Status}}" modelops-api
    } -FailureMessage "Could not inspect modelops-api health."
    if ($health -ne "healthy") {
        throw "modelops-api health is $health"
    }
    "healthy"
}

Invoke-SmokeCheck "API liveness" {
    Assert-StartupBarrierTarget -Key "api_liveness" -Name "API liveness"
    Invoke-HttpStatus -Uri "$BaseUrl/v1/health/live"
}

Invoke-SmokeCheck "API readiness" {
    Assert-StartupBarrierTarget -Key "api_readiness" -Name "API readiness"
    Invoke-HttpStatus -Uri "$BaseUrl/v1/health/ready"
}

Invoke-SmokeCheck "MLflow reachability" {
    Assert-StartupBarrierTarget -Key "mlflow" -Name "MLflow"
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
    Assert-StartupBarrierTarget -Key "prometheus" -Name "Prometheus"
    Invoke-HttpStatus -Uri "http://localhost:9090/-/ready"
}

Invoke-SmokeCheck "Grafana reachability" {
    Assert-StartupBarrierTarget -Key "grafana" -Name "Grafana"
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
