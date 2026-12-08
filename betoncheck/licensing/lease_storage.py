"""Atomically persist the signed receipt and local offline denial."""
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

DPAPI_HEADER = b"BCKDPAPI\x01"
MAX_CACHE_BYTES = 20_480


class LeaseStorage:
    def __init__(self, directory):
        self.path = Path(directory) / "activation-v1.json"

    def _read_state(self):
        try:
            with self.path.open("rb") as file:
                raw = file.read(MAX_CACHE_BYTES + 1)
        except FileNotFoundError:
            return {}
        if len(raw) > MAX_CACHE_BYTES:
            raise ValueError("Oversized license cache")
        if raw.startswith(DPAPI_HEADER):
            if sys.platform != "win32":
                raise ValueError("Windows-protected license cache")
            from .windows_credentials import transform
            raw = transform(raw[len(DPAPI_HEADER):], protect=False)
        data = json.loads(raw)
        if not isinstance(data, dict) or not isinstance(data.get("lease"), dict):
            raise ValueError("Invalid license cache")
        return data

    def read(self):
        return self._read_state().get("lease")

    def denied(self):
        return self._read_state().get("denied", False)

    def block_offline(self):
        self._write({**self._read_state(), "denied": True})

    def last_offline_check(self):
        return self._read_state().get("last_offline_check")

    def record_offline_check(self, checked_at):
        self._write({**self._read_state(), "last_offline_check": checked_at})

    def write(self, lease):
        self._write({"lease": lease})

    def _write(self, state):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        content = json.dumps(state, separators=(",", ":")).encode("utf-8")
        if sys.platform == "win32":
            from .windows_credentials import transform
            content = DPAPI_HEADER + transform(content, protect=True)
        with NamedTemporaryFile(dir=self.path.parent, delete=False) as file:
            temporary = Path(file.name)
            try:
                file.write(content)
                file.flush()
                os.fsync(file.fileno())
                file.close()
                os.replace(temporary, self.path)
            finally:
                file.close()
                temporary.unlink(missing_ok=True)

    def clear(self):
        self.path.unlink(missing_ok=True)
