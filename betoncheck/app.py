from __future__ import annotations
import argparse
from pathlib import Path
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from betoncheck.gui.main_window import MainWindow
from betoncheck.update_manager import UpdateManager, UpdateConfig, UpdateError
from betoncheck.versioning import APP_VERSION, VERSION_CHECK_URL

def main():
    parser = argparse.ArgumentParser(description="BetonCheck")
    parser.add_argument("--local-version-policy", type=Path, help="Eksplicitna lokalna politika za razvojni zagon.")
    args, qt_args = parser.parse_known_args()
    app = QApplication([sys.argv[0], *qt_args])

    um = UpdateManager(UpdateConfig(url=VERSION_CHECK_URL, offline_grace_hours=24))

    try:
        res = um.check_local_policy(args.local_version_policy) if args.local_version_policy else um.check_on_startup()
    except UpdateError as ex:
        QMessageBox.critical(None, "BetonCheck", str(ex))
        return

    if res.latest_available:
        QMessageBox.information(
            None,
            "BetonCheck",
            f"Na voljo je nova verzija: {res.latest_available} (trenutna {APP_VERSION})."
        )

    if not res.online and args.local_version_policy is None:
        QMessageBox.warning(
            None,
            "BetonCheck",
            "Ni internetne povezave. Aplikacija deluje v offline režimu (grace period 1 dan od zadnjega uspešnega preverjanja)."
        )

    w = MainWindow()
    if args.local_version_policy:
        w.setWindowTitle(f"{w.windowTitle()} · razvojni zagon")
    w.show()

    sys.exit(app.exec())

