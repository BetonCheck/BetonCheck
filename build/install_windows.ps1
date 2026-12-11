param(
    [string]$Executable = (Join-Path $PSScriptRoot '..\BetonCheck.exe'),
    [string]$InstallDirectory = (Join-Path $env:LOCALAPPDATA 'Programs\BetonCheck'),
    [switch]$SkipAssociation
)

$ErrorActionPreference = 'Stop'
$source = (Resolve-Path -LiteralPath $Executable).Path
$sandbox = [IO.Path]::GetFileName($source) -ieq 'BetonCheckSandbox.exe'
if ($sandbox -and -not $PSBoundParameters.ContainsKey('InstallDirectory')) {
    $InstallDirectory = Join-Path $env:LOCALAPPDATA 'Programs/BetonCheckSandbox'
}
$programFolder = [System.IO.Path]::GetFullPath($InstallDirectory)
$name = if ($sandbox) { 'BetonCheckSandbox.exe' } else { 'BetonCheck.exe' }
$target = Join-Path $programFolder $name
New-Item -ItemType Directory -Path $programFolder -Force | Out-Null
if ($source -ne $target) {
    Copy-Item -LiteralPath $source -Destination $target -Force
}
if (-not $SkipAssociation -and -not $sandbox) {
    $registration = Start-Process -FilePath $target -ArgumentList '--register-project-files' -PassThru -Wait -WindowStyle Hidden
    if ($registration.ExitCode -ne 0) {
        throw 'BetonCheck installation could not register project files.'
    }
}
Get-Item -LiteralPath $target
