#requires -Version 5.1
<#
.SYNOPSIS
  Сквозной прогон ОДНОГО приложения на хосте: запуск -> старт сценария ->
  сбор телеметрии -> детектор -> вердикт.

.DESCRIPTION
  Шаги:
    1. проверить/выполнить сборку;
    2. запустить приложение в фоне (java -cp build\classes <Main>);
    3. дождаться готовности по /health;
    4. POST /scenario/start;
    5. прогнать lab.telemetry.Collector --detect true за -DurationSec;
    6. напечатать вердикт из result.json (разбор — Python-хелпером);
    7. остановить приложение через /shutdown.

.EXAMPLE
  .\scripts\run_experiment.ps1 -Scenario LEAK_001 -Port 18080 -DurationSec 60
  .\scripts\run_experiment.ps1 -Scenario apps.benign.Benign006 -DurationSec 45
  .\scripts\run_experiment.ps1 -Scenario LEAK_001 -DurationSec 480 -IdleSec 620
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Scenario,
    [int]$Port = 18080,
    [int]$DurationSec = 60,
    [int]$IdleSec = 0,
    [string]$Out,
    [int]$SamplerMs = 1000,
    [string]$Heap = '512m',
    [string[]]$ExtraJvmArgs = @()
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '_lab_common.ps1')

$root = Get-LabRoot -ScriptsDir $PSScriptRoot
$java = Get-LabJavaExe
$classes = Initialize-LabBuild -Root $root

$sc = Resolve-LabScenario -Scenario $Scenario -Root $root
Write-Host "[exp] Сценарий: $($sc.Id) ($($sc.Class)) main=$($sc.Main)"

$runId = ('{0}_{1}' -f $sc.Id, (Get-LabTimestamp))
if (-not $Out -or $Out -eq '') {
    $Out = Join-Path $root ("runs\{0}" -f $runId)
}
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$jfr = Join-Path $Out 'app.jfr'
$appOut = Join-Path $Out 'app.out.log'
$appErr = Join-Path $Out 'app.err.log'

# --- 2. Запуск приложения в фоне ------------------------------------------
$jvm = @()
if ($Heap -and $Heap -ne '') { $jvm += "-Xmx$Heap" }
if ($ExtraJvmArgs.Count -gt 0) { $jvm += $ExtraJvmArgs }

$env:LEAKLAB_PORT = "$Port"
$env:LEAKLAB_JFR_FILE = $jfr
$env:LEAKLAB_RUN_ID = $runId
$env:LEAKLAB_SAMPLE_MS = "$SamplerMs"
$env:LEAKLAB_AUTO_START = 'false'

$appArgs = $jvm + @('-cp', $classes, $sc.Main)
Write-Host "[exp] Запуск: java $($appArgs -join ' ')"
$app = Start-Process -FilePath $java -ArgumentList $appArgs -PassThru `
    -RedirectStandardOutput $appOut -RedirectStandardError $appErr

$base = "http://127.0.0.1:$Port"
$exitCode = 1
try {
    # --- 3. Готовность ----------------------------------------------------
    Write-Host "[exp] Ожидание готовности $base/health ..."
    if (-not (Wait-LabHealth -Base $base -TimeoutSec 90)) {
        Write-Host "[exp] ОШИБКА: приложение не поднялось. stderr: $appErr"
        throw "приложение не готово (см. $appErr)"
    }
    Write-Host "[exp] Готово."

    if ($IdleSec -gt 0) {
        # Прогрев JVM до начала записи: T_w по §4 опирается на T_jvm^min = 600 с.
        # Спим «с контролем»: если процесс приложения исчез (внешняя остановка,
        # нехватка памяти, аварийное завершение), прогон должен упасть СРАЗУ с
        # кодом выхода, а не через 620 с с невнятным «соединение отклонено».
        Write-Host "[exp] Прогрев JVM $IdleSec с без нагрузки (сценарий ещё не запущен) ..."
        $idleEnd = (Get-Date).AddSeconds($IdleSec)
        while ((Get-Date) -lt $idleEnd) {
            $dead = $false
            try { $dead = [bool]$app.HasExited } catch { $dead = $true }
            if ($dead) {
                $code = 'n/a'
                try { $code = $app.ExitCode } catch { }
                Write-Host "[exp] ОШИБКА: приложение завершилось во время прогрева (exit code=$code)"
                throw ("приложение завершилось во время прогрева, exit code=$code")
            }
            $remain = [int][Math]::Ceiling(($idleEnd - (Get-Date)).TotalSeconds)
            if ($remain -le 0) { break }
            Start-Sleep -Seconds ([Math]::Min(10, $remain))
        }
        $dead = $false
        try { $dead = [bool]$app.HasExited } catch { $dead = $true }
        if ($dead) {
            $code = 'n/a'
            try { $code = $app.ExitCode } catch { }
            Write-Host "[exp] ОШИБКА: приложение завершилось во время прогрева (exit code=$code)"
            throw ("приложение завершилось во время прогрева, exit code=$code")
        }
    }

    # Перед стартом сценария убеждаемся, что приложение действительно отвечает.
    if (-not (Wait-LabHealth -Base $base -TimeoutSec 10)) {
        throw "приложение не отвечает на $base/health перед стартом сценария"
    }

    # --- 4. Старт сценария ------------------------------------------------
    Invoke-RestMethod -Uri "$base/scenario/start" -Method Post -TimeoutSec 10 | Out-Null
    Write-Host "[exp] Сценарий запущен, сбор телеметрии $DurationSec с ..."

    # --- 5. Сбор телеметрии + детектор -----------------------------------
    # Сборщик запускается отдельным процессом с ограниченной кучей и
    # перенаправленными потоками: предупреждения JVM в stderr (например,
    # os::commit_memory при нехватке памяти) не должны превращаться в
    # завершающую ошибку PowerShell 5.1 (NativeCommandError) и обрывать прогон.
    $collectorJvm = @('-Xmx2g')
    $collectorArgs = $collectorJvm + @('-cp', $classes, 'lab.telemetry.Collector',
        '--port', "$Port", '--out', $Out, '--run-id', $runId, '--app-id', $sc.Id,
        '--duration-sec', "$DurationSec", '--interval-ms', '1000',
        '--detect', 'true', '--auto-start', 'false')
    $collectorOut = Join-Path $Out 'collector.out.log'
    $collectorErr = Join-Path $Out 'collector.err.log'
    $col = Start-Process -FilePath $java -ArgumentList $collectorArgs -PassThru -NoNewWindow `
        -RedirectStandardOutput $collectorOut -RedirectStandardError $collectorErr
    # WaitForExit(ms) (а не Wait-Process) — иначе у процесса с перенаправленным
    # выводом ExitCode остаётся $null.
    $exited = $col.WaitForExit(($DurationSec + 300) * 1000)
    if (-not $exited) {
        Stop-Process -Id $col.Id -Force -ErrorAction SilentlyContinue
        $collectorCode = -1
    }
    else {
        $collectorCode = $col.ExitCode
    }
    if ($collectorCode -ne 0) {
        Write-Host "[exp] ПРЕДУПРЕЖДЕНИЕ: Collector завершился с кодом $collectorCode (см. $collectorErr)"
    }

    # --- 6. Вердикт -------------------------------------------------------
    $resultPath = Join-Path $Out 'result.json'
    if (Test-Path -LiteralPath $resultPath) {
        $summaryPy = Join-Path $PSScriptRoot 'report_summary.py'
        & python $summaryPy --results $resultPath
        $exitCode = 0
    }
    else {
        Write-Host "[exp] ОШИБКА: result.json не создан ($resultPath)"
        $exitCode = 2
    }

    # --- 6a. Здоровье приложения (health-gate, EXPERIMENT-1.md §5) ---------
    # Сценарий обязан выполнять заявленную benign/leak-нагрузку без сбоев
    # обработки: счётчик request_errors отдаёт приложение в /state. Прогон с
    # ошибками ПОМЕЧАЕТСЯ невалидным явно (код 3), result.json сохраняется —
    # итоговое решение о валидности принимает отчёт, молча не выбрасываем.
    try {
        $st = Invoke-RestMethod -Uri "$base/state" -Method Get -TimeoutSec 10
        $errCount = [long]$st.request_errors
        $reqTotal = [long]$st.requests_total
        if ($errCount -gt 0) {
            Write-Host ("[exp] ЗДОРОВЬЕ ПРИЛОЖЕНИЯ: ОШИБКИ request_errors={0}/{1} — прогон ПОМЕЧЕН НЕВАЛИДНЫМ" -f $errCount, $reqTotal)
            if ($exitCode -eq 0) { $exitCode = 3 }
        }
        else {
            Write-Host ("[exp] ЗДОРОВЬЕ ПРИЛОЖЕНИЯ: OK (request_errors=0/{0})" -f $reqTotal)
        }
    }
    catch {
        Write-Host "[exp] ЗДОРОВЬЕ ПРИЛОЖЕНИЯ: НЕ ПРОВЕРЕНО ($($_.Exception.Message))"
    }
}
finally {
    # --- 7. Остановка -----------------------------------------------------
    try {
        Invoke-RestMethod -Uri "$base/shutdown" -Method Post -TimeoutSec 10 | Out-Null
        Write-Host "[exp] Отправлен /shutdown."
    }
    catch {
        Write-Host "[exp] /shutdown недоступен: $($_.Exception.Message)"
    }
    try {
        if (-not $app.HasExited) { Wait-Process -Id $app.Id -Timeout 15 -ErrorAction SilentlyContinue }
    }
    catch { }
    if ($app -and -not $app.HasExited) {
        Write-Host "[exp] Принудительное завершение процесса $($app.Id)"
        Stop-Process -Id $app.Id -Force -ErrorAction SilentlyContinue
    }
    Write-Host "[exp] Артефакты: $Out"
}

exit $exitCode

