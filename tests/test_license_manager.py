import base64
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import os
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from betoncheck.core.update_storage import appdata_dir
from betoncheck.gui.license_ui import LicenseDialog, LicenseWorker, StartupSplash
from betoncheck.gui.startup import Startup
from betoncheck.licensing.manager import LicenseManager, LicenseResult, licensing_origin
from betoncheck.licensing.lease_storage import DPAPI_HEADER
from betoncheck.localization import set_ui_language


class LicenseManagerTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.now = datetime(2026, 12, 8, 8, tzinfo=timezone.utc)
        self.signing = Ed25519PrivateKey.generate()
        self.pin = base64.b64encode(self.signing.public_key().public_bytes_raw())
        self.manager = self.client()
        self.claims = {"version": 1, "audience": "betoncheck", "license_id": "test-license", "activation_id": "test-device",
                       "holder": "Živa Test", "kind": "trial", "status": "active", "device": "a" * 64,
                       "masked_key": "BCK-••••DEMO", "starts_at": self.now.isoformat(),
                       "expires_at": (self.now + timedelta(days=2)).isoformat(), "checked_at": self.now.isoformat(),
                       "offline_until": (self.now + timedelta(days=1)).isoformat()}

    def client(self, device="a" * 64):
        return LicenseManager(self.root, "http://127.0.0.1:8080", self.pin, device=device, clock=lambda: self.now)

    def signed(self, **override):
        payload = json.dumps(self.claims | override).encode()
        return {"payload": base64.b64encode(payload).decode(),
                "signature": base64.b64encode(self.signing.sign(payload)).decode()}

    def test_valid_cache_survives_restart_and_offline_window_is_bounded(self):
        self.assertEqual(self.manager.verify().status, "unactivated")
        with patch.object(self.manager, "_call", return_value=("valid", {"lease": self.signed()})):
            self.assertTrue(self.manager.activate("DEMO-KEY").valid)
        restarted = self.client()
        stored = restarted.storage.path.read_bytes()
        self.assertNotIn(b"DEMO-KEY", stored)
        if sys.platform == "win32":
            self.assertTrue(stored.startswith(DPAPI_HEADER))
            self.assertNotIn(b'"signature"', stored)
        with patch.object(restarted, "_call", return_value=("unavailable", None)):
            self.now += timedelta(hours=5)
            self.assertEqual(restarted.verify().status, "offline")
            self.now -= timedelta(minutes=10)
            self.assertEqual(restarted.verify().status, "error")
            self.now += timedelta(hours=20)
            self.assertEqual(restarted.verify().status, "unavailable")

    def test_expiry_tampering_wrong_device_and_revocation(self):
        self.manager.storage.write(self.signed())
        self.assertEqual(self.client("b" * 64).verify().status, "other_device")
        lease = self.signed()
        tampered = lease | {"payload": base64.b64encode(b"{}").decode()}
        self.manager.storage.write(tampered)
        self.assertEqual(self.manager.verify().status, "error")
        self.manager.storage.write(lease)
        with patch.object(self.manager, "_call", side_effect=[("revoked", None), ("unavailable", None)]):
            self.assertEqual(self.manager.verify().status, "revoked")
            self.assertEqual(self.manager.verify().status, "unavailable")
        self.manager.storage.write(self.signed(expires_at=self.claims["offline_until"]))
        self.now += timedelta(days=1)
        with patch.object(self.manager, "_call", return_value=("unavailable", None)):
            self.assertEqual(self.manager.verify().status, "expired")

    def test_http_allowed_only_on_loopback(self):
        for unsafe in ("http://example.invalid", "https://name:password@example.invalid",
                       "https://example.invalid?forward=1", "https://example.invalid/other"):
            with self.assertRaises(ValueError):
                licensing_origin(unsafe)
        for unsafe in ("//server", "/api/../key", "/api?user", "http://other"):
            with self.assertRaises(ValueError):
                LicenseManager(self.root, "https://example.invalid", self.pin, api_prefix=unsafe, device="a" * 64)

    def test_invalid_key_leaves_existing_lease_intact(self):
        self.manager.storage.write(self.signed())
        with patch.object(self.manager, "_call", return_value=("invalid_key", None)):
            self.assertEqual(self.manager.activate("BOGUS").status, "invalid_key")
        self.assertEqual(self.manager.storage.read(), self.signed())

    def test_sandbox_settings_directory_isolated_from_normal_licenses(self):
        env = "APPDATA" if os.name == "nt" else "XDG_CONFIG_HOME"
        with patch.dict(os.environ, {env: str(self.root)}):
            with patch("betoncheck.core.update_storage.SANDBOX_BUILD", False):
                production = appdata_dir()
            with patch("betoncheck.core.update_storage.SANDBOX_BUILD", True):
                sandbox = appdata_dir()
        self.assertEqual(production, self.root / "BetonCheck")
        self.assertEqual(sandbox, self.root / "BetonCheckSandbox")

    def test_server_controls_policy_up_to_seven_days_and_can_require_online(self):
        now = self.claims["checked_at"]
        for days in (0, 7, 8):
            lease = self.signed(offline_until=(self.now + timedelta(days=days)).isoformat() if days else now,
                                expires_at=(self.now + timedelta(days=15)).isoformat())
            with patch.object(self.manager, "_call", return_value=("valid", {"lease": lease})):
                self.assertEqual(self.manager.activate("DEMO-KEY").valid, days <= 7)
            if days <= 7:
                with patch.object(self.manager, "_call", return_value=("unavailable", None)):
                    self.assertEqual(self.manager.verify().status, "offline" if days else "unavailable")


class LicenseUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_splash_animates_while_qt_worker_waits(self):
        from threading import Event
        splash = StartupSplash()
        self.addCleanup(splash.close)
        worker = LicenseWorker()
        release = Event()
        results = []
        self.addCleanup(release.set)
        splash.show_stage("Preverjanje licence …")
        self.assertTrue(worker.submit(lambda: release.wait(2), results.append))
        QTest.qWait(120)
        self.assertGreater(splash.sketch.phase, 0)
        self.assertFalse(results)
        release.set()
        for _ in range(50):
            if results:
                break
            QTest.qWait(15)
        self.assertEqual(results, [True])

    def test_missing_configuration_blocks_workbench_and_dialog_is_localized(self):
        self.addCleanup(set_ui_language, "sl")
        self.addCleanup(self.app.setQuitOnLastWindowClosed, True)
        set_ui_language("en")
        startup = Startup(self.app, Path("."), None, [])
        with patch("betoncheck.gui.startup.configured_manager", return_value=None):
            startup.check_license()
        dialog = startup.dialog
        self.assertIsNone(startup.window)
        self.assertIsInstance(dialog, LicenseDialog)
        self.assertIn("has not been configured", dialog.status.text())
        dialog.hide()
        dialog.deleteLater()
        startup.splash.close()
        startup.deleteLater()
