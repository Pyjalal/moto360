param([ValidateRange(1024, 65535)][int]$Port = 8000)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')

$listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $Port)
try { $listener.Start() }
catch { throw "Port $Port is occupied. Stop the old backend in its terminal or use -Port 8010." }
finally { $listener.Stop() }

npm.cmd --prefix frontend run build
if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed. Run npm.cmd --prefix frontend ci first.' }
$env:MOTO360_REVISION = (git rev-parse --short HEAD)
Write-Host "Open http://127.0.0.1:$Port"
python -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port $Port
exit $LASTEXITCODE
