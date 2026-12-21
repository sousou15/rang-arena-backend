$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
docker compose down
if ($LASTEXITCODE -ne 0) { throw 'Docker Compose shutdown failed.' }
