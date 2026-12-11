from __future__ import annotations
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from typing import Any, Dict, List, Literal
import uuid
import json
import os
import tempfile
import re
import datetime as dt

from PySide6.QtCore import QLockFile

def _now_iso() -> str:
    return dt.datetime.now().replace(microsecond=0).isoformat()

PASS = "USTREZA"
FAIL = "NE USTREZA"
PENDING = "NEIZVEDENO"
CALCULATED = "IZRAČUNANO"
STALE = "PONOVNI IZRAČUN"
INVALID = "NEVELJAVEN RAČUN"
INCOMPLETE = "NEPOPOLNA KONTROLA"
UNSUPPORTED = "NEPODPRTA KONTROLA"
RESULT_STATUSES = (PASS, FAIL, PENDING, CALCULATED, STALE, INVALID, INCOMPLETE, UNSUPPORTED)
RECALCULABLE_STATUSES = (PENDING, STALE, INVALID)


def result_status(status: str, results: dict) -> str:
    if not results:
        return status if status in (STALE, INVALID, UNSUPPORTED) else PENDING
    code = {"OK": PASS, "NI OK": FAIL}.get(status, status)
    return code if code in RESULT_STATUSES else INVALID


def _report_configuration(value) -> dict:
    if not isinstance(value, dict):
        return {}
    settings = {}
    for key, expected in (("level", str), ("sketches", bool), ("interaction_diagrams", bool), ("language", str)):
        if isinstance(value.get(key), expected):
            settings[key] = value[key]
    if isinstance(order := value.get("order"), list):
        settings["order"] = list(dict.fromkeys(key for key in order if isinstance(key, str)))
    if isinstance(chapters := value.get("chapters"), dict):
        settings["chapters"] = {}
        for key, chapter in chapters.items():
            if not isinstance(key, str) or not isinstance(chapter, dict):
                continue
            options = {}
            if isinstance(chapter.get("level"), str):
                options["level"] = chapter["level"]
            if chapter.get("page_break_before") is True:
                options["page_break_before"] = True
            if isinstance(chapter.get("sketches"), bool):
                options["sketches"] = chapter["sketches"]
            if isinstance(excluded := chapter.get("excluded_elements"), list):
                options["excluded_elements"] = [element for element in excluded if isinstance(element, str)]
            settings["chapters"][key] = options
    return settings


@dataclass
class Element:
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    name: str = "Element 1"
    inputs: Dict[str, Any] = field(default_factory=dict)
    chosen_reinf: Dict[str, Any] = field(default_factory=dict)
    results: Dict[str, Any] = field(default_factory=dict)
    status: str = PENDING
    calculation: Dict[str, Any] = field(default_factory=dict)
    previous_calculation: Dict[str, Any] = field(default_factory=dict)

@dataclass
class TaskInstance:
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    definition_id: str = ""
    title: str = ""
    include_in_report: bool = True
    elements: List[Element] = field(default_factory=list)

def project_authors(data: dict) -> list[str]:
    """Use an ordered list when present and keep an older author line intact."""
    names = data.get("authors")
    if not isinstance(names, list):
        names = [data.get("author")]
    return [name.strip() for name in names if isinstance(name, str) and name.strip()]


@dataclass
class Project:
    version: str = "0.1.0"
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    name: str = "Nov projekt"
    created_at: str = field(default_factory=_now_iso)
    modified_at: str = field(default_factory=_now_iso)
    author: str = ""
    company_logo_path: str = ""
    tasks: List[TaskInstance] = field(default_factory=list)
    reference: str = ""
    revision: str = ""
    client: str = ""
    report_notes: str = ""
    report_configuration: Dict[str, Any] = field(default_factory=dict)
    authors: list[str] | None = None
    auto_named_folder: bool = False
    attachments: list = field(default_factory=list)
    report_blocks: list = field(default_factory=list)

    def __post_init__(self):
        self.set_authors(project_authors({"authors": self.authors, "author": self.author}))

    def set_authors(self, names: list[str]) -> None:
        self.authors = project_authors({"authors": names})
        self.author = ", ".join(self.authors)

    def touch(self) -> None:
        self.modified_at = _now_iso()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version": self.version,
            "format_version": PROJECT_FORMAT_VERSION,
            "id": self.id,
            "name": self.name,
            "created_at": self.created_at,
            "modified_at": self.modified_at,
            "author": ", ".join(self.authors or []),
            "authors": list(self.authors or []),
            "auto_named_folder": self.auto_named_folder,
            "attachments": self.attachments,
            "report_blocks": self.report_blocks,
            "company_logo_path": self.company_logo_path,
            "reference": self.reference,
            "revision": self.revision,
            "client": self.client,
            "report_notes": self.report_notes,
            "report_configuration": self.report_configuration,
            "tasks": [
                {
                    "id": t.id,
                    "definition_id": t.definition_id,
                    "title": t.title,
                    "include_in_report": t.include_in_report,
                    "elements": [
                        {
                            "id": e.id,
                            "name": e.name,
                            "inputs": e.inputs,
                            "chosen_reinf": e.chosen_reinf,
                            "results": e.results,
                            "status": e.status,
                            "calculation": e.calculation,
                            "previous_calculation": e.previous_calculation,
                        }
                        for e in t.elements
                    ],
                }
                for t in self.tasks
            ],
        }

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "Project":
        from betoncheck.core.calculation import restore_calculation
        from betoncheck.tasks.registry import all_tasks

        definitions = all_tasks()
        p = Project(
            version=d.get("version", "0.1.0"),
            id=d.get("id", uuid.uuid4().hex),
            name=d.get("name", "Projekt"),
            created_at=d.get("created_at", _now_iso()),
            modified_at=d.get("modified_at", _now_iso()),
            author=d.get("author", ""),
            authors=project_authors(d),
            auto_named_folder=d.get("auto_named_folder") is True,
            attachments=d["attachments"] if isinstance(d.get("attachments"), list) else [],
            report_blocks=d["report_blocks"] if isinstance(d.get("report_blocks"), list) else [],
            company_logo_path=d.get("company_logo_path", ""),
            tasks=[],
            reference=str(d.get("reference") or ""),
            revision=str(d.get("revision") or ""),
            client=str(d.get("client") or ""),
            report_notes=str(d.get("report_notes") or ""),
            report_configuration=_report_configuration(d.get("report_configuration")),
        )
        for td in d.get("tasks", []):
            t = TaskInstance(
                id=td.get("id", uuid.uuid4().hex),
                definition_id=td.get("definition_id", ""),
                title=td.get("title", ""),
                include_in_report=bool(td.get("include_in_report", True)),
                elements=[],
            )
            for ed in td.get("elements", []):
                e = Element(
                    id=ed.get("id", uuid.uuid4().hex),
                    name=ed.get("name", "Element"),
                    inputs=ed.get("inputs", {}) or {},
                    chosen_reinf=ed.get("chosen_reinf", {}) or {},
                    results=ed.get("results", {}) or {},
                    status=ed.get("status", PENDING),
                    calculation=ed.get("calculation", {}) or {},
                    previous_calculation=ed.get("previous_calculation", {}) or {},
                )
                restore_calculation(definitions.get(t.definition_id), e)
                t.elements.append(e)
            p.tasks.append(t)
        return p

class ProjectSaveConflict(OSError):
    """The project file changed, or another application is writing it."""


PROJECT_FORMAT_VERSION = 1
PROJECT_EXTENSION = ".bck"
BACKUP_DIRECTORY = "Varnostne kopije"
MAX_PROJECT_BACKUPS = 10
_RESERVED_NAMES = re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\.|$)", re.IGNORECASE)


def valid_project_name(name: str) -> bool:
    return bool(name and name.strip() == name and not name.endswith(".") and len(name) <= 120
                and not _RESERVED_NAMES.match(name) and not re.search(r'[<>:"/\\|?*\x00-\x1f]', name))


def project_document_name(name: str) -> str:
    if not valid_project_name(name):
        # Older files could contain a title that was never used as a filename.
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")[:120].rstrip(" .")
        if not valid_project_name(name):
            name = "BetonCheck"
    return name + PROJECT_EXTENSION


def project_transfer_lock(directory: Path) -> QLockFile:
    return QLockFile(str(directory.parent / f".{directory.name}.betoncheck-transfer.lock"))


def project_path(project_dir: Path) -> Path:
    if project_dir.is_file():
        if project_dir.suffix.casefold() == PROJECT_EXTENSION or project_dir.name.casefold() == "project.json":
            return project_dir
        raise ValueError("Izbrana datoteka ni projekt BetonCheck.")
    if project_dir.exists() and not project_dir.is_dir():
        raise ValueError("Izbrana pot ni mapa projekta.")
    documents = [file for file in project_dir.iterdir() if file.is_file() and file.suffix.casefold() == PROJECT_EXTENSION] if project_dir.is_dir() else []
    if len(documents) > 1:
        raise ProjectSaveConflict("Mapa vsebuje več projektnih datotek BetonCheck.")
    return documents[0] if documents else project_dir / "project.json"


def project_file_revision(project_dir: Path) -> str | None:
    try:
        payload = project_path(project_dir).read_bytes()
    except FileNotFoundError:
        return None
    return sha256(payload).hexdigest()


def save_project(
    project_dir: Path, project: Project, *, expected_revision: str | None | Literal[False] = False,
    recovered: bool = False,
) -> str:
    """Save atomically. None expects a new file, and False skips the revision check."""
    if isinstance(expected_revision, str) and not project_dir.is_dir():
        raise ProjectSaveConflict("Projektna mapa ni več na prvotni lokaciji.")
    project_dir.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(project_dir / ".project.lock"))
    if not lock.tryLock(0):
        if lock.error() == QLockFile.PermissionError:
            raise OSError(f"Mapa projekta ne dovoli pisanja.\n{project_dir}")
        raise ProjectSaveConflict("Projekt trenutno shranjuje drug proces. Poskusite znova.")

    try:
        if (project_dir.parent / f".{project_dir.name}.betoncheck-transfer.lock").exists():
            transfer_lock = project_transfer_lock(project_dir)
            if not transfer_lock.tryLock(0):
                raise ProjectSaveConflict("Projektna mapa je v postopku premika.")
            transfer_lock.unlock()
        current = project_path(project_dir)
        original = current.read_bytes() if current.is_file() else None
        actual_revision = sha256(original).hexdigest() if original is not None else None
        if expected_revision is not False and actual_revision != expected_revision:
            raise ProjectSaveConflict(
                "Datoteka projekta se je med urejanjem spremenila. "
                "Svoje spremembe lahko shranite v drugo mapo z možnostjo Shrani kot."
            )
        if original is not None:
            if not recovered:
                _read_project_payload(original)
            _backup_revision(project_dir, original, valid=not recovered)
        destination = project_dir / project_document_name(project.name)
        if destination != current and destination.exists():
            raise ProjectSaveConflict("Datoteka z novim nazivom že obstaja.")
        # Rename the existing document before publishing the replacement. If the process
        # stops between these operations, the last saved payload is still the sole document.
        renamed = original is not None and destination.name != current.name
        updated_at = _now_iso()
        data = project.to_dict()
        data["modified_at"] = updated_at
        data["company_logo_path"] = _portable_asset(project_dir, project.company_logo_path)
        data["attachments"] = [
            _portable_asset(project_dir, entry) if isinstance(entry, str)
            else {**entry, "path": _portable_asset(project_dir, entry["path"])}
            if isinstance(entry, dict) and isinstance(entry.get("path"), str) else entry
            for entry in project.attachments
        ]
        if renamed:
            current.rename(destination)
        try:
            revision = write_json_atomically(destination, data)
        except (OSError, ValueError):
            if renamed:
                destination.rename(current)
            raise
        project.modified_at = updated_at
        project.company_logo_path = data["company_logo_path"]
        project.attachments = data["attachments"]
        return revision
    finally:
        lock.unlock()


def write_json_atomically(destination: Path, data: Dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    return _write_bytes_atomically(destination, payload)


def _write_bytes_atomically(destination: Path, payload: bytes) -> str:
    destination.parent.mkdir(parents=True, exist_ok=True)
    pending = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=destination.parent,
            prefix=f".{destination.name}.", suffix=".tmp", delete=False,
        ) as file:
            pending = Path(file.name)
            file.write(payload)
            file.flush()
            os.fsync(file.fileno())
        pending.replace(destination)
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)
    return sha256(payload).hexdigest()


def _portable_asset(directory: Path, raw: str) -> str:
    if not raw:
        return raw
    root = directory.resolve()
    source = (root / raw).resolve()
    if source.is_relative_to(root):
        return source.relative_to(root).as_posix()
    if not source.is_file():
        return raw
    payload = source.read_bytes()
    stem = project_document_name(source.stem).removesuffix(PROJECT_EXTENSION)
    suffix = source.suffix if re.fullmatch(r"\.[A-Za-z0-9]{1,12}", source.suffix) else ""
    raw_target = Path("Priloge") / f"{stem}-{sha256(payload).hexdigest()[:16]}{suffix}"
    target = root / raw_target
    if target.exists() and target.read_bytes() != payload:
        raise ProjectSaveConflict("V prilogah že obstaja druga datoteka z istim imenom.")
    if not target.exists():
        _write_bytes_atomically(target, payload)
    return raw_target.as_posix()


def load_project_snapshot(project_dir: Path) -> tuple[Project, str]:
    payload = project_path(project_dir).read_bytes()
    project = Project.from_dict(_read_project_payload(payload))
    return project, sha256(payload).hexdigest()


def _read_project_payload(payload: bytes) -> dict:
    data = json.loads(payload.decode("utf-8-sig"))
    if not isinstance(data, dict) or not isinstance(data.get("name"), str) or not isinstance(data.get("tasks", []), list):
        raise ValueError("Datoteka ne vsebuje veljavnega projekta BetonCheck.")
    version = data.get("format_version", 0)
    if type(version) is not int or not 0 <= version <= PROJECT_FORMAT_VERSION:
        raise ValueError("Različica datoteke projekta ni podprta.")
    return data


def _backup_revision(directory: Path, payload: bytes, *, valid: bool):
    backup_dir = directory / BACKUP_DIRECTORY
    prefix = "revizija" if valid else "poskodovana"
    target = backup_dir / f"{prefix}-{sha256(payload).hexdigest()}.bck"
    if not target.is_file():
        _write_bytes_atomically(target, payload)
    copies = sorted(backup_dir.glob(f"{prefix}-*.bck"), key=lambda path: path.stat().st_mtime_ns, reverse=True)
    for old in copies[MAX_PROJECT_BACKUPS:]:
        old.unlink(missing_ok=True)


def recover_project_snapshot(directory: Path) -> tuple[Project, str | None] | None:
    """Read the newest valid backup, retaining the current file's conflict token."""
    current_revision = project_file_revision(directory)
    copies = sorted((directory / BACKUP_DIRECTORY).glob("revizija-*.bck"),
                    key=lambda path: path.stat().st_mtime_ns, reverse=True)
    for backup in copies:
        try:
            project, _ = load_project_snapshot(backup)
        except (OSError, ValueError, TypeError, AttributeError):
            continue
        return project, current_revision
    return None


def backup_current_project(directory: Path):
    payload = project_path(directory).read_bytes()
    _read_project_payload(payload)
    _backup_revision(directory, payload, valid=True)


def load_project(project_dir: Path) -> Project:
    return load_project_snapshot(project_dir)[0]
