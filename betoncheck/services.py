from __future__ import annotations
from betoncheck.config import APP_MODE, LICENSE_SERVER_URL
from betoncheck.licensing.free_provider import FreeEntitlementsProvider
from betoncheck.licensing.server_provider import ServerEntitlementsProvider, ServerLicenseConfig

def get_entitlements_provider():
    # Not used in free phase yet, but ready for later.
    if APP_MODE == "paid":
        return ServerEntitlementsProvider(ServerLicenseConfig(server_url=LICENSE_SERVER_URL))
    return FreeEntitlementsProvider()
