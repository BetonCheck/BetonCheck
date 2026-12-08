"""Public deployment configuration. Production builds bundle deployment.json."""
import json
import os
from pathlib import Path
import sys

from .manager import LicenseManager


def configured_manager(settings_dir):
    configuration = Path(__file__).with_name("deployment.json")
    if configuration.is_file():
        public = json.loads(configuration.read_text(encoding="utf-8"))
        return LicenseManager(settings_dir, public["origin"], public["ed25519_public_key"])
    if "__compiled__" not in globals() and not getattr(sys, "frozen", False):
        origin = os.environ.get("BETONCHECK_LICENSE_SERVER_URL")
        key = os.environ.get("BETONCHECK_LICENSE_PUBLIC_KEY")
        if origin and key:
            return LicenseManager(settings_dir, origin, key)
    return None
