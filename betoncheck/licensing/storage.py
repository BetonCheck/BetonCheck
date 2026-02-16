from __future__ import annotations
from pathlib import Path
import json
import os

def appdata_dir() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home()))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    p = base / "BetonCheck"
    p.mkdir(parents=True, exist_ok=True)
    return p

def license_file() -> Path:
    return appdata_dir() / "license.json"

def load_license_state() -> dict:
    p = license_file()
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))

def save_license_state(state: dict) -> None:
    license_file().write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
