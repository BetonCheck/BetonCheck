from __future__ import annotations
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from betoncheck.gui.main_window import MainWindow
from betoncheck.update_manager import UpdateManager, UpdateConfig, UpdateError
from betoncheck.versioning import APP_VERSION, VERSION_CHECK_URL

def main():
    app = QApplication(sys.argv)

    um = UpdateManager(UpdateConfig(url=VERSION_CHECK_URL, offline_grace_hours=24))

    try:
        res = um.check_on_startup()
    except UpdateError as ex:
        QMessageBox.critical(None, "BetonCheck", str(ex))
        return

    if res.latest_available:
        QMessageBox.information(
            None,
            "BetonCheck",
            f"Na voljo je nova verzija: {res.latest_available} (trenutna {APP_VERSION})."
        )

    if not res.online:
        QMessageBox.warning(
            None,
            "BetonCheck",
            "Ni internetne povezave. Aplikacija deluje v offline režimu (grace period 1 dan od zadnjega uspešnega preverjanja)."
        )

    w = MainWindow()
    w.show()

    sys.exit(app.exec())

