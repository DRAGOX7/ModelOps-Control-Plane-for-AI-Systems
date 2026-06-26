param(
    [ValidateSet("smoke", "predictions")]
    [string]$Mode = "smoke",
    [string]$BaseUrl = "",
    [string]$ApiKey = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$resolvedBaseUrl = if ($BaseUrl) {
    $BaseUrl
}
elseif ($env:BASE_URL) {
    $env:BASE_URL
}
else {
    "http://localhost:8000"
}

$resolvedApiKey = if ($ApiKey) {
    $ApiKey
}
elseif ($env:API_KEY) {
    $env:API_KEY
}
elseif ($env:MODELOPS_API_KEY) {
    $env:MODELOPS_API_KEY
}
else {
    "change-me-api-key"
}

$scriptPath = switch ($Mode) {
    "smoke" { "tests/load/k6-smoke.js" }
    "predictions" { "tests/load/k6-predictions.js" }
}

Write-Host "Running k6 $Mode load test"
Write-Host "BASE_URL=$resolvedBaseUrl"
Write-Host "Script=$scriptPath"

$env:BASE_URL = $resolvedBaseUrl
$env:API_KEY = $resolvedApiKey

k6 run $scriptPath

if ($LASTEXITCODE -ne 0) {
    throw "k6 $Mode load test failed with exit code $LASTEXITCODE."
}
