param(
    [Parameter(Mandatory)][string]$Python,
    [Parameter(Mandatory)][ValidatePattern('^\d+\.\d+\.\d+$')][string]$Version,
    [Parameter(Mandatory)][string]$OutputDirectory
)

$ErrorActionPreference = 'Stop'
$pythonPath = (Resolve-Path -LiteralPath $Python).Path
$target = [System.IO.Path]::GetFullPath($OutputDirectory)
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $sourceVersion = & $pythonPath -c "from betoncheck.versioning import APP_VERSION; print(APP_VERSION)"
    if ($LASTEXITCODE -ne 0 -or $sourceVersion -ne $Version) { throw 'Release version must equal APP_VERSION.' }
    $versionPolicy = $env:BCK_RELEASE_VERSION_URL
    $boltPolicy = & $pythonPath -c "from betoncheck.licensing.settings import BOLT_VERSION_URL; print(BOLT_VERSION_URL)"
    if ($LASTEXITCODE -ne 0 -or -not $versionPolicy -or $versionPolicy -cne $boltPolicy) {
        throw 'Set BCK_RELEASE_VERSION_URL to the production Bolt version-policy URL.'
    }
    if (-not $env:BCK_RELEASE_PUBLIC_KEY) { throw 'Set the trusted production Ed25519 public key.' }
    $pin = [Convert]::FromBase64String($env:BCK_RELEASE_PUBLIC_KEY)
    if ($pin.Length -ne 32) { throw 'Expected a Base64-encoded raw Ed25519 public key.' }
    $configuration = Join-Path (Get-Location).Path 'betoncheck/licensing/deployment.json'
    if (Test-Path -LiteralPath $configuration) { throw 'Use a clean checkout without an existing deployment.json.' }
    $healthUrl = & $pythonPath -c "from betoncheck.licensing.settings import BOLT_ORIGIN, BOLT_LICENSE_PREFIX; print(BOLT_ORIGIN + BOLT_LICENSE_PREFIX.removesuffix('/license') + '/healthz')"
    if ($LASTEXITCODE -ne 0) { throw 'Could not load the production Bolt endpoint.' }
    try {
        $health = Invoke-RestMethod -Uri $healthUrl -MaximumRedirection 0 -TimeoutSec 15
    } catch {
        throw 'Production Bolt licensing health check failed. Verify the signing keys and the database before building a release.'
    }
    if ($health.status -cne 'ok' -or $health.service -cne 'betoncheck-v1-license' -or $health.version -ne 1 -or
        $health.public_key_b64 -cne [Convert]::ToBase64String($pin)) {
        throw 'Production Bolt licensing is not ready or its public signing key differs from the trusted release key.'
    }
    $public = @{
        ed25519_public_key = [Convert]::ToBase64String($pin)
        version_policy_url = $versionPolicy
    }
    try {
        $public | ConvertTo-Json | Set-Content -Encoding utf8NoBOM -LiteralPath $configuration
        New-Item -ItemType Directory -Force -Path $target | Out-Null
        $payload = Join-Path $target "payload-$Version"
        if (Test-Path -LiteralPath $payload) { throw 'Select a clean output folder for the candidate release.' }
        New-Item -ItemType Directory -Path $payload | Out-Null
        $build = Join-Path $target "build-$Version"
        $binary = & ./build/package_windows.ps1 -Python $pythonPath -OutputDirectory $build
        Copy-Item -LiteralPath (($binary | Select-Object -Last 1).FullName) -Destination $payload
        New-Item -ItemType Directory -Path (Join-Path $payload 'build') | Out-Null
        Copy-Item -LiteralPath ./build/install_windows.ps1 -Destination (Join-Path $payload 'build')
        @(
            'BetonCheck za Windows x64 / BetonCheck for Windows x64',
            '1. Razširi ZIP v lokalno mapo. / Extract the ZIP to a local folder.',
            '2. V PowerShellu v tej mapi zaženi .\build\install_windows.ps1',
            '   In PowerShell, run .\build\install_windows.ps1 from this folder.',
            '3. Odpri nameščeni BetonCheck in aktiviraj licenco prek interneta.',
            '   Open the installed BetonCheck and activate your license online.'
        ) | Set-Content -Encoding utf8NoBOM -LiteralPath (Join-Path $payload 'NAVODILA-README.txt')
        $archive = Join-Path $target "BetonCheck-$Version-windows-x64.zip"
        Compress-Archive -Path (Join-Path $payload '*') -DestinationPath $archive
        $hash = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant()
        "$hash  $([IO.Path]::GetFileName($archive))" | Set-Content -Encoding ascii -LiteralPath "$archive.sha256"
        Get-Item -LiteralPath $archive
    } finally {
        if (Test-Path -LiteralPath $configuration) { Remove-Item -LiteralPath $configuration }
    }
} finally {
    Pop-Location
}
