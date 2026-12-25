#requires -Version 5.1
<#
.SYNOPSIS
  Проверочный прогон репрезентативного набора сценариев с параллельным запуском.

.DESCRIPTION
  Для каждого сценария (ID из catalog/index.json) выполняется полный цикл:
  старт JVM -> (опционально прогрев) -> /scenario/start -> сбор телеметрии
  lab.telemetry.Collector -> детектор -> result.json.

  Прогоны изолированы: у каждого свой порт, свой каталог runs\verify_<ts>\<ID>
  и свой JVM-процесс. Число одновременных прогонов задаётся -Parallel.

  В конце пишется сводка reports\verify_<ts>\summary.{json,csv} и печатается
  таблица. Скрипт НЕ подменяет результаты: если прогон не дал result.json,
  это видно в сводке и в коде возврата.

.PARAMETER DurationSec
  Длительность записи телеметрии. Для полноценного G1 нужно >= 300 с после T_w;
  при 480 с и прогреве по умолчанию получается рабочий режим.

.PARAMETER IdleSec
  Прогрев JVM до начала записи (T_jvm^min = 600 с в Final2.md §4). При 0
  запись начинается сразу и warmup заведомо помечается WARMUP_UNCERTAIN.

.EXAMPLE
  .\scripts\verify.ps1 -DurationSec 60 -Parallel 2            # быстрая проверка конвейера
  .\scripts\verify.ps1 -DurationSec 480 -IdleSec 620 -Parallel 4
  .\scripts\verify.ps1 -Scenarios LEAK_001,BENIGN_001 -DurationSec 120 -Parallel 2
#>
[CmdletBinding()]
param(
    [string[]]$Scenarios = @(
        'LEAK_001', 'LEAK_014', 'LEAK_021', 'LEAK_025', 'LEAK_040',
        'LEAK_044', 'LEAK_050', 'LEAK_053', 'LEAK_057',
        'BENIGN_001', 'BENIGN_003', 'BENIGN_006', 'BENIGN_015',
        'BENIGN_017', 'BENIGN_020', 'BENIGN_023', 'BENIGN_032'
    ),
    [int]$DurationSec = 480,
    [int]$IdleSec = 0,
    [int]$Parallel = 6,
    [string]$Heap = '512m',
    [string]$ReportsDir = '',
    [int]$BasePort = 18100
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '_lab_common.ps1')

# При запуске через `powershell -File ... -Scenarios A,B` массив приходит одной
# строкой; поддерживаем и это, и обычную передачу массивом. Раскрываем вручную
# (без `@(конвейер | ...)`, который в PS 5.1 может вложить массив).
$scenarioList = New-Object System.Collections.Generic.List[string]
foreach ($item in $Scenarios) {
    foreach ($part in ([string]$item -split ',')) {
        $trimmed = $part.Trim()
        if ($trimmed -ne '') { $scenarioList.Add($trimmed) }
    }
}
$Scenarios = $scenarioList.ToArray()
if ($Scenarios.Count -eq 0) { throw 'Не задано ни одного сценария.' }

$root = Get-LabRoot -ScriptsDir $PSScriptRoot
$stamp = Get-LabTimestamp
$runRoot = Join-Path $root ("runs\verify_{0}" -f $stamp)
if (-not $ReportsDir -or $ReportsDir -eq '') {
    $ReportsDir = Join-Path $root ("reports\verify_{0}" -f $stamp)
}
New-Item -ItemType Directory -Force -Path $runRoot | Out-Null
New-Item -ItemType Directory -Force -Path $ReportsDir | Out-Null

if ($Parallel -lt 1) { $Parallel = 1 }

Write-Host "[verify] Корень прогонов: $runRoot"
Write-Host "[verify] Сводка:        $ReportsDir"
Write-Host "[verify] Сценариев:     $($Scenarios.Count), параллельно: $Parallel, запись: $DurationSec с, прогрев: $IdleSec с"

# Сборка один раз до запуска заданий (задания только используют build\classes).
& (Join-Path $PSScriptRoot 'build.ps1')
if ($LASTEXITCODE -ne 0) { throw "build.ps1 завершился с кодом $LASTEXITCODE" }

$queue = [System.Collections.Queue]::new()
foreach ($s in $Scenarios) { $queue.Enqueue($s) }

$active = @()
$results = @()
$portCursor = 0

while ($queue.Count -gt 0 -or $active.Count -gt 0) {
    while ($queue.Count -gt 0 -and $active.Count -lt $Parallel) {
        $scenario = [string]$queue.Dequeue()
        $port = $BasePort + $portCursor
        $portCursor++
        $outDir = Join-Path $runRoot $scenario

        $job = Start-Job -ScriptBlock {
            param($rootDir, $sc, $p, $dur, $idle, $heap, $out)
            & (Join-Path $rootDir 'scripts\run_experiment.ps1') `
                -Scenario $sc -Port $p -DurationSec $dur -IdleSec $idle `
                -Heap $heap -Out $out
            exit $LASTEXITCODE
        } -ArgumentList $root, $scenario, $port, $DurationSec, $IdleSec, $Heap, $outDir

        $active += [pscustomobject]@{
            Scenario = $scenario
            Port     = $port
            Out      = $outDir
            Job      = $job
        }
        Write-Host ("[verify] + {0} (port {1})" -f $scenario, $port)
    }

    Start-Sleep -Seconds 2
    $finished = @($active | Where-Object { $_.Job.State -in @('Completed', 'Failed', 'Stopped') })
    foreach ($item in $finished) {
        $jobId = $item.Job.Id
        $state = $item.Job.State
        Write-Host ("[verify] - {0}: {1}" -f $item.Scenario, $state)
        Receive-Job -Job $item.Job -ErrorAction Continue | Write-Host
        Remove-Job -Job $item.Job -Force

        $resultPath = Join-Path $item.Out 'result.json'
        $results += [pscustomobject]@{
            scenario   = $item.Scenario
            state      = $state
            resultPath = if (Test-Path -LiteralPath $resultPath) { $resultPath } else { $null }
        }
        $active = @($active | Where-Object { $_.Job.Id -ne $jobId })
    }
}

# Сводка по result.json — тем же Python-хелпером, что и в ручных прогонах.
$resultFiles = @($results | Where-Object { $_.resultPath } | ForEach-Object { $_.resultPath })
if ($resultFiles.Count -gt 0) {
    & python (Join-Path $PSScriptRoot 'report_summary.py') --results $resultFiles --out-dir $ReportsDir
}
else {
    Write-Host "[verify] Ни одного result.json не получено."
}

$missing = @($results | Where-Object { -not $_.resultPath })
Write-Host ""
Write-Host ("[verify] Прогонов: {0}, с результатом: {1}, без результата: {2}" -f $results.Count, $resultFiles.Count, $missing.Count)
foreach ($m in $missing) {
    Write-Host ("  ! {0}: {1} (см. {2})" -f $m.scenario, $m.state, $m.out)
}
Write-Host "[verify] Артефакты: $runRoot"
Write-Host "[verify] Сводка:    $ReportsDir"

if ($missing.Count -gt 0 -or $results.Count -eq 0) { exit 1 }
exit 0