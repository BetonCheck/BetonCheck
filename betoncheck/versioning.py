from __future__ import annotations
import os
import re

APP_VERSION = "1.0.0"

# Online version policy URL (recommended: raw GitHub JSON file)
# Override with env var BETONCHECK_VERSION_URL.
VERSION_CHECK_URL = os.environ.get(
    "BETONCHECK_VERSION_URL",
    "https://raw.githubusercontent.com/BetonCheck/BetonCheck/main/version_policy.json"
)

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
