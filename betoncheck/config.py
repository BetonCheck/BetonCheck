from __future__ import annotations
import os

# FREE phase by default
APP_MODE = os.environ.get("BETONCHECK_MODE", "free").lower()  # "free" | "paid"

# If you later enable licensing server, set:
# BETONCHECK_MODE=paid
# BETONCHECK_LICENSE_SERVER_URL=http://127.0.0.1:8000
LICENSE_SERVER_URL = os.environ.get("BETONCHECK_LICENSE_SERVER_URL", "http://127.0.0.1:8000")
