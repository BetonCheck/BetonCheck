from __future__ import annotations
from .interfaces import EntitlementsProvider, LicenseStatus

class FreeEntitlementsProvider(EntitlementsProvider):
    def __init__(self, modules: set[str] | None = None):
        self._modules = modules or {"core", "shear", "bending", "punching", "reporting"}

    def ensure_valid(self) -> LicenseStatus:
        return LicenseStatus(plan="free", active_modules=set(self._modules))

    def is_module_active(self, module_name: str) -> bool:
        return module_name in self._modules
