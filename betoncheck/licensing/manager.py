"""Verify whole-program activation receipts using a pinned public key."""
import base64
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import platform
import re
import sys
from time import monotonic
from urllib.parse import urlsplit
import uuid

import requests
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from betoncheck.licensing.lease_storage import LeaseStorage

DENIALS = {"expired", "revoked", "blocked", "other_device", "invalid_key", "inactive", "not_started", "device_reset"}
INVALID = (KeyError, TypeError, ValueError, InvalidSignature, OSError)
MAX_OFFLINE = timedelta(days=7)
SERVER_CLOCK_TOLERANCE = timedelta(minutes=5)


class DeviceMismatch(ValueError):
    pass


def now_utc():
    return datetime.now(timezone.utc)


def instant(value):
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() != timedelta(0):
        raise ValueError("Expected UTC")
    return parsed


def device_fingerprint():
    if sys.platform == "win32":
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                            winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
            identifier = winreg.QueryValueEx(key, "MachineGuid")[0]
    else:
        machine_id = Path("/etc/machine-id")
        identifier = machine_id.read_text(encoding="ascii").strip() if machine_id.is_file() else f"{platform.node()}:{uuid.getnode()}"
    return sha256(f"BetonCheck license v1:{identifier.strip().lower()}".encode()).hexdigest()


def licensing_origin(value):
    url = urlsplit(value)
    if (url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password or
            url.query or url.fragment or url.path.rstrip("/") or
            (url.scheme == "http" and url.hostname not in {"localhost", "127.0.0.1", "::1"})):
        raise ValueError("Expected an HTTPS origin or loopback HTTP")
    return value.rstrip("/")


@dataclass(frozen=True)
class LicenseResult:
    status: str
    claims: dict | None = None

    @property
    def valid(self):
        return self.status in {"valid", "offline"}


class LicenseManager:
    def __init__(self, directory, origin, public_key, *, api_prefix="/api/v1/license", device=None, clock=now_utc,
                 session=None):
        self.storage = LeaseStorage(directory)
        self.clock = clock
        self.device = device or device_fingerprint()
        self.session = session or requests.Session()
        self.session.trust_env = False
        self.origin = licensing_origin(origin)
        if not isinstance(api_prefix, str) or not re.fullmatch(r"(?:/[a-zA-Z0-9_-]+)+", api_prefix):
            raise ValueError("Invalid license API path")
        self.api_prefix = api_prefix
        self.public_key = Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key, validate=True))

    def _claims(self, lease):
        if not isinstance(lease, dict) or set(lease) != {"payload", "signature"}:
            raise ValueError("Invalid signed envelope")
        payload = base64.b64decode(lease["payload"], validate=True)
        signature = base64.b64decode(lease["signature"], validate=True)
        if len(payload) > 8192:
            raise ValueError("Oversized lease")
        self.public_key.verify(signature, payload)
        claims = json.loads(payload)
        if (claims["version"] != 1 or claims["audience"] != "betoncheck" or claims["status"] != "active" or
                claims["kind"] not in {"free", "trial", "commercial", "permanent"}):
            raise ValueError("Unexpected claims or device")
        if claims["device"] != self.device:
            raise DeviceMismatch("Receipt belongs to another device")
        if any(not isinstance(claims[field], str) for field in ("license_id", "activation_id", "holder", "masked_key")):
            raise ValueError("Invalid claim types")
        if not isinstance(claims.get("plan_code"), str):
            claims.pop("plan_code", None)
        checked = instant(claims["checked_at"])
        offline = instant(claims["offline_until"])
        starts = instant(claims["starts_at"])
        expires = instant(claims["expires_at"]) if claims["expires_at"] else None
        if (not starts <= checked <= offline <= checked + MAX_OFFLINE or
                (expires is not None and (checked >= expires or offline > expires)) or
                self.clock() < checked - SERVER_CLOCK_TOLERANCE):
            raise ValueError("Invalid validity window or clock")
        if claims.get("activated_at") is not None:
            try:
                if instant(claims["activated_at"]) > checked:
                    claims.pop("activated_at")
            except (TypeError, ValueError):
                claims.pop("activated_at")
        return claims

    def _call(self, action, body):
        deadline = monotonic() + 10
        try:
            with self.session.post(f"{self.origin}{self.api_prefix}/{action}", json=body, timeout=(3, 5),
                                   allow_redirects=False, stream=True) as response:
                if response.status_code in {502, 503, 504}:
                    return "unavailable", None
                if response.status_code == 429:
                    return "rate_limited", None
                buffer = bytearray()
                for chunk in response.iter_content(chunk_size=1024):
                    if monotonic() > deadline:
                        return "unavailable", None
                    buffer.extend(chunk)
                    if len(buffer) > 16384:
                        return "error", None
                data = json.loads(buffer)
                if response.status_code == 200 and isinstance(data, dict):
                    return "valid", data
                status = data.get("status") if isinstance(data, dict) else None
                if response.status_code in {403, 404, 409} and status in DENIALS:
                    return status, None
        except requests.exceptions.SSLError:
            return "error", None
        except (requests.ConnectionError, requests.Timeout):
            return "unavailable", None
        except (requests.RequestException, ValueError):
            pass
        return "error", None

    def _exchange(self, action, body):
        status, response = self._call(action, {**body, "device": self.device, "status_format": 2})
        if status != "valid":
            return LicenseResult(status)
        try:
            lease = response["lease"]
            claims = self._claims(lease)
            checked = instant(claims["checked_at"])
            expiry = instant(claims["expires_at"]) if claims["expires_at"] else None
            if self.clock() - checked > SERVER_CLOCK_TOLERANCE or (expiry and self.clock() >= expiry):
                return LicenseResult("error")
            self.storage.write(lease)
        except INVALID:
            return LicenseResult("error")
        return LicenseResult("valid", claims)

    def activate(self, key):
        if not re.fullmatch(r"[!-~]{4,128}", key.strip()):
            return LicenseResult("invalid_key")
        return self._exchange("activate", {"key": key.strip()})

    def verify(self):
        try:
            lease = self.storage.read()
            if lease is None:
                return LicenseResult("unactivated")
            claims = self._claims(lease)
            denied = self.storage.denied()
        except DeviceMismatch:
            return LicenseResult("other_device")
        except INVALID:
            return LicenseResult("error")
        result = self._exchange("validate", {"lease": lease})
        if result.status == "unavailable":
            if claims["expires_at"] and self.clock() >= instant(claims["expires_at"]):
                return LicenseResult("expired", claims)
            if not denied and self.clock() < instant(claims["offline_until"]):
                try:
                    seen = self.storage.last_offline_check()
                    checked = self.clock()
                    if seen and checked < instant(seen) - timedelta(minutes=5):
                        return LicenseResult("error", claims)
                    if not seen or checked > instant(seen):
                        self.storage.record_offline_check(checked.isoformat())
                except INVALID:
                    return LicenseResult("error", claims)
                return LicenseResult("offline", claims)
        if result.status in DENIALS:
            try:
                self.storage.block_offline()
            except OSError:
                return LicenseResult("error", claims)
        return result if result.claims else LicenseResult(result.status, claims)

    def deactivate(self):
        try:
            lease = self.storage.read()
            self._claims(lease)
            status, _ = self._call("deactivate", {"lease": lease, "device": self.device})
            if status == "valid":
                self.storage.clear()
                return LicenseResult("unactivated")
            return LicenseResult(status)
        except INVALID:
            return LicenseResult("error")
