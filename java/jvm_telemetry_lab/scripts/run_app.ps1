#requires -Version 5.1
<#
.SYNOPSIS
  Запуск одного приложения стенда на хосте.

.DESCRIPTION
  Поднимает приложение через `java -cp build\classes <Main>`, предварительно
  выставив переменные окружения LEAKLAB_*. JFR пишется в runs\<run_id>\app.jfr
  (если не задан -Jfr). Процесс работает до Ctrl+C или до /shutdown.

.EXAMPLE
  .\scripts\run_app.ps1 -Main apps.leak.Leak001 -Port 18080 -AutoStart
  .\scripts\run_app.ps1 -Main apps.benign.Benign001 -Port 18081 -Heap 512m -JvmArgs "-XX:+UseG1GC"
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Main,
    [int]$Port = 18080,
    [string]$RunId,
    [string]$Jfr,
    [string]$Heap,
    [string]$JvmArgs,
    [int]$SamplerMs = 1000,
    [switch]$AutoStart
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '_lab_common.ps1')

$root = Get-LabRoot -ScriptsDir $PSScriptRoot
$classes = Initialize-LabBuild -Root $root
$java = Get-LabJavaExe

if (-not $RunId -or $RunId -eq '') {
    $RunId = ('run_' + (Get-LabTimestamp))
}
if (-not $Jfr -or $Jfr -eq '') {
    $runDir = Join-Path $root ("runs\{0}" -f $RunId)
    New-Item -ItemType Directory -Force -Path $runDir | Out-Null
    $Jfr = Join-Path $runDir 'app.jfr'
}

$env:LEAKLAB_PORT = "$Port"
$env:LEAKLAB_JFR_FILE = $Jfr
$env:LEAKLAB_RUN_ID = $RunId
$env:LEAKLAB_SAMPLE_MS = "$SamplerMs"
$env:LEAKLAB_AUTO_START = if ($AutoStart) { 'true' } else { 'false' }

$jvm = @()
if ($Heap -and $Heap -ne '') { $jvm += "-Xmx$Heap" }
if ($JvmArgs -and $JvmArgs -ne '') { $jvm += ($JvmArgs -split '\s+') }

Write-Host "[run_app] main=$Main port=$Port run_id=$RunId"
Write-Host "[run_app] jfr=$Jfr"
Write-Host "[run_app] java $($jvm -join ' ') -cp $classes $Main"

& $java @jvm -cp $classes $Main
exit $LASTEXITCODE
