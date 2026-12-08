"""Transfer a complete project directory with staged, verified publication."""

import errno
from hashlib import file_digest
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from uuid import uuid4

from PySide6.QtCore import QLockFile

from betoncheck.core.models import backup_current_project, ProjectSaveConflict, project_file_revision, project_transfer_lock, save_project


def _signature(directory):
    entries = {}
    for path in directory.rglob("*"):
        if path.name == ".project.lock" and path.parent == directory:
            continue
        relative = path.relative_to(directory)
        if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
            raise OSError("Projekt vsebuje povezavo na drugo lokacijo. Kopiranje ali premik ni varen.")
        if path.is_file():
            with path.open("rb") as file:
                entries[relative] = file_digest(file, "sha256").hexdigest()
        elif path.is_dir():
            entries[relative] = None
    return entries


def _validate_destination(source, target, *, allow_empty=False):
    if source == target or target.is_relative_to(source):
        raise ValueError("Izberite ciljno mapo zunaj trenutnega projekta.")
    if target.exists() and not (allow_empty and target.is_dir() and not any(target.iterdir())):
        raise FileExistsError("Ciljna mapa že obstaja.", str(target))


def _staged_copy(source, staging):
    original = _signature(source)

    def ignore_lock(directory, names):
        return {".project.lock"} & set(names) if Path(directory) == source else set()

    shutil.copytree(source, staging, ignore=ignore_lock, symlinks=True)
    if original != _signature(staging) or original != _signature(source):
        raise OSError("Vsebine projektne mape ni bilo mogoče varno preveriti.")
    return original


def copy_project_workspace(source, destination, project):
    source, destination = source.resolve(), destination.resolve()
    _validate_destination(source, destination, allow_empty=True)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".betoncheck-copy-", dir=destination.parent) as temporary:
        staging = Path(temporary) / "workspace"
        _staged_copy(source, staging)
        revision = save_project(staging, project, expected_revision=project_file_revision(staging))
        backup_current_project(staging)
        _validate_destination(source, destination, allow_empty=True)
        if destination.is_dir():
            destination.rmdir()
        staging.rename(destination)
    return revision


def move_project_workspace(source, destination, expected_revision):
    source, destination = source.resolve(), destination.resolve()
    _validate_destination(source, destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    transfer = project_transfer_lock(source)
    target_lock = project_transfer_lock(destination)
    if not transfer.tryLock(0):
        raise ProjectSaveConflict("Projekt trenutno shranjuje drug proces. Poskusite znova.")
    try:
        if not target_lock.tryLock(0):
            raise ProjectSaveConflict("Ciljna mapa je v postopku premika.")
        save_lock = QLockFile(str(source / ".project.lock"))
        if not save_lock.tryLock(0):
            raise ProjectSaveConflict("Projekt trenutno shranjuje drug proces. Poskusite znova.")
        try:
            if project_file_revision(source) != expected_revision:
                raise ProjectSaveConflict("Datoteka se je pred premikom spremenila.")
        finally:
            save_lock.unlock()
        # Windows cannot rename the directory while its internal lock file is open.
        _validate_destination(source, destination)
        try:
            source.rename(destination)
        except OSError as error:
            if error.errno != errno.EXDEV and getattr(error, "winerror", None) != 17:
                raise
        else:
            return None

        with TemporaryDirectory(prefix=".betoncheck-move-", dir=destination.parent) as temporary:
            staging = Path(temporary) / "workspace"
            original = _staged_copy(source, staging)
            _validate_destination(source, destination)
            staging.rename(destination)
            if _signature(destination) != original or _signature(source) != original:
                raise OSError("Prenosa ni bilo mogoče potrditi. Izvorna mapa je ohranjena.")
            # Retire the verified source before deleting its contents. A failed cleanup
            # leaves a recoverable copy outside the destination project.
            retired = source.with_name(f".betoncheck-moved-{uuid4().hex}")
            source.rename(retired)
            try:
                shutil.rmtree(retired)
            except OSError:
                return retired
    finally:
        target_lock.unlock()
        transfer.unlock()
    return None
