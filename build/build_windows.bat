@echo off
setlocal
cd /d %~dp0\..

if exist .venv\Scripts\python.exe (
  set "BUILD_PYTHON=.venv\Scripts\python.exe"
) else if exist venv\Scripts\python.exe (
  set "BUILD_PYTHON=venv\Scripts\python.exe"
) else (
  echo Create a virtual environment first: python -m venv .venv
  exit /b 1
)

"%BUILD_PYTHON%" -m pip install -r requirements.txt nuitka
if errorlevel 1 exit /b 1

if not exist betoncheck\licensing\deployment.json (
  echo Set the license API origin and public key in betoncheck\licensing\deployment.json.
  exit /b 1
)
"%BUILD_PYTHON%" -c "from pathlib import Path; from betoncheck.licensing.settings import configured_manager; assert configured_manager(Path('.')) is not None"
if errorlevel 1 exit /b 1

REM Build standalone exe
"%BUILD_PYTHON%" -m nuitka ^
  --standalone ^
  --onefile ^
  --assume-yes-for-downloads ^
  --windows-console-mode=disable ^
  --enable-plugin=pyside6 ^
  --include-data-dir=betoncheck/gui/assets=betoncheck/gui/assets ^
  --include-data-dir=betoncheck/reporting/fonts=betoncheck/reporting/fonts ^
  --include-data-files=betoncheck/licensing/deployment.json=betoncheck/licensing/deployment.json ^
  --output-filename=BetonCheck.exe ^
  run.py
if errorlevel 1 exit /b 1

echo BetonCheck.exe is ready. Run build\install_windows.ps1 in PowerShell to install it.
endlocal
