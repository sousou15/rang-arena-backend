param([string]$Destination)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force -Path 'backups' | Out-Null
if (-not $Destination) { $Destination = "backups/rang-$((Get-Date).ToUniversalTime().ToString('yyyyMMdd-HHmmss')).dump" }
if (Test-Path -LiteralPath $Destination) { throw 'Backup path already exists.' }
$temp = "/tmp/rang-backup-$([guid]::NewGuid().ToString('N')).dump"
try {
    docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f "$1"' 'backup' $temp
    if ($LASTEXITCODE -ne 0) { throw 'pg_dump failed.' }
    docker compose cp "db:${temp}" "$Destination.partial"
    if ($LASTEXITCODE -ne 0) { throw 'Backup copy failed.' }
    Move-Item -LiteralPath "$Destination.partial" -Destination $Destination
    Write-Host "Backup: $Destination"
} finally {
    docker compose exec -T db rm -f $temp
    if (Test-Path -LiteralPath "$Destination.partial") { Remove-Item -LiteralPath "$Destination.partial" }
}
