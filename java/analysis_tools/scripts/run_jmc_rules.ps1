# Runs the REAL JDK Mission Control automated analysis (headless) over a set of
# JFR files, using the Adoptium JMC distribution's own jars and rule engine.
#
# Usage:
#   powershell -File tools\run_jmc_rules.ps1 -JmcHome <...>\jmc -OutFile <out.json> [-Files a.jfr,b.jfr,...]

param(
    [string]$JmcHome = "$env:LOCALAPPDATA\Temp\opencode\jmc\jmc",
    [string]$OutFile = "reports\v9_stage1\jmc_real_report.json",
    [string[]]$Files
)

$ErrorActionPreference = "Stop"
$java = "C:\Program Files\Java\jdk-24\bin\java.exe"

if (-not (Test-Path $JmcHome)) { throw "JMC home not found: $JmcHome" }
$plugins = Join-Path $JmcHome "plugins"
if (-not (Test-Path $plugins)) { throw "JMC plugins dir not found: $plugins" }

if (-not $Files -or $Files.Count -eq 0) {
    throw "No input files. Pass -Files <paths>."
}

$cp = (Get-ChildItem $plugins -Filter *.jar | ForEach-Object { $_.FullName }) -join ';'
Write-Output "JMC home : $JmcHome"
Write-Output "Jars     : $((Get-ChildItem $plugins -Filter *.jar).Count)"
Write-Output "Files    : $($Files.Count)"
Write-Output "Report class: org.openjdk.jmc.flightrecorder.rules.report.JfrRulesReport"

& $java -cp $cp org.openjdk.jmc.flightrecorder.rules.report.JfrRulesReport -format json -min ignore @Files |
    Set-Content -Encoding UTF8 $OutFile
Write-Output "exit=$LASTEXITCODE -> $OutFile ($((Get-Item $OutFile).Length) bytes)"
