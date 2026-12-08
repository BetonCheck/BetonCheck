param([string]$Executable = (Join-Path $PSScriptRoot '..\BetonCheck.exe'))

$ErrorActionPreference = 'Stop'
$source = (Resolve-Path -LiteralPath $Executable).Path
$programFolder = Join-Path $env:LOCALAPPDATA 'Programs\BetonCheck'
$target = Join-Path $programFolder 'BetonCheck.exe'
New-Item -ItemType Directory -Path $programFolder -Force | Out-Null
if ($source -ne $target) {
    Copy-Item -LiteralPath $source -Destination $target -Force
}
$registration = Start-Process -FilePath $target -ArgumentList '--register-project-files' -PassThru -Wait -WindowStyle Hidden
if ($registration.ExitCode -ne 0) {
    throw 'BetonCheck installation could not register project files.'
}
