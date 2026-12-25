#requires -Version 5.1
<#
.SYNOPSIS
  Сборка Java-исходников стенда (через Gradle, с 25.11.2026).

.DESCRIPTION
  Делегирует `gradle classes`. Раскладка вывода сохранена историческая:
  классы ложатся в build\classes (destinationDirectory в build.gradle),
  поэтому все скрипты стенда (`java -cp build\classes ...`) работают
  без изменений. Альтернатива — запуск gradle напрямую:
      gradle --console=plain classes
      .\gradlew.bat --console=plain classes

  Замечание о прежнем javac-скрипте: заметка «uses unchecked or unsafe
  operations» — не ошибка; теперь её печатает компилятор внутри Gradle.

.PARAMETER Clean
  `gradle clean classes`. ВНИМАНИЕ: Gradle-овский clean стирает весь
  build/, включая журналы build\*.log и офлайн-джарник
  build\testlibs\junit-*.jar (при необходимости jar восстановит
  tools\get_junit.ps1).

.EXAMPLE
  .\scripts\build.ps1
  .\scripts\build.ps1 -Clean
#>
[CmdletBinding()]
param(
    [switch]$Clean
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

# Порядок предпочтения: обёртка проекта (фиксирует версию) -> gradle из PATH.
$gradlew = Join-Path $root 'gradlew.bat'
if (Test-Path -LiteralPath $gradlew) {
    $gradleCmd = $gradlew
} else {
    $gradleCmd = (Get-Command gradle -ErrorAction Stop).Source
}

Write-Host "[build] Gradle: $gradleCmd"

# Нативный процесс пишет прогресс/предупреждения в stderr — в PS 5.1 при
# ErrorActionPreference='Stop' это ломает скрипт, поэтому вызов обёрнут.
$prev = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
try {
    if ($Clean) {
        & $gradleCmd -p $root --console=plain clean classes
    } else {
        & $gradleCmd -p $root --console=plain classes
    }
    $code = $LASTEXITCODE
} finally {
    $ErrorActionPreference = $prev
}

if ($code -ne 0) {
    Write-Host "[build] ОШИБКА: Gradle завершился с кодом $code"
    exit $code
}

$classes = @(Get-ChildItem -Path (Join-Path $root 'build\classes') -Recurse -Filter '*.class' -File -ErrorAction SilentlyContinue)
if ($classes.Count -eq 0) {
    Write-Host "[build] ОШИБКА: build\classes пуст после сборки"
    exit 1
}
Write-Host "[build] OK: классов = $($classes.Count)"
exit 0