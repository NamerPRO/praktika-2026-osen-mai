#requires -Version 5.1
<#
.SYNOPSIS
  Запуск сценария с калиброванным профилем v10 (overlay + portable container proxy).

.DESCRIPTION
  Ставит LEAKLAB_PARAMS=catalog\calibration_v10.json,
  LEAKLAB_CONTAINER_LIMIT_MIB=1024, LEAKLAB_THREAD_STACK_MIB=1 и вызывает
  scripts\run_experiment.ps1 с теми же аргументами. По умолчанию — окно 1800 с,
  IdleSec 620, -Xmx512m.

.EXAMPLE
  .\scripts\run_v10_calibrated.ps1 -Scenario LEAK_005
  .\scripts\run_v10_calibrated.ps1 -Scenario LEAK_050 -Heap 1g
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Scenario,
    [int]$Port = 18080,
    [int]$DurationSec = 1800,
    [int]$IdleSec = 620,
    [string]$Out,
    [int]$SamplerMs = 1000,
    [string]$Heap = '512m',
    [string[]]$ExtraJvmArgs = @()
)

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$overlay = Join-Path $root 'catalog\calibration_v10.json'
if (-not (Test-Path $overlay)) {
    throw "calibration overlay not found: $overlay"
}
$env:LEAKLAB_PARAMS = $overlay
$env:LEAKLAB_CONTAINER_LIMIT_MIB = '1024'
$env:LEAKLAB_THREAD_STACK_MIB = '1'

& (Join-Path $PSScriptRoot 'run_experiment.ps1') `
    -Scenario $Scenario -Port $Port -DurationSec $DurationSec -IdleSec $IdleSec `
    -Out $Out -SamplerMs $SamplerMs -Heap $Heap -ExtraJvmArgs $ExtraJvmArgs
