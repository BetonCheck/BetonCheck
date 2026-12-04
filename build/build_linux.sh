#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install nuitka

python -m nuitka \
  --standalone \
  --onefile \
  --assume-yes-for-downloads \
  --enable-plugin=pyside6 \
  --include-data-dir=betoncheck/reporting/fonts=betoncheck/reporting/fonts \
  --output-filename=BetonCheck \
  run.py
