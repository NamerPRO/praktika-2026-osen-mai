$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$java  = "C:\Program Files\Java\jdk-24\bin\java.exe"
$javac = "C:\Program Files\Java\jdk-24\bin\javac.exe"
$jcmd  = "C:\Program Files\Java\jdk-24\bin\jcmd.exe"
$jfr   = "C:\Program Files\Java\jdk-24\bin\jfr.exe"

New-Item -ItemType Directory -Force -Path (Join-Path $root "build\probetools") | Out-Null
& $javac -d (Join-Path $root "build\probetools") (Join-Path $root "tools\ChainApp.java")
if ($LASTEXITCODE -ne 0) { Write-Output "COMPILE FAILED"; exit 1 }

$out = Join-Path $root "build\chain_probe"
New-Item -ItemType Directory -Force -Path $out | Out-Null
$dump = Join-Path $out "snapshot.jfr"
if (Test-Path $dump) { Remove-Item $dump -Force }
$cp = Join-Path $root "build\probetools"

$p = Start-Process -FilePath $java -ArgumentList @("-Xmx256m", "-cp", $cp, "ChainApp", "90") -PassThru -NoNewWindow
Start-Sleep -Seconds 20
Write-Output "PID=$($p.Id) alive=$(-not $p.HasExited)"
Write-Output "--- jcmd JFR.dump path-to-gc-roots=true ---"
& $jcmd $p.Id JFR.dump name=chainprobe path-to-gc-roots=true filename="$dump" 2>&1
Start-Sleep -Seconds 3
if (Test-Path $dump) {
    Write-Output "--- jfr print OldObjectSample (first 90 lines) ---"
    & $jfr print --events OldObjectSample "$dump" 2>&1 | Select-Object -First 90
} else {
    Write-Output "DUMP FILE NOT CREATED"
}
Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
