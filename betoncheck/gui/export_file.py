"""Save-dialog support for resolved output names and atomic writes."""

from pathlib import Path
from itertools import count
from os.path import lexists
from typing import Callable

from PySide6.QtCore import QIODevice, QSaveFile
from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget


def export_label(value: str, limit: int = 70) -> str:
    allowed = (char if char.isalnum() or char in "-_ " else "_" for char in value.strip())
    return "".join(allowed)[:limit].strip(" -_")


def available_export_path(path: Path, *, reserved=()) -> Path:
    if path not in reserved and not lexists(path):
        return path
    for edition in count(2):
        candidate = path.with_stem(f"{path.stem}-{edition:02d}")
        if candidate not in reserved and not lexists(candidate):
            return candidate


def choose_export_path(parent: QWidget, title: str, suggestion: str, extension: str, file_filter: str,
                       *, allow_replacement: bool = True) -> Path | None:
    options = QFileDialog.Option(0) if allow_replacement else QFileDialog.DontConfirmOverwrite
    filename, _ = QFileDialog.getSaveFileName(parent, title, suggestion, file_filter, options=options)
    if not filename:
        return None
    path = Path(filename)
    if path.suffix.casefold() == extension:
        return path

    path = path.with_suffix(extension)
    if allow_replacement and path.exists():
        answer = QMessageBox.question(
            parent, title, f'Datoteka »{path.name}« že obstaja. Jo zamenjam?',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return None
    return path


def save_export(parent: QWidget, title: str, path: Path, writer: Callable[[QSaveFile], bool]) -> bool:
    file = QSaveFile(str(path))
    if not file.open(QIODevice.WriteOnly):
        QMessageBox.critical(parent, title, file.errorString())
        return False
    if not writer(file):
        file.cancelWriting()
        QMessageBox.critical(parent, title, file.errorString())
        return False
    if not file.commit():
        QMessageBox.critical(parent, title, file.errorString())
        return False
    return True
