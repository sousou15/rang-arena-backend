$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
docker compose exec -T api python -m pytest -v
if ($LASTEXITCODE -ne 0) { throw 'Tests failed.' }
