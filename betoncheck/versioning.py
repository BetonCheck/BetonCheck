from __future__ import annotations
import json
from pathlib import Path
import re

from betoncheck.licensing.settings import BOLT_VERSION_URL

APP_VERSION = "1.0.0"

def _version_policy_url() -> str:
    deployment = Path(__file__).with_name("licensing") / "deployment.json"
    if deployment.is_file():
        try:
            public = json.loads(deployment.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return ""
        if not isinstance(public, dict):
            return ""
        if public.get("version_policy_url") == BOLT_VERSION_URL:
            return BOLT_VERSION_URL
    return ""


# Managed releases may bundle a policy endpoint. Standard releases keep a local baseline.
VERSION_CHECK_URL = _version_policy_url()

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
