from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol, Sequence, Optional, Set
import datetime as dt

@dataclass(frozen=True)
class ModulePolicy:
    free_modules: Sequence[str]
    paid_modules: Sequence[str]

@dataclass
class LicenseStatus:
    plan: str
    active_modules: Set[str]
    subscription_expires: Optional[str] = None
    last_verification_utc: Optional[str] = None
    offline: bool = False

    def subscription_is_expired(self, now_utc: dt.datetime) -> bool:
        if not self.subscription_expires:
            return False
        try:
            if len(self.subscription_expires) == 10:
                exp = dt.datetime.fromisoformat(self.subscription_expires + "T00:00:00+00:00")
            else:
                exp = dt.datetime.fromisoformat(self.subscription_expires.replace("Z", "+00:00"))
            return now_utc > exp
        except Exception:
            return False

class EntitlementsProvider(Protocol):
    def ensure_valid(self) -> LicenseStatus:
        ...
    def is_module_active(self, module_name: str) -> bool:
        ...
