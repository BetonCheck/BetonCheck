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

def update_state_file() -> Path:
    return appdata_dir() / "update_state.json"

def load_update_state() -> dict:
    p = update_state_file()
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))

def save_update_state(state: dict) -> None:
    update_state_file().write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
