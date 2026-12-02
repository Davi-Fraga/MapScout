<# Prepares nonsecret parameters only; never invokes Docker or starts the app. #>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Directory,
    [Parameter(Mandatory = $true)][string]$Image,
    [Parameter(Mandatory = $true)][string]$TlsDirectory,
    [ValidateRange(1024, 65535)][int]$Port = 18877,
    [ValidateRange(1, 254)][int]$SubnetOctet = 81
)
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
$target = [IO.Path]::GetFullPath($Directory).TrimEnd([IO.Path]::DirectorySeparatorChar)
if ($target.Equals($root, [StringComparison]::OrdinalIgnoreCase) -or
    $target.StartsWith($root + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Use a new directory outside the repository.'
}
if (Test-Path -LiteralPath $target) { throw 'Destination exists; no files will be overwritten.' }
$tls = [IO.Path]::GetFullPath($TlsDirectory)
if ($tls.Equals($root, [StringComparison]::OrdinalIgnoreCase) -or
    $tls.StartsWith($root + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase) -or
    $tls -match "['`r`n]" -or -not (Test-Path -LiteralPath $tls -PathType Container)) {
    throw 'TLS directory must already exist outside the repository; no certificate is read or created.'
}
if ($SubnetOctet -in @(71, 79)) { throw 'Do not reuse known production or artificial validation subnets.' }
if ($Image -notmatch '^[a-z0-9][a-z0-9._/:-]*(:[A-Za-z0-9_][A-Za-z0-9_.-]*|@sha256:[a-f0-9]{64})$') {
    throw 'Select an explicit local image tag or digest, without whitespace or interpolation.'
}
$project = 'mapscout-real-local-' + [Guid]::NewGuid().ToString('N')
$template = Join-Path $root 'deploy/real-local.config.example'
$config = [IO.File]::ReadAllText($template)
$config = $config.Replace('mapscout-real-local-REPLACE_WITH_UNIQUE_ID', $project)
$config = $config.Replace('mapscout:REPLACE_WITH_REVIEWED_LOCAL_TAG', $Image)
$config = $config.Replace('MAPSCOUT_REAL_LOCAL_PORT=18877', "MAPSCOUT_REAL_LOCAL_PORT=$Port")
$config = $config.Replace('MAPSCOUT_REAL_LOCAL_PREFIX=172.30.81', "MAPSCOUT_REAL_LOCAL_PREFIX=172.30.$SubnetOctet")
$config = $config.Replace('REPLACE_WITH_EXISTING_EXTERNAL_TLS_DIRECTORY', $tls.Replace('\', '/'))
New-Item -ItemType Directory -Path $target | Out-Null
$configPath = Join-Path $target 'real-local.config'
[IO.File]::WriteAllText($configPath, $config, [Text.UTF8Encoding]::new($false))
Write-Output "Prepared nonsecret config: $configPath"
Write-Output "Exclusive project: $project"
Write-Output 'No Docker command, image build, database access, secret access or collection performed.'
