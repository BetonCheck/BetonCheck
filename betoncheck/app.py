from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from betoncheck.core.update_storage import appdata_dir
from betoncheck.gui.main_window import MainWindow
from betoncheck.gui.ui_language import install_language, localize
from betoncheck.localization import language_code, tr
from betoncheck.update_manager import UpdateManager, UpdateConfig, UpdateError
from betoncheck.versioning import APP_VERSION

def main():
    parser = argparse.ArgumentParser(description="BetonCheck")
    parser.add_argument("--local-version-policy", type=Path, help="Eksplicitna lokalna politika za razvojni zagon.")
    args, qt_args = parser.parse_known_args()
    app = QApplication([sys.argv[0], *qt_args])
    try:
        settings = json.loads((appdata_dir() / "ui_settings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        settings = {}
    language = language_code(settings.get("language")) if isinstance(settings, dict) else "sl"
    install_language(language)

    um = UpdateManager(UpdateConfig())

    try:
        res = um.check_local_policy(args.local_version_policy) if args.local_version_policy else um.check_on_startup()
    except UpdateError as ex:
        QMessageBox.critical(None, "BetonCheck", tr(str(ex)))
        return

    if res.latest_available:
        QMessageBox.information(
            None,
            "BetonCheck",
            tr("Na voljo je nova verzija: {latest} (trenutna {current}).", latest=res.latest_available, current=APP_VERSION),
        )

    w = MainWindow()
    if args.local_version_policy:
        localize(w, "BetonCheck · razvojni zagon", "setWindowTitle")
    w.show()
    if res.source == "cache":
        w.statusBar().showMessage(tr("Spletna politika ni dosegljiva. Uporabljena je zadnja veljavna politika različic."), 10000)

    sys.exit(app.exec())

