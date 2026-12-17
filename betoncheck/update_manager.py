from __future__ import annotations

import datetime as dt
import json
import logging
from dataclasses import dataclass
from pathlib import Path
import re
from typing import Literal

import requests

from betoncheck.core.update_storage import load_update_state, save_update_state
from betoncheck.versioning import APP_VERSION, VERSION_CHECK_URL, semver_lt


class UpdateError(RuntimeError):
    pass


@dataclass
class UpdateConfig:
    url: str = VERSION_CHECK_URL
    timeout_s: int = 8
    offline_grace_hours: int = 24


@dataclass
class UpdateResult:
    policy: dict
    source: Literal["release", "online", "cache", "development"]
    latest_available: str | None = None

    @property
    def online(self) -> bool:
        return self.source == "online"


class UpdateManager:
    def __init__(self, cfg: UpdateConfig):
        self.cfg = cfg

    def _now_utc(self) -> dt.datetime:
        return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)

    @staticmethod
    def _parse_time(value) -> dt.datetime | None:
        if not isinstance(value, str):
            return None
        try:
            parsed = dt.datetime.fromisoformat(value)
        except ValueError:
            return None
        return parsed if parsed.tzinfo is not None else None

    @staticmethod
    def _parse_policy(data) -> dict:
        if not isinstance(data, dict):
            raise UpdateError("Politika različic mora biti objekt JSON.")
        required = data.get("min_required_version")
        latest = data.get("latest_version", required)
        if not all(isinstance(value, str) and re.fullmatch(r"v?\d+\.\d+\.\d+", value)
                   for value in (required, latest)) or semver_lt(latest, required):
            raise UpdateError("Politika različic potrebuje veljavno minimalno in zadnjo različico.")
        return {"min_required_version": required, "latest_version": latest}

    def fetch_policy_online(self) -> dict:
        with requests.get(self.cfg.url, timeout=self.cfg.timeout_s, allow_redirects=False) as response:
            if response.status_code != 200:
                raise UpdateError(f"Spletna politika različic je vrnila HTTP {response.status_code}.")
            return self._parse_policy(response.json())

    def _save_state(self, policy, last_success, last_seen):
        try:
            save_update_state({"policy_url": self.cfg.url, "last_policy": policy,
                               "last_success_utc": last_success.isoformat(), "last_seen_utc": last_seen.isoformat()})
        except OSError:
            logging.getLogger(__name__).exception("Could not save version policy cache")

    def check_on_startup(self) -> UpdateResult:
        if not self.cfg.url:
            return self._version_result({"min_required_version": APP_VERSION, "latest_version": APP_VERSION}, "release")

        now = self._now_utc()
        cached = load_update_state()
        if cached.get("policy_url") != self.cfg.url:
            cached = {}
        last_seen = self._parse_time(cached.get("last_seen_utc"))
        if last_seen and now < last_seen:
            raise UpdateError("Zaznana je bila sprememba sistemske ure nazaj. Zagon aplikacije je blokiran.")

        try:
            policy = self.fetch_policy_online()
        except (requests.RequestException, UpdateError, ValueError) as error:
            return self._check_cached(cached, now, error)

        # Record a validated policy even if it requires a newer release, so a
        # subsequent offline launch cannot rely on an older cached minimum.
        self._save_state(policy, now, now)
        return self._version_result(policy, "online")

    def _check_cached(self, cached, now, network_error):
        last_success = self._parse_time(cached.get("last_success_utc"))
        try:
            policy = self._parse_policy(cached.get("last_policy"))
        except UpdateError:
            policy = None
        if policy is None or last_success is None or last_success > now:
            raise UpdateError("Spletna politika različic ni dosegljiva in za ta naslov ni veljavnega predpomnilnika.") from network_error
        if now - last_success > dt.timedelta(hours=self.cfg.offline_grace_hours):
            raise UpdateError(
                f"Obdobje uporabe brez spletnega preverjanja ({self.cfg.offline_grace_hours} ur) je poteklo. "
                "Za zagon mora biti spletno preverjanje različice uspešno."
            ) from network_error
        self._save_state(policy, last_success, now)
        return self._version_result(policy, "cache")

    def check_local_policy(self, path: Path) -> UpdateResult:
        """Use an explicitly selected development file without changing the managed cache."""
        try:
            policy = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            raise UpdateError(f"Lokalne politike različic ni mogoče prebrati: {path}") from exc
        return self._version_result(self._parse_policy(policy), "development")

    @staticmethod
    def _version_result(policy, source) -> UpdateResult:
        required = policy["min_required_version"]
        latest = policy["latest_version"]
        if semver_lt(APP_VERSION, required):
            raise UpdateError(f"Ta verzija aplikacije ({APP_VERSION}) je prestara. Minimalna zahtevana verzija je {required}.")
        return UpdateResult(policy, source, latest if semver_lt(APP_VERSION, latest) else None)
