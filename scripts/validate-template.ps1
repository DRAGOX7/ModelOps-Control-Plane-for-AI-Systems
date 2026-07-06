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

function Invoke-GeneratedChecks {
    param(
        [string]$ProjectPath
    )

    Invoke-Step "Run ruff format: $ProjectPath" {
        Push-Location $ProjectPath
        try {
            & $python -m ruff format .
        }
        finally {
            Pop-Location
        }
    }

    Invoke-Step "Run ruff check: $ProjectPath" {
        Push-Location $ProjectPath
        try {
            & $python -m ruff check .
        }
        finally {
            Pop-Location
        }
    }

    Invoke-Step "Run ruff format check: $ProjectPath" {
        Push-Location $ProjectPath
        try {
            & $python -m ruff format --check .
        }
        finally {
            Pop-Location
        }
    }

    Invoke-Step "Run pytest: $ProjectPath" {
        Push-Location $ProjectPath
        try {
            & $python -m pytest
        }
        finally {
            Pop-Location
        }
    }

    Invoke-Step "Run mypy: $ProjectPath" {
        Push-Location $ProjectPath
        try {
            & $python -m mypy src tests
        }
        finally {
            Pop-Location
        }
    }

    Invoke-Step "Validate Docker Compose config: $ProjectPath" {
        Push-Location $ProjectPath
        try {
            docker compose config | Out-Null
        }
        finally {
            Pop-Location
        }
    }
}

function Assert-ManifestContains {
    param(
        [string]$ProjectPath,
        [string[]]$ExpectedEntries
    )

    $manifestPath = Join-Path $ProjectPath "configs\workload.yaml"
    if (-not (Test-Path $manifestPath)) {
        throw "Missing workload manifest: $manifestPath"
    }
    $manifest = Get-Content -Raw $manifestPath
    foreach ($expected in $ExpectedEntries) {
        if ($manifest -notmatch [regex]::Escape($expected)) {
            throw "Workload manifest is missing expected entry: $expected"
        }
    }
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
    $tabularOutput = Join-Path $output "tabular"
    $imageOutput = Join-Path $output "image"

    Invoke-Step "Generate supported tabular project" {
        & $python -m copier copy $templatePath $tabularOutput --defaults `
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

    Invoke-Step "Validate tabular workload manifest" {
        Assert-ManifestContains $tabularOutput @(
            "name: tabular_classification",
            "modality: tabular",
            "task_type: classification",
            "model_adapter: tabular_classification",
            "serving_contract: tabular_classification",
            "monitoring_contract: tabular_classification"
        )
    }

    Invoke-GeneratedChecks $tabularOutput

    Invoke-Step "Generate supported image ONNX project" {
        & $python -m copier copy $templatePath $imageOutput --defaults `
            --data project_name="Image ModelOps Validation" `
            --data project_slug="image-modelops-validation" `
            --data package_name="image_modelops" `
            --data app_name="image-modelops-api" `
            --data model_name="image-classifier" `
            --data model_alias="champion" `
            --data task_modality="image" `
            --data task_type="classification" `
            --data model_framework="onnx" `
            --data serving_mode="synchronous" `
            --data hardware_target="cpu" `
            --data target_column="label" `
            --data positive_class_label="red_dominant" `
            --data negative_class_label="blue_dominant" `
            --data enable_json_batch=false `
            --data enable_file_batch=false `
            --data enable_drift_monitoring=true
    }

    Invoke-Step "Validate image workload manifest" {
        Assert-ManifestContains $imageOutput @(
            "name: image_classification",
            "modality: image",
            "task_type: classification",
            "model_adapter: image_classification",
            "serving_contract: image_classification",
            "monitoring_contract: image_classification",
            "framework: onnx",
            "json_batch: false",
            "file_batch: false"
        )
    }

    Invoke-GeneratedChecks $imageOutput

    Write-Host "Template validation passed: $output"
}
finally {
    if (-not $KeepOutput -and (Test-Path $output)) {
        Remove-Item -LiteralPath $output -Recurse -Force
    }
}
