from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Dict, Optional
from pathlib import Path
import json
import re
import datetime as dt
import requests

from betoncheck.versioning import APP_VERSION, VERSION_CHECK_URL, semver_lt
from betoncheck.core.update_storage import load_update_state, save_update_state


class UpdateError(RuntimeError):
    pass


@dataclass
class UpdateConfig:
    url: str = VERSION_CHECK_URL
    timeout_s: int = 8
    offline_grace_hours: int = 72


@dataclass
class UpdateResult:
    policy: Dict[str, Any]
    online: bool
    latest_available: Optional[str] = None


class UpdateManager:
    def __init__(self, cfg: UpdateConfig):
        self.cfg = cfg

    def _now_utc(self) -> dt.datetime:
        return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)

    def _parse_time(self, s: str | None) -> Optional[dt.datetime]:
        if not s:
            return None
        try:
            return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception:
            return None

    def fetch_policy_online(self) -> Dict[str, Any]:
        r = requests.get(self.cfg.url, timeout=self.cfg.timeout_s)
        if r.status_code != 200:
            raise UpdateError(f"Version check failed: {r.status_code} {r.text}")
        data = r.json()
        if "min_required_version" not in data:
            raise UpdateError("Version policy missing: min_required_version")
        if "latest_version" not in data:
            data["latest_version"] = data["min_required_version"]
        return data

    def _check_clock_rollback(self, now: dt.datetime, cached: dict):
        last_seen = self._parse_time(cached.get("last_seen_utc"))
        if last_seen and now < last_seen:
            raise UpdateError(
                "Zaznana je bila sprememba sistemske ure nazaj. Zagon aplikacije je blokiran."
            )

    def check_on_startup(self) -> UpdateResult:
        now = self._now_utc()
        cached = load_update_state() or {}

        self._check_clock_rollback(now, cached)

        last_success = self._parse_time(cached.get("last_success_utc"))

        online = True
        try:
            policy = self.fetch_policy_online()
            save_update_state({
                "last_success_utc": now.isoformat(),
                "last_seen_utc": now.isoformat(),
                "last_policy": policy,
            })
        except (requests.RequestException, UpdateError):
            online = False
            policy = cached.get("last_policy")

        if not policy:
            raise UpdateError(
                "Ni mogoče preveriti verzije (offline) in ni shranjenega uspešnega preverjanja."
            )

        if not online:
            if not last_success:
                raise UpdateError(
                    "Offline: ni shranjenega časa zadnjega uspešnega preverjanja."
                )

            delta_hours = (now - last_success).total_seconds() / 3600.0

            if delta_hours > self.cfg.offline_grace_hours:
                raise UpdateError(
                    f"Obdobje uporabe brez spletnega preverjanja ({self.cfg.offline_grace_hours} ur) je poteklo. "
                    "Za zagon mora biti spletno preverjanje različice uspešno."
                )

            save_update_state({
                **cached,
                "last_seen_utc": now.isoformat(),
            })

        return self._version_result(policy, online)

    def check_local_policy(self, path: Path) -> UpdateResult:
        """Development preview using an explicit checkout file, without changing online state."""
        try:
            policy = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            raise UpdateError(f"Lokalne politike različic ni mogoče prebrati: {path}") from exc
        if not isinstance(policy, dict):
            raise UpdateError("Lokalna politika različic mora biti objekt JSON.")
        required = policy.get("min_required_version")
        latest = policy.get("latest_version", required)
        if not all(isinstance(value, str) and re.fullmatch(r"v?\d+\.\d+\.\d+", value)
                   for value in (required, latest)):
            raise UpdateError("Lokalna politika različic potrebuje veljavno minimalno in zadnjo različico.")
        return self._version_result(policy, online=False)

    def _version_result(self, policy: dict, online: bool) -> UpdateResult:
        min_req = str(policy.get("min_required_version", "0.0.0"))
        latest = str(policy.get("latest_version", min_req))

        if semver_lt(APP_VERSION, min_req):
            raise UpdateError(
                f"Ta verzija aplikacije ({APP_VERSION}) je prestara. Minimalna zahtevana verzija je {min_req}."
            )

        latest_available = latest if semver_lt(APP_VERSION, latest) else None

        return UpdateResult(
            policy=policy,
            online=online,
            latest_available=latest_available
        )
