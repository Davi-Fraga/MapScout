# Start only a new, artificial local Compose project; never reuse existing volumes.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$RunDirectory,
    [Parameter(Mandatory = $true)][string]$OpenSSL
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$run = (Resolve-Path -LiteralPath $RunDirectory).Path
if ($run.Equals($root, [StringComparison]::OrdinalIgnoreCase) -or
    $run.StartsWith($root + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Run directory must stay outside the repository.'
}
$project = Split-Path -Leaf $run
if ($project -notmatch '^mapscout-local-[a-f0-9]{12}$') {
    throw 'Use a private, exclusive directory named mapscout-local-<12 hex>.'
}
if (-not (Test-Path -LiteralPath $OpenSSL -PathType Leaf)) { throw 'Existing OpenSSL required.' }
if (Test-Path -LiteralPath (Join-Path $run 'tls')) { throw 'TLS directory already exists; no overwrite.' }
$existing = @(& docker ps -aq --filter "label=com.docker.compose.project=$project")
if ($LASTEXITCODE -ne 0 -or $existing.Count -gt 0) { throw 'Project already exists or Docker unavailable.' }
$volumes = @(& docker volume ls -q --filter "label=com.docker.compose.project=$project")
if ($LASTEXITCODE -ne 0 -or $volumes.Count -gt 0) { throw 'Project volumes already exist or query failed.' }
$networks = @(& docker network ls -q --filter "label=com.docker.compose.project=$project")
if ($LASTEXITCODE -ne 0 -or $networks.Count -gt 0) { throw 'Project networks already exist or query failed.' }
if (Get-NetTCPConnection -LocalPort 11443 -State Listen -ErrorAction SilentlyContinue) {
    throw 'Loopback port 11443 is in use; do not stop its owner.'
}
$tls = Join-Path $run 'tls'
New-Item -ItemType Directory -Path $tls | Out-Null
& $OpenSSL req -x509 -newkey rsa:2048 -sha256 -nodes -days 7 -subj '/CN=localhost' `
    -addext 'subjectAltName=DNS:localhost,IP:127.0.0.1' `
    -addext 'basicConstraints=critical,CA:TRUE' `
    -keyout (Join-Path $tls 'privkey.pem') -out (Join-Path $tls 'fullchain.pem') `
    *> (Join-Path $run 'openssl.log')
if ($LASTEXITCODE -ne 0) { throw 'Artificial certificate generation failed.' }
$env:MAPSCOUT_LOCAL_PROJECT = $project
$env:MAPSCOUT_LOCAL_TLS_DIR = $tls
$env:MAPSCOUT_INTERFACE_PRINCIPAL = 'react'
$files = @('--env-file', (Join-Path $root 'deploy/config.example'), '-p', $project,
    '-f', (Join-Path $root 'deploy/compose.local-validation.yaml'))
& docker compose @files config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Invalid Compose configuration.' }
Write-Output 'Building the current worktree with locked dependencies; no host installs.'
& docker compose @files build --progress plain *> (Join-Path $run 'build.log')
if ($LASTEXITCODE -ne 0) { throw 'Build failed; inspect the private build log.' }
& docker compose @files run --rm --no-deps backend python -m mapscout.cli preparar-banco --arquivo /data/validation-mapscout.db
if ($LASTEXITCODE -ne 0) { throw 'Explicit SQLite preparation failed; do not start backend.' }
& docker compose @files run --rm --no-deps backend python /app/scripts/seed_deployment_validation.py
if ($LASTEXITCODE -ne 0) { throw 'Artificial seed failed; do not start backend.' }
& docker compose @files up -d --wait --wait-timeout 180 *> (Join-Path $run 'startup.log')
if ($LASTEXITCODE -ne 0) { throw 'Startup failed; preserve this project for inspection.' }
& docker compose @files ps
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect this project.' }
Write-Output "Artificial local URL: https://localhost:11443/app"
Write-Output "Project: $project; fake login: validation / validation-only"
Write-Output 'No production data, no public deploy, no OS certificate installation.'
