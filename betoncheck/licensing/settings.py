"""Public deployment configuration. Production builds bundle deployment.json."""
import json
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit

from .manager import LicenseManager


def configured_manager(settings_dir):
    configuration = Path(__file__).with_name("deployment.json")
    if configuration.is_file():
        public = json.loads(configuration.read_text(encoding="utf-8"))
        manager = LicenseManager(settings_dir, public["origin"], public["ed25519_public_key"],
                                 api_prefix=public.get("api_prefix", "/api/v1/license"))
        if "test_ca" in public:
            origin = urlsplit(manager.origin)
            if (origin.scheme != "https" or origin.hostname not in {"localhost", "127.0.0.1", "::1"} or
                    public["test_ca"] != "loopback-test-ca.pem"):
                raise ValueError("A test CA can only be bundled for HTTPS loopback")
            certificate = configuration.with_name("loopback-test-ca.pem")
            if not certificate.is_file():
                raise ValueError("Missing loopback test CA")
            manager.session.verify = str(certificate)
        return manager
    if "__compiled__" not in globals() and not getattr(sys, "frozen", False):
        origin = os.environ.get("BETONCHECK_LICENSE_SERVER_URL")
        key = os.environ.get("BETONCHECK_LICENSE_PUBLIC_KEY")
        if origin and key:
            return LicenseManager(settings_dir, origin, key)
    return None
