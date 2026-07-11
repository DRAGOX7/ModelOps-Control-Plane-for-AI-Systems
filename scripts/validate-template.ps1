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
        [string]$ProjectPath,
        [ValidateSet("tabular", "image")][string]$Modality
    )

    Invoke-Step "Validate generated CI workflow: $ProjectPath" {
        Assert-GeneratedCIWorkflow $ProjectPath $Modality
    }

    Invoke-Step "Install generated project: $ProjectPath" {
        Push-Location $ProjectPath
        try {
            & $python -m pip install --editable . --no-deps
        }
        finally {
            Pop-Location
        }
    }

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

    Invoke-Step "Run generated runtime smoke: $ProjectPath" {
        Push-Location $ProjectPath
        try {
            & $python scripts\ci_runtime_smoke.py --workload $Modality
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

function Assert-PathExists {
    param(
        [string]$Path
    )

    if (-not (Test-Path -LiteralPath $Path)) {
        throw "Expected generated path is missing: $Path"
    }
}

function Assert-PathAbsent {
    param(
        [string]$Path
    )

    if (Test-Path -LiteralPath $Path) {
        throw "Unsupported generated path must be absent: $Path"
    }
}

function Assert-FileContains {
    param(
        [string]$Path,
        [string[]]$ExpectedEntries
    )

    $content = Get-Content -LiteralPath $Path -Raw
    foreach ($expected in $ExpectedEntries) {
        if ($content -notmatch [regex]::Escape($expected)) {
            throw "Generated file is missing expected content '$expected': $Path"
        }
    }
}

function Assert-FileDoesNotContain {
    param(
        [string]$Path,
        [string[]]$UnexpectedEntries
    )

    $content = Get-Content -LiteralPath $Path -Raw
    foreach ($unexpected in $UnexpectedEntries) {
        if ($content -match [regex]::Escape($unexpected)) {
            throw "Generated file contains unsupported content '$unexpected': $Path"
        }
    }
}

function Assert-GeneratedCIWorkflow {
    param(
        [string]$ProjectPath,
        [ValidateSet("tabular", "image")][string]$Modality
    )

    $workflowPath = Join-Path $ProjectPath ".github\workflows\ci.yml"
    Assert-PathExists $workflowPath
    $workflow = Get-Content -LiteralPath $workflowPath -Raw
    Assert-FileContains $workflowPath @(
        "permissions:",
        "contents: read",
        "pull-requests: read",
        "quality:",
        "security:",
        "docker-build:",
        "runtime-smoke:",
        "fetch-depth: 0",
        "gitleaks/gitleaks-action@v3",
        "GITHUB_TOKEN:",
        "GITLEAKS_ENABLE_COMMENTS",
        "GITLEAKS_ENABLE_UPLOAD_ARTIFACT",
        "scripts/validate_workload_manifest.py",
        "scripts/ci_quality.py",
        "scripts/ci_runtime_smoke.py"
    )
    Assert-FileDoesNotContain $workflowPath @(
        "with: args",
        "GITLEAKS_LICENSE",
        "ACTIONS_ALLOW_USE_UNSECURE_NODE_VERSION",
        "continue-on-error"
    )
    Assert-PathExists (Join-Path $ProjectPath "scripts\validate_workload_manifest.py")
    Assert-PathExists (Join-Path $ProjectPath "scripts\ci_quality.py")
    Assert-PathExists (Join-Path $ProjectPath "scripts\ci_runtime_smoke.py")

    if ($Modality -eq "tabular") {
        Assert-FileContains (Join-Path $ProjectPath "scripts\ci_runtime_smoke.py") @(
            "/predict/batch",
            "/predict/batch/file"
        )
        Assert-FileDoesNotContain (Join-Path $ProjectPath "scripts\ci_runtime_smoke.py") @(
            "/predict/image",
            "red_dominant",
            "blue_dominant"
        )
    }
    else {
        Assert-FileContains (Join-Path $ProjectPath "scripts\ci_runtime_smoke.py") @(
            "/predict/image",
            "red_dominant",
            "blue_dominant"
        )
        Assert-FileDoesNotContain (Join-Path $ProjectPath "scripts\ci_runtime_smoke.py") @(
            "/predict/batch",
            "/predict/batch/file"
        )
    }
}

function Assert-GeneratedWorkloadPruning {
    param(
        [string]$ProjectPath,
        [string]$PackageName,
        [ValidateSet("tabular", "image")][string]$Modality
    )

    $packageRoot = Join-Path $ProjectPath "src\$PackageName"
    $pyprojectPath = Join-Path $ProjectPath "pyproject.toml"
    $routesPath = Join-Path $packageRoot "serving\routes.py"

    if ($Modality -eq "tabular") {
        Assert-PathExists (Join-Path $packageRoot "adapters\tabular.py")
        Assert-PathExists (Join-Path $packageRoot "serving\contracts\tabular.py")
        Assert-PathExists (Join-Path $packageRoot "monitoring\contracts\tabular.py")
        Assert-PathExists (Join-Path $packageRoot "tasks\tabular_classification")
        Assert-PathAbsent (Join-Path $packageRoot "adapters\image.py")
        Assert-PathAbsent (Join-Path $packageRoot "serving\contracts\image.py")
        Assert-PathAbsent (Join-Path $packageRoot "monitoring\contracts\image.py")
        Assert-PathAbsent (Join-Path $packageRoot "tasks\image_classification")
        Assert-FileContains $pyprojectPath @('"pandas"', '"scikit-learn"')
        Assert-FileDoesNotContain $pyprojectPath @('"onnx"', '"onnxruntime"', '"pillow"')
        Assert-FileContains $pyprojectPath @('"python-multipart"')
        Assert-FileContains $routesPath @('"/predict/batch"')
        Assert-FileDoesNotContain $routesPath @('"/predict/image"')
        return
    }

    Assert-PathExists (Join-Path $packageRoot "adapters\image.py")
    Assert-PathExists (Join-Path $packageRoot "serving\contracts\image.py")
    Assert-PathExists (Join-Path $packageRoot "monitoring\contracts\image.py")
    Assert-PathExists (Join-Path $packageRoot "tasks\image_classification\model_fixture.py")
    Assert-PathAbsent (Join-Path $packageRoot "adapters\tabular.py")
    Assert-PathAbsent (Join-Path $packageRoot "serving\contracts\tabular.py")
    Assert-PathAbsent (Join-Path $packageRoot "monitoring\contracts\tabular.py")
    Assert-PathAbsent (Join-Path $packageRoot "tasks\tabular_classification")
    Assert-FileContains $pyprojectPath @(
        '"onnx"', '"onnxruntime"', '"pillow"', '"python-multipart"'
    )
    Assert-FileDoesNotContain $pyprojectPath @('"pandas"', '"scikit-learn"')
    Assert-FileContains $routesPath @('"/predict/image"')
    Assert-FileDoesNotContain $routesPath @('"/predict/batch"')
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

    Invoke-Step "Validate tabular workload pruning" {
        Assert-GeneratedWorkloadPruning $tabularOutput "sentiment_modelops" "tabular"
    }

    Invoke-GeneratedChecks $tabularOutput "tabular"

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

    Invoke-Step "Validate image workload pruning" {
        Assert-GeneratedWorkloadPruning $imageOutput "image_modelops" "image"
    }

    Invoke-GeneratedChecks $imageOutput "image"

    Write-Host "Template validation passed: $output"
}
finally {
    if (-not $KeepOutput -and (Test-Path $output)) {
        Remove-Item -LiteralPath $output -Recurse -Force
    }
}
