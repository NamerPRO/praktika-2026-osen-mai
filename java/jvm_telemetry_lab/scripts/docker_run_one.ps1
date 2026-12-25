#requires -Version 5.1
<#
.SYNOPSIS
  Сборка образа и запуск ОДНОГО изолированного контейнера для заданного сценария.

.DESCRIPTION
  Шаги:
    1. (при -Build или отсутствии образа) docker build -t <Image> -f docker/Dockerfile .;
    2. docker run -d с лимитами памяти/CPU и пробросом HostPort -> 8080;
    3. ожидание готовности контейнера по http://127.0.0.1:<HostPort>/health;
    4. (при -DurationSec > 0) запуск хостового Collector против контейнера;
    5. остановка и удаление контейнера (если не задан -Keep).

.EXAMPLE
  .\scripts\docker_run_one.ps1 -Scenario LEAK_001 -HostPort 18080 -DurationSec 60
  .\scripts\docker_run_one.ps1 -Scenario BENIGN_006 -HostPort 18086 -DurationSec 45 -MemLimit 512m
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Scenario,
    [int]$HostPort = 18080,
    [string]$RunId,
    [int]$DurationSec = 60,
    [string]$MemLimit = '1g',
    [string]$Image = 'leaklab:latest',
    [string]$Cpus = '1.0',
    [switch]$Build,
    [switch]$Keep
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '_lab_common.ps1')

$root = Get-LabRoot -ScriptsDir $PSScriptRoot
$java = Get-LabJavaExe
$classes = Initialize-LabBuild -Root $root

$sc = Resolve-LabScenario -Scenario $Scenario -Root $root
if (-not $RunId -or $RunId -eq '') { $RunId = ('{0}_{1}' -f $sc.Id, (Get-LabTimestamp)) }

$imageExists = $false
try {
    $img = docker image inspect $Image 2>$null
    if ($LASTEXITCODE -eq 0) { $imageExists = $true }
}
catch { $imageExists = $false }

if ($Build -or -not $imageExists) {
    Write-Host "[docker] Сборка образа $Image ..."
    docker build -t $Image -f (Join-Path $root 'docker\Dockerfile') $root
    if ($LASTEXITCODE -ne 0) { throw "docker build завершился с кодом $LASTEXITCODE" }
}

$containerName = "leaklab-$RunId"
$runsHost = Join-Path $root 'runs'
New-Item -ItemType Directory -Force -Path $runsHost | Out-Null

# Каталог артефактов ЭТОГО прогона создаётся ДО docker run: он монтируется
# внутрь как /lab/runs, и приложение пишет JFR именно туда. Хостовый Collector
# читает тот же файл по хостовому пути (см. --jfr ниже): путь /lab/runs/...
# валиден только ВНУТРИ контейнера и с хоста не открывается.
$outDir = Join-Path $root ("runs\docker_{0}" -f $RunId)
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$containerJfr = "/lab/runs/docker_$RunId/app.jfr"
$hostJfr = Join-Path $outDir 'app.jfr'

Write-Host "[docker] Запуск контейнера $containerName (run_id=$RunId main=$($sc.Main))"
# --- 2. Запуск ------------------------------------------------------------
docker run -d --name $containerName `
    --memory $MemLimit --cpus $Cpus `
    -p "${HostPort}:8080" `
    -e "APP_MAIN=$($sc.Main)" `
    -e "LEAKLAB_PORT=8080" `
    -e "LEAKLAB_RUN_ID=$RunId" `
    -e "LEAKLAB_JFR_FILE=$containerJfr" `
    -e "LEAKLAB_AUTO_START=false" `
    -e "LEAKLAB_SAMPLE_MS=1000" `
    -v "${runsHost}:/lab/runs" `
    $Image | Out-Null
if ($LASTEXITCODE -ne 0) { throw "docker run завершился с кодом $LASTEXITCODE" }

$base = "http://127.0.0.1:$HostPort"
$exitCode = 0
try {
    # --- 3. Готовность ----------------------------------------------------
    Write-Host "[docker] Ожидание $base/health ..."
    if (-not (Wait-LabHealth -Base $base -TimeoutSec 120)) {
        Write-Host "[docker] ОШИБКА: контейнер не готов. Логи:"
        docker logs $containerName
        throw "контейнер не готов"
    }
    Write-Host "[docker] Контейнер готов."

    # --- 4. Сбор телеметрии с хоста --------------------------------------
    if ($DurationSec -gt 0) {
        # $outDir уже создан до запуска контейнера; JFR приложение пишет туда
        # же, поэтому Collector получает ХОСТОВЫЙ путь через --jfr.
        Write-Host "[docker] Сбор телеметрии $DurationSec с -> $outDir"
        & $java -cp $classes lab.telemetry.Collector `
            --port $HostPort --out $outDir --run-id $RunId --app-id $sc.Id `
            --jfr $hostJfr `
            --duration-sec $DurationSec --interval-ms 1000 --detect true --auto-start true
        $resultPath = Join-Path $outDir 'result.json'
        if (Test-Path -LiteralPath $resultPath) {
            & python (Join-Path $PSScriptRoot 'report_summary.py') --results $resultPath
        }
    }
    else {
        Write-Host "[docker] -DurationSec <= 0: сбор телеметрии пропущен."
    }
}
catch {
    Write-Host "[docker] ОШИБКА: $($_.Exception.Message)"
    $exitCode = 1
}
finally {
    if (-not $Keep) {
        Write-Host "[docker] Остановка и удаление $containerName"
        docker stop $containerName | Out-Null
        docker rm $containerName | Out-Null
    }
    else {
        Write-Host "[docker] -Keep: контейнер $containerName оставлен (docker stop $containerName для остановки)."
    }
}

exit $exitCode
