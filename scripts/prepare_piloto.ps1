param(
    [Parameter(Mandatory=$true)][string]$Directory,
    [ValidateSet('consulta','qualificacao')][string]$Mode = 'consulta',
    [ValidateRange(1024,65535)][int]$Port = 9443
)
$ErrorActionPreference = 'Stop'
$target = [IO.Path]::GetFullPath($Directory)
if (Test-Path -LiteralPath $target) { throw 'Use a NEW directory; no existing files are reused.' }
if ([IO.Path]::GetFileName($target) -notlike 'piloto-artificial-*') { throw 'Directory name must start piloto-artificial-' }
$project = 'mapscout-piloto-' + [Guid]::NewGuid().ToString('N').Substring(0,12)
New-Item -ItemType Directory -Path $target | Out-Null
$tls = Join-Path $target 'tls'
New-Item -ItemType Directory -Path $tls | Out-Null
New-Item -ItemType Directory -Path (Join-Path $target 'docker-config') | Out-Null
# Artificial CA exists only for this run and is never installed into global trust.
$caKey = [Security.Cryptography.RSA]::Create(2048)
$leafKey = [Security.Cryptography.RSA]::Create(2048)
$caReq = [Security.Cryptography.X509Certificates.CertificateRequest]::new("CN=$project Artificial CA", $caKey, [Security.Cryptography.HashAlgorithmName]::SHA256, [Security.Cryptography.RSASignaturePadding]::Pkcs1)
$caReq.CertificateExtensions.Add([Security.Cryptography.X509Certificates.X509BasicConstraintsExtension]::new($true,$false,0,$true))
$caReq.CertificateExtensions.Add([Security.Cryptography.X509Certificates.X509KeyUsageExtension]::new([Security.Cryptography.X509Certificates.X509KeyUsageFlags]::KeyCertSign,$true))
$start = [DateTimeOffset]::UtcNow.AddMinutes(-5)
$end = [DateTimeOffset]::UtcNow.AddDays(7)
$ca = $caReq.CreateSelfSigned($start,$end)
$leafReq = [Security.Cryptography.X509Certificates.CertificateRequest]::new('CN=127.0.0.2', $leafKey, [Security.Cryptography.HashAlgorithmName]::SHA256, [Security.Cryptography.RSASignaturePadding]::Pkcs1)
$leafReq.CertificateExtensions.Add([Security.Cryptography.X509Certificates.X509BasicConstraintsExtension]::new($false,$false,0,$true))
$san = [Security.Cryptography.X509Certificates.SubjectAlternativeNameBuilder]::new()
$san.AddIpAddress([Net.IPAddress]::Parse('127.0.0.2'))
$leafReq.CertificateExtensions.Add($san.Build())
$usage = [Security.Cryptography.OidCollection]::new()
$usage.Add([Security.Cryptography.Oid]::new('1.3.6.1.5.5.7.3.1')) | Out-Null
$leafReq.CertificateExtensions.Add([Security.Cryptography.X509Certificates.X509EnhancedKeyUsageExtension]::new($usage,$true))
$serial = [Security.Cryptography.RandomNumberGenerator]::GetBytes(16)
$leaf = $leafReq.Create($ca,$start,$end,$serial)
[IO.File]::WriteAllText((Join-Path $tls 'ca.pem'),$ca.ExportCertificatePem())
[IO.File]::WriteAllText((Join-Path $tls 'fullchain.pem'),$leaf.ExportCertificatePem())
[IO.File]::WriteAllText((Join-Path $tls 'privkey.pem'),$leafKey.ExportPkcs8PrivateKeyPem())
$spki = [Convert]::ToBase64String([Security.Cryptography.SHA256]::HashData($leafKey.ExportSubjectPublicKeyInfo()))
$secret = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
$password = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(16))
$state = @{
    project=$project; artificial=$true; mode=$Mode; port=$Port; prefix="172.29.$(Get-Random -Minimum 32 -Maximum 240)";
    image="$($project):artificial"; base_image="$($project):base"; tls=$tls;
    user='piloto-artificial'; password=$password; secret=$secret; spki=$spki
}
[IO.File]::WriteAllText((Join-Path $target 'state.json'),($state | ConvertTo-Json))
[IO.File]::WriteAllText((Join-Path $target 'empty.env'),'')
$ca.Dispose(); $leaf.Dispose(); $caKey.Dispose(); $leafKey.Dispose()
# On Windows restrict host secrets to this operator; Linux volume modes are tested separately.
if ($IsWindows) {
    $acl = [Security.AccessControl.DirectorySecurity]::new()
    $acl.SetAccessRuleProtection($true,$false)
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent().User
    $rule = [Security.AccessControl.FileSystemAccessRule]::new($identity,'FullControl','ContainerInherit,ObjectInherit','None','Allow')
    $acl.AddAccessRule($rule)
    Set-Acl -LiteralPath $target -AclObject $acl
}
Write-Output "Artificial project prepared: $project. State: $target/state.json"
