#requires -Version 5.1
<#
.SYNOPSIS
  Reproduce LOADPROOF V3 from frozen raw runs inside CANDIDATE_FINAL_MODEL_1\repro.
.DESCRIPTION
  Layout:
    repro\workspace\ml-research\...  - code, data, models, reports
    repro\proof\runs\v10_batches\... - frozen raw runs, Java sources, scripts
  Runs the three Python steps used for the frozen snapshot. Writes only inside
  repro\workspace\ml-research; top-level models/docs/checksums stay untouched.
  Use -Python to point at a Python environment created from requirements-lock.txt.
#>
[CmdletBinding()]
param(
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$ReproRoot = $PSScriptRoot
$WorkspaceDir = Join-Path $ReproRoot "workspace"
$ProofDir = Join-Path $ReproRoot "proof"

if (-not (Test-Path (Join-Path $WorkspaceDir "ml-research\experiments"))) {
    throw "workspace/ml-research/experiments not found under $ReproRoot"
}
if (-not (Test-Path (Join-Path $ProofDir "runs\v10_batches"))) {
    throw "proof/runs/v10_batches not found under $ReproRoot"
}

Write-Host "[repro] WorkDir = $WorkspaceDir"
Write-Host "[repro] Proof   = $ProofDir"
Write-Host "[repro] Python  = $Python"
$env:PYTHONIOENCODING = "utf-8"

$steps = @(
    "ml-research\experiments\build_loadmatched_all91_features_20261223.py",
    "ml-research\experiments\loadproof_v3_20261223.py",
    "ml-research\experiments\eval_loadproof_v3_on_heldout59_20261223.py"
)
foreach ($s in $steps) {
    Write-Host "[repro] >>> $s"
    Push-Location $WorkspaceDir
    try {
        & $Python -X utf8 $s
        if ($LASTEXITCODE -ne 0) { throw "Step failed rc=$LASTEXITCODE : $s" }
    } finally {
        Pop-Location
    }
}
Write-Host "[repro] DONE. Expected held-out59: CatBoost F1 0.897 / ROC 0.957; RF F1 0.931 / ROC 0.960."
