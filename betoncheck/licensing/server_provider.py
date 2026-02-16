from __future__ import annotations
from dataclasses import dataclass
from typing import Optional
from .interfaces import EntitlementsProvider, LicenseStatus

class LicenseError(RuntimeError):
    pass

@dataclass
class ServerLicenseConfig:
    server_url: str
    timeout_s: int = 10
    check_interval_hours: int = 48
    offline_grace_days: int = 7

class ServerEntitlementsProvider(EntitlementsProvider):
    """Future provider: License Server (FastAPI). NOT used in free phase."""

    def __init__(self, cfg: ServerLicenseConfig):
        self.cfg = cfg
        self._status: Optional[LicenseStatus] = None

    def ensure_valid(self) -> LicenseStatus:
        raise LicenseError("Server licensing not enabled in free phase.")

    def is_module_active(self, module_name: str) -> bool:
        # In free build we don't lock modules.
        if not self._status:
            return True
        return module_name in self._status.active_modules
