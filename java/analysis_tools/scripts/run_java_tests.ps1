#!/usr/bin/env pwsh
# Сборка Java-исходников стенда и запуск unit-тестов JUnit 5 — через Gradle
# (с 25.11.2026; прежний вариант компилировал javac-ом и гонял консольную
# обёртку junit-platform-console-standalone).
#
# Использование:
#   pwsh -File tools/run_java_tests.ps1
#
# Эквивалент прямой команды:
#   gradle --console=plain test
#
# Требования: Gradle 9.9+ (или обёртка ./gradlew), доступ к Maven Central
# для junit-jupiter 5.11.4 (офлайн-запас: build/testlibs/*.jar +
# tools/get_junit.ps1 возвращает прежний способ запуска).
#
# -SkipCompile сохранён для совместимости вызовов: Gradle инкрементален,
# лишняя компиляция не произойдёт.

[CmdletBinding()]
param(
    [string]$Root = "",
    [switch]$SkipCompile
)

$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($Root)) {
    $Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
}

if (-not (Test-Path (Join-Path $Root 'build.gradle'))) {
    throw "Не найден build.gradle в $Root"
}

$gradlew = Join-Path $Root 'gradlew.bat'
if (Test-Path -LiteralPath $gradlew) {
    $gradleCmd = $gradlew
} else {
    $gradleCmd = (Get-Command gradle -ErrorAction Stop).Source
}

Write-Host "== Gradle: $gradleCmd =="
Write-Host "== gradle test (JUnit Platform, 95 тестов) =="

# Нативный вывод Gradle в stderr не должен ронять скрипт в PS 5.1.
$prev = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
try {
    & $gradleCmd -p $Root --console=plain test
    $code = $LASTEXITCODE
} finally {
    $ErrorActionPreference = $prev
}

if ($code -ne 0) {
    Write-Host ""
    Write-Host "Java-тесты: СБОИ (код $code); отчёт: $Root\build\reports\tests\test\index.html"
    exit $code
}

# Сводка из JUnit-XML — та же цифра, что раньше печатала консольная обёртка.
$resultsDir = Join-Path $Root 'build\test-results\test'
$tests = 0
$failures = 0
foreach ($f in @(Get-ChildItem -Path $resultsDir -Filter '*.xml' -ErrorAction SilentlyContinue)) {
    try {
        $d = [xml](Get-Content -LiteralPath $f.FullName -Raw)
        $tests += [int]$d.testsuite.tests
        $failures += [int]$d.testsuite.failures + [int]$d.testsuite.errors
    } catch {
        # повреждённый XML не должен ронять сводку
    }
}
Write-Host ""
Write-Host ("Java-тесты: {0} тестов, {1} сбоев" -f $tests, $failures)
if ($failures -gt 0) {
    Write-Host "Java-тесты: СБОИ"
    exit 1
}
if ($tests -eq 0) {
    Write-Host "Java-тесты: НЕ НАЙДЕНЫ результаты в $resultsDir"
    exit 1
}
Write-Host "Java-тесты: УСПЕХ"