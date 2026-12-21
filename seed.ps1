$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
docker compose exec -T api python -m scripts.seed
if ($LASTEXITCODE -ne 0) { throw 'Seed failed.' }
