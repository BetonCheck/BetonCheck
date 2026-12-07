from __future__ import annotations

import os
import platform
import sys
import urllib.request

import requests
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QVBoxLayout,
    QLabel,
    QTextEdit,
    QPushButton,
    QHBoxLayout,
    QMessageBox,
)

from betoncheck.gui.ui_language import localize
from betoncheck.versioning import APP_VERSION, VERSION_CHECK_URL
from betoncheck.core.update_storage import load_update_state
from betoncheck.gui.window_layout import size_dialog
from betoncheck.localization import tr


class DiagnosticsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        localize(self, "BetonCheck – Diagnostika", "setWindowTitle")
        size_dialog(self, 760, 460)

        layout = QVBoxLayout(self)

        layout.addWidget(localize(QLabel(""), "Diagnostika (kopiraj in pošlji podpori):"))

        self.text = QTextEdit()
        self.text.setReadOnly(True)
        layout.addWidget(self.text, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)

        self.test_btn = localize(QPushButton(""), "Preveri naslov")
        self.test_btn.clicked.connect(self.test_url_now)
        btn_row.addWidget(self.test_btn)

        copy_btn = localize(QPushButton(""), "Kopiraj")
        copy_btn.clicked.connect(self.copy_to_clipboard)
        btn_row.addWidget(copy_btn)

        close_btn = localize(QPushButton(""), "Zapri")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)

        layout.addLayout(btn_row)

        # initial content
        self.refresh_text()

    def get_proxies(self) -> dict:
        """
        Use Windows/system proxy settings if present.
        This often explains: PowerShell works, Python requests fails.
        """
        try:
            proxies = urllib.request.getproxies() or {}
            return {k.lower(): v for k, v in proxies.items() if isinstance(k, str) and isinstance(v, str)}
        except Exception:
            return {}

    def refresh_text(self, extra: str | None = None):
        state = load_update_state() or {}
        proxies = self.get_proxies()
        env_url = os.environ.get("BETONCHECK_VERSION_URL", "")

        lines = [
            f"APP_VERSION: {APP_VERSION}",
            f"VERSION_CHECK_URL (effective): {VERSION_CHECK_URL}",
            f"BETONCHECK_VERSION_URL (env): {env_url if env_url else '<not set>'}",
            "",
            f"Python: {sys.version.replace(os.linesep, ' ')}",
            f"Platform: {platform.platform()}",
            "",
            f"Proxies (urllib.getproxies): {proxies}",
            "",
            "Update state cache (update_state.json):",
            f"  last_success_utc: {state.get('last_success_utc', '<none>')}",
            f"  last_policy: {state.get('last_policy', '<none>')}",
        ]

        if extra:
            lines += ["", "---- Test result ----", extra]

        self.text.setPlainText("\n".join(lines))
        self.text.moveCursor(QTextCursor.Start)

    def copy_to_clipboard(self):
        QApplication.clipboard().setText(self.text.toPlainText())
        QMessageBox.information(self, "BetonCheck", tr("Kopirano v clipboard."))

    def test_url_now(self):
        self.test_btn.setEnabled(False)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            url = VERSION_CHECK_URL
            proxies = self.get_proxies()
            headers = {"User-Agent": f"BetonCheck/{APP_VERSION} (diagnostics)"}

            r = requests.get(
                url,
                timeout=8,
                headers=headers,
                proxies=proxies if proxies else None,
            )

            if r.status_code != 200:
                extra = (
                    f"HTTP {r.status_code}\n"
                    f"URL: {url}\n\n"
                    f"Response (first 800 chars):\n{r.text[:800]}"
                )
                self.refresh_text(extra)
                return

            try:
                data = r.json()
                extra = f"OK (HTTP 200)\nURL: {url}\n\nJSON:\n{data}"
            except Exception:
                extra = f"OK (HTTP 200) but JSON parse failed\nURL: {url}\n\nBody:\n{r.text[:800]}"

            self.refresh_text(extra)

        except Exception as ex:
            extra = f"FAILED\nURL: {VERSION_CHECK_URL}\n\n{type(ex).__name__}: {ex}"
            self.refresh_text(extra)
        finally:
            QApplication.restoreOverrideCursor()
            self.test_btn.setEnabled(True)
