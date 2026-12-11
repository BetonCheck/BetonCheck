from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from betoncheck.core.update_storage import appdata_dir
from betoncheck.gui.project_instance import ProjectInstance, is_project_argument
from betoncheck.gui.ui_language import install_language
from betoncheck.localization import language_code, tr
from betoncheck.versioning import SANDBOX_BUILD

def main():
    parser = argparse.ArgumentParser(description="BetonCheck")
    parser.add_argument("--local-version-policy", type=Path, help="Eksplicitna lokalna politika za razvojni zagon.")
    parser.add_argument("--register-project-files", action="store_true", help="Poveži projektne datoteke .bck v Windows.")
    args, qt_args = parser.parse_known_args()
    paths = [Path(arg).resolve() for arg in qt_args if is_project_argument(arg)]
    qt_args = [arg for arg in qt_args if not is_project_argument(arg)]
    app = QApplication([sys.argv[0], *qt_args])
    settings_dir = appdata_dir()
    if args.register_project_files:
        if SANDBOX_BUILD:
            parser.error("Stripe sandbox builds cannot register project file associations.")
        from betoncheck.gui.windows_association import register_project_files
        try:
            register_project_files(settings_dir, sys.argv[0])
        except OSError as error:
            print(str(error), file=sys.stderr)
            sys.exit(1)
        return
    try:
        settings = json.loads((appdata_dir() / "ui_settings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        settings = {}
    language = language_code(settings.get("language")) if isinstance(settings, dict) else "sl"
    install_language(language)

    instance = ProjectInstance(settings_dir, app)
    try:
        if not instance.start(paths):
            return
    except (OSError, ValueError) as error:
        QMessageBox.warning(None, "BetonCheck", str(error))
        return

    from betoncheck.gui.startup import Startup
    startup = Startup(app, settings_dir, args.local_version_policy, paths)
    instance.requested.connect(startup.accept_documents)
    startup.start()
    sys.exit(app.exec())

