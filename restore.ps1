param([Parameter(Mandatory=$true)][string]$Backup)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path -LiteralPath $Backup -PathType Leaf)) { throw 'Backup not found.' }
if ((Read-Host 'Replace the local database contents? Type RESTORE') -ne 'RESTORE') { return }
docker compose stop api
if ($LASTEXITCODE -ne 0) { throw 'Could not stop API.' }
$temp = "/tmp/rang-restore-$([guid]::NewGuid().ToString('N')).dump"
try {
    docker compose cp $Backup "db:${temp}"
    if ($LASTEXITCODE -ne 0) { throw 'Backup copy failed.' }
    docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --single-transaction --exit-on-error "$1"' 'restore' $temp
    if ($LASTEXITCODE -ne 0) { throw 'Restore failed.' }
    Write-Host 'Restore completed'
} finally {
    docker compose exec -T db rm -f $temp
    docker compose start api
}
