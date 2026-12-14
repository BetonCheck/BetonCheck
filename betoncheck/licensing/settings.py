"""Public deployment configuration. Production builds bundle deployment.json."""
import json
from pathlib import Path

from .manager import LicenseManager

BOLT_ORIGIN = "https://mtgcxtkmnodwdhcnmoee.supabase.co"
BOLT_LICENSE_PREFIX = "/functions/v1/betoncheck-v1/license"
BOLT_VERSION_URL = f"{BOLT_ORIGIN}/functions/v1/storefront/version"


def configured_manager(settings_dir):
    configuration = Path(__file__).with_name("deployment.json")
    if not configuration.is_file():
        return None
    public = json.loads(configuration.read_text(encoding="utf-8"))
    if (not isinstance(public, dict) or public.get("origin", BOLT_ORIGIN) != BOLT_ORIGIN or
            public.get("api_prefix", BOLT_LICENSE_PREFIX) != BOLT_LICENSE_PREFIX or
            "test_ca" in public):
        raise ValueError("BetonCheck licenses must use the production Bolt API")
    return LicenseManager(settings_dir, BOLT_ORIGIN, public["ed25519_public_key"], api_prefix=BOLT_LICENSE_PREFIX)
