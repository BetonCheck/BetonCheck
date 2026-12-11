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
    $origin = [uri]$env:BCK_RELEASE_ORIGIN
    $versionPolicy = $env:BCK_RELEASE_VERSION_URL
    if (-not $origin.IsAbsoluteUri -or $origin.Scheme -ne 'https' -or $origin.IsLoopback -or
        $origin.UserInfo -or $origin.AbsolutePath -ne '/' -or $origin.Query -or $origin.Fragment) {
        throw 'A production HTTPS licensing origin is required.'
    }
    if ($versionPolicy) {
        $policy = [uri]$versionPolicy
        if (-not $policy.IsAbsoluteUri -or $policy.Scheme -ne 'https' -or $policy.IsLoopback -or $policy.UserInfo) {
            throw 'The version policy must use a public HTTPS URL.'
        }
    }
    $pin = [Convert]::FromBase64String($env:BCK_RELEASE_PUBLIC_KEY)
    if ($pin.Length -ne 32) { throw 'Expected a Base64-encoded raw Ed25519 public key.' }
    $prefix = $env:BCK_RELEASE_API_PREFIX
    if ($prefix -notmatch '^(/[a-zA-Z0-9._~-]+)+$') { throw 'Provide the validated license API prefix.' }
    $configuration = Join-Path (Get-Location).Path 'betoncheck/licensing/deployment.json'
    if (Test-Path -LiteralPath $configuration) { throw 'Use a clean checkout without an existing deployment.json.' }
    $public = @{
        origin = $origin.GetLeftPart([UriPartial]::Authority)
        ed25519_public_key = $env:BCK_RELEASE_PUBLIC_KEY
        api_prefix = $prefix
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
