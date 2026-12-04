@echo off
setlocal
cd /d %~dp0\..

if not exist .venv (
  echo Create venv first: python -m venv .venv
  exit /b 1
)

call .venv\Scripts\activate

python -m pip install -r requirements.txt
python -m pip install nuitka

REM Build standalone exe
python -m nuitka ^
  --standalone ^
  --onefile ^
  --assume-yes-for-downloads ^
  --windows-console-mode=disable ^
  --enable-plugin=pyside6 ^
  --include-data-dir=betoncheck/reporting/fonts=betoncheck/reporting/fonts ^
  --output-filename=BetonCheck.exe ^
  run.py

echo Done. Output in current folder (or in build output dir).
endlocal
