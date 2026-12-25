#requires -Version 5.1
<#
  Общие функции скриптов стенда. Подключается через dot-source:
      . (Join-Path $PSScriptRoot '_lab_common.ps1')
  Все функции принимают -Root (корень репозитория) явно, чтобы не зависеть
  от того, какой скрипт был вызван.
#>

function Get-LabRoot {
    param([Parameter(Mandatory = $true)][string]$ScriptsDir)
    return (Split-Path -Parent $ScriptsDir)
}

function Get-LabClassesDir {
    param([Parameter(Mandatory = $true)][string]$Root)
    return (Join-Path $Root 'build\classes')
}

# Гарантирует, что project скомпилирован; при отсутствии build\classes запускает build.ps1.
function Initialize-LabBuild {
    param(
        [Parameter(Mandatory = $true)][string]$Root,
        [switch]$Force
    )
    $classes = Get-LabClassesDir -Root $Root
    if ($Force -or -not (Test-Path -LiteralPath $classes)) {
        Write-Host "[lab] Сборка проекта (build.ps1)..."
        & (Join-Path $Root 'scripts\build.ps1')
        if ($LASTEXITCODE -ne 0) { throw "build.ps1 завершился с кодом $LASTEXITCODE" }
    }
    if (-not (Test-Path -LiteralPath $classes)) {
        throw "Каталог классов не найден после сборки: $classes"
    }
    return $classes
}

# Разрешает сценарий: либо ID из catalog\index.json (LEAK_001), либо главный класс
# (apps.leak.Leak001). Возвращает объект { Id, Main, Type, Class }.
function Resolve-LabScenario {
    param(
        [Parameter(Mandatory = $true)][string]$Scenario,
        [Parameter(Mandatory = $true)][string]$Root
    )
    $scenarioId = ([string]$Scenario).Trim()
    $indexPath = Join-Path $Root 'catalog\index.json'
    $index = @()
    if (Test-Path -LiteralPath $indexPath) {
        # ВАЖНО: нельзя писать `@(Get-Content ... | ConvertFrom-Json)`. В Windows
        # PowerShell 5.1 такая запись вкладывает результат: вместо Object[N]
        # получается Object[1], единственный элемент которого — Object[N].
        # Тогда Where-Object прокидывает весь массив как один элемент, и все
        # поля «размножаются». Читаем в переменную и нормализуем в плоский массив.
        $raw = Get-Content -Raw -LiteralPath $indexPath
        if ($raw -and $raw.Trim().Length -gt 0) {
            $parsed = ConvertFrom-Json $raw
            if ($null -ne $parsed) {
                $index = @($parsed)
                if ($index.Count -eq 1 -and $index[0] -is [System.Array]) {
                    $index = @($index[0])
                }
            }
        }
    }

    # Линейный поиск с явным приведением типов: гарантирует скалярные поля
    # (никакого member-enumeration) и не зависит от поведения Where-Object.
    $hit = $null
    foreach ($row in $index) {
        if ([string]$row.scenario_id -eq $scenarioId) { $hit = $row; break }
    }
    if ($null -eq $hit) {
        foreach ($row in $index) {
            if ([string]$row.entrypoint -eq $scenarioId) { $hit = $row; break }
        }
    }

    if ($null -ne $hit) {
        return [pscustomobject]@{
            Id    = [string]$hit.scenario_id
            Main  = [string]$hit.entrypoint
            Type  = [string]$hit.scenario_type
            Class = [string]$hit.scenario_class
        }
    }

    if ($scenarioId -match '\.') {
        # Похоже на полное имя класса — используем как есть.
        $short = ($scenarioId -split '\.')[-1]
        return [pscustomobject]@{ Id = $short; Main = $scenarioId; Type = 'unknown'; Class = 'unknown' }
    }

    throw "Сценарий '$Scenario' не найден в catalog\index.json (укажите ID или главный класс)."
}

function Get-LabJavaExe {
    # Предпочитаем «настоящий» java.exe, а не launcher-шим javapath\java.exe:
    # шим запускает JVM дочерним процессом, из-за чего при принудительном
    # завершении (Stop-Process) реальный JVM может остаться висеть.
    if ($env:JAVA_HOME) {
        $candidate = Join-Path $env:JAVA_HOME 'bin\java.exe'
        if (Test-Path -LiteralPath $candidate) { return $candidate }
    }
    $shim = (Get-Command java -ErrorAction Stop).Source
    $jdkHome = $null
    $prevEap = $ErrorActionPreference
    try {
        # java -version пишет в stderr; при ErrorActionPreference='Stop' это
        # превратилось бы в terminating error, поэтому временно 'Continue'.
        $ErrorActionPreference = 'Continue'
        $props = (& $shim -XshowSettings:properties -version 2>&1) -join "`n"
        $m = [regex]::Match($props, 'java\.home\s*=\s*(.+?)\s*(\r?\n|$)')
        if ($m.Success) { $jdkHome = $m.Groups[1].Value.Trim() }
    }
    catch {
        $jdkHome = $null
    }
    finally {
        $ErrorActionPreference = $prevEap
    }
    if ($jdkHome) {
        $real = Join-Path $jdkHome 'bin\java.exe'
        if (Test-Path -LiteralPath $real) { return $real }
    }
    return $shim
}

# Ожидание готовности приложения по /health.
function Wait-LabHealth {
    param(
        [Parameter(Mandatory = $true)][string]$Base,
        [int]$TimeoutSec = 90
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        try {
            $h = Invoke-RestMethod -Uri "$Base/health" -TimeoutSec 5 -ErrorAction Stop
            if ($h.ready) { return $true }
        }
        catch {
            # приложение ещё не поднялось
        }
        Start-Sleep -Milliseconds 500
    }
    return $false
}

# Освобождение TCP-порта, если на нём висит процесс (best-effort).
function Get-LabTimestamp {
    return (Get-Date).ToString('yyyyMMdd_HHmmss')
}
