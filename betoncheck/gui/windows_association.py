"""Opt-in per-user file association used by the Windows installer."""

import ctypes
from pathlib import Path
import subprocess
import sys

from betoncheck.core.models import PROJECT_EXTENSION
from betoncheck.gui.workspace_icons import brand_icon


def register_project_files(settings_dir, application):
    if sys.platform != "win32":
        raise OSError("Registracija projektnih datotek je na voljo v Windows.")
    import winreg

    prog_id = "BetonCheck.Project.1"
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, PROJECT_EXTENSION) as key:
            registered = winreg.QueryValueEx(key, "")[0]
    except FileNotFoundError:
        registered = ""
    if registered and registered != prog_id:
        raise OSError("Končnica .bck je že povezana z drugim programom.")

    application = Path(application).resolve()
    if application.suffix.casefold() == ".exe":
        args = [str(application)]
    else:
        python = Path(sys.executable).with_name("pythonw.exe")
        if not python.is_file():
            python = Path(sys.executable)
        args = [str(python), str(application)]
    command = subprocess.list2cmdline(args) + ' "%1"'
    icon_path = settings_dir / "BetonCheck-project.ico"
    if not brand_icon().pixmap(48, 48).toImage().save(str(icon_path), "ICO"):
        raise OSError("Ikone projekta ni mogoče zapisati.")

    for subkey, value in (
        (PROJECT_EXTENSION, prog_id),
        (prog_id, "BetonCheck Project"),
        (prog_id + r"\DefaultIcon", f'"{icon_path}",0'),
        (prog_id + r"\shell\open\command", command),
    ):
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, "Software\\Classes\\" + subkey) as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, value)
    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
