param(
    [string]$Executable = (Join-Path $PSScriptRoot '..\BetonCheck.exe'),
    [string]$InstallDirectory = (Join-Path $env:LOCALAPPDATA 'Programs\BetonCheck'),
    [switch]$SkipAssociation
)

$ErrorActionPreference = 'Stop'
$source = (Resolve-Path -LiteralPath $Executable).Path
$programFolder = [System.IO.Path]::GetFullPath($InstallDirectory)
$target = Join-Path $programFolder 'BetonCheck.exe'
New-Item -ItemType Directory -Path $programFolder -Force | Out-Null
if ($source -ne $target) {
    Copy-Item -LiteralPath $source -Destination $target -Force
}
if (-not $SkipAssociation) {
    $registration = Start-Process -FilePath $target -ArgumentList '--register-project-files' -PassThru -Wait -WindowStyle Hidden
    if ($registration.ExitCode -ne 0) {
        throw 'BetonCheck installation could not register project files.'
    }
}
Get-Item -LiteralPath $target
