[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$BackupPath
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $repoRoot
$env:PYTHONPATH = (Join-Path $repoRoot "src")
$resolvedBackupPath = Resolve-Path $BackupPath

Write-Host ""
Write-Host "== Verify Backup =="
Write-Host "Backup path: $resolvedBackupPath"

python -m modelops.backup.artifacts verify --backup-dir $resolvedBackupPath

Write-Host "Backup verification passed."
