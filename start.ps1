$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path -LiteralPath '.env')) { Copy-Item '.env.example' '.env' }
docker compose up -d --build --wait
if ($LASTEXITCODE -ne 0) { throw 'Docker Compose startup failed.' }
Write-Host 'API: http://localhost:8000/docs'
Write-Host 'Mailpit: http://localhost:8025'
