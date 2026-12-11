from __future__ import annotations
from pathlib import Path
import json
import os

from betoncheck.versioning import SANDBOX_BUILD

def appdata_dir() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home()))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    p = base / ("BetonCheckSandbox" if SANDBOX_BUILD else "BetonCheck")
    p.mkdir(parents=True, exist_ok=True)
    return p

def update_state_file() -> Path:
    return appdata_dir() / "update_state.json"

def load_update_state() -> dict:
    try:
        state = json.loads(update_state_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return state if isinstance(state, dict) else {}

def save_update_state(state: dict) -> None:
    from betoncheck.core.models import write_json_atomically

    write_json_atomically(update_state_file(), state)
