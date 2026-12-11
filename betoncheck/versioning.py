from __future__ import annotations
import json
import os
from pathlib import Path
import re

APP_VERSION = "1.0.0"

def _deployment_settings() -> dict:
    deployment = Path(__file__).with_name("licensing") / "deployment.json"
    try:
        public = json.loads(deployment.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return public if isinstance(public, dict) else {}


_public = _deployment_settings()
SANDBOX_BUILD = _public.get("sandbox_build") is True
_policy_url = _public.get("version_policy_url", os.environ.get("BETONCHECK_VERSION_URL", ""))
# Sandbox builds never apply the public release policy.
VERSION_CHECK_URL = _policy_url.strip() if not SANDBOX_BUILD and isinstance(_policy_url, str) else ""

_semver_re = re.compile(r"^v?(\d+)(?:\.(\d+))?(?:\.(\d+))?")

def parse_semver(v: str) -> tuple[int, int, int]:
    m = _semver_re.match((v or "").strip())
    if not m:
        return (0, 0, 0)
    a = int(m.group(1) or 0)
    b = int(m.group(2) or 0)
    c = int(m.group(3) or 0)
    return (a, b, c)

def semver_lt(a: str, b: str) -> bool:
    return parse_semver(a) < parse_semver(b)
