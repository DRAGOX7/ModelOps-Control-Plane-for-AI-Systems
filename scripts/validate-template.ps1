param(
    [string]$OutputPath = "tmp/template-validation",
    [switch]$KeepOutput
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

function Invoke-Step {
    param(
        [string]$Name,
        [scriptblock]$Script
    )

    Write-Host "== $Name =="
    & $Script
}

$repoRoot = Split-Path -Parent $PSScriptRoot
$templatePath = Join-Path $repoRoot "templates\ai-modelops-template"
$output = Join-Path $repoRoot $OutputPath
$python = Join-Path $repoRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    $python = "python"
}

if (Test-Path $output) {
    Remove-Item -LiteralPath $output -Recurse -Force
}

try {
    Invoke-Step "Generate supported tabular project" {
        & $python -m copier copy $templatePath $output --defaults `
            --data project_name="Sentiment ModelOps Validation" `
            --data project_slug="sentiment-modelops-validation" `
            --data package_name="sentiment_modelops" `
            --data app_name="sentiment-modelops-api" `
            --data model_name="sentiment-classifier" `
            --data model_alias="champion" `
            --data task_modality="tabular" `
            --data task_type="classification" `
            --data model_framework="sklearn" `
            --data serving_mode="synchronous" `
            --data hardware_target="cpu" `
            --data target_column="label" `
            --data positive_class_label="positive" `
            --data negative_class_label="negative"
    }

    Invoke-Step "Validate workload manifest" {
        $manifestPath = Join-Path $output "configs\workload.yaml"
        if (-not (Test-Path $manifestPath)) {
            throw "Missing workload manifest: $manifestPath"
        }
        $manifest = Get-Content -Raw $manifestPath
        foreach ($expected in @(
            "name: tabular_classification",
            "modality: tabular",
            "task_type: classification",
            "model_adapter: tabular_classification",
            "serving_contract: tabular_classification",
            "monitoring_contract: tabular_classification"
        )) {
            if ($manifest -notmatch [regex]::Escape($expected)) {
                throw "Workload manifest is missing expected entry: $expected"
            }
        }
    }

    Invoke-Step "Run ruff check" {
        Push-Location $output
        try {
            & $python -m ruff check .
        }
        finally {
            Pop-Location
        }
    }

    Invoke-Step "Run ruff format check" {
        Push-Location $output
        try {
            & $python -m ruff format --check .
        }
        finally {
            Pop-Location
        }
    }

    Invoke-Step "Run pytest" {
        Push-Location $output
        try {
            & $python -m pytest
        }
        finally {
            Pop-Location
        }
    }

    Invoke-Step "Run mypy" {
        Push-Location $output
        try {
            & $python -m mypy src tests
        }
        finally {
            Pop-Location
        }
    }

    Invoke-Step "Validate Docker Compose config" {
        Push-Location $output
        try {
            docker compose config | Out-Null
        }
        finally {
            Pop-Location
        }
    }

    Write-Host "Template validation passed: $output"
}
finally {
    if (-not $KeepOutput -and (Test-Path $output)) {
        Remove-Item -LiteralPath $output -Recurse -Force
    }
}
