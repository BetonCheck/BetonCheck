param(
    [Parameter(Mandatory)][string]$Python,
    [Parameter(Mandatory)][string]$OutputDirectory,
    [switch]$LoopbackTest
)

$ErrorActionPreference = 'Stop'
$pythonPath = (Resolve-Path -LiteralPath $Python).Path
$outputPath = [System.IO.Path]::GetFullPath($OutputDirectory)
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $sourceTree = (Get-Location).Path
    $configuration = Get-Content -Raw -LiteralPath 'betoncheck/licensing/deployment.json' | ConvertFrom-Json
    $origin = [uri]$configuration.origin
    if ($origin.Scheme -ne 'https' -or ($LoopbackTest -ne $origin.IsLoopback)) {
        throw 'Use an HTTPS public origin for release builds or an HTTPS loopback origin with -LoopbackTest.'
    }
    & $pythonPath -c "from pathlib import Path; from betoncheck.licensing.settings import configured_manager; assert configured_manager(Path('.')) is not None"
    if ($LASTEXITCODE -ne 0) { throw 'Invalid license configuration.' }
    $bundleFiles = @(
        '--add-data', "$sourceTree/betoncheck/gui/assets:betoncheck/gui/assets",
        '--add-data', "$sourceTree/betoncheck/reporting/fonts:betoncheck/reporting/fonts",
        '--add-data', "$sourceTree/betoncheck/licensing/deployment.json:betoncheck/licensing"
    )
    if ($LoopbackTest) {
        $bundleFiles += '--add-data', "$sourceTree/betoncheck/licensing/loopback-test-ca.pem:betoncheck/licensing"
    }
    & $pythonPath -m PyInstaller --noconfirm --clean --windowed --onefile --name BetonCheck `
        --distpath $outputPath --workpath (Join-Path $outputPath 'work') --specpath $outputPath @bundleFiles run.py
    if ($LASTEXITCODE -ne 0) { throw 'BetonCheck packaging failed.' }
    Get-Item -LiteralPath (Join-Path $outputPath 'BetonCheck.exe')
} finally {
    Pop-Location
}
