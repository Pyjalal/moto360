param([ValidateRange(1024, 65535)][int]$Port = 8000, [switch]$DisplayLan)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')

$listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $Port)
try { $listener.Start() }
catch { throw "Port $Port is occupied. Stop the old backend in its terminal or use -Port 8010." }
finally { $listener.Stop() }

npm.cmd --prefix frontend run build
if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed. Run npm.cmd --prefix frontend ci first.' }
$env:MOTO360_REVISION = (git rev-parse --short HEAD)
$hostAddress = '127.0.0.1'
if ($DisplayLan) {
    $env:MOTO360_DEMO_LAN = '1'
    $hostAddress = '0.0.0.0'
    Write-Host 'Remote access is limited to the paired display. Use a trusted demo Wi-Fi or hotspot.'
}
Write-Host "Open http://127.0.0.1:$Port"
python -m uvicorn main:app --app-dir backend --host $hostAddress --port $Port
exit $LASTEXITCODE
