from __future__ import annotations
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from typing import Any, Dict, List, Literal
import uuid
import json
import os
import tempfile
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

    def touch(self) -> None:
        self.modified_at = _now_iso()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version": self.version,
            "id": self.id,
            "name": self.name,
            "created_at": self.created_at,
            "modified_at": self.modified_at,
            "author": self.author,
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


def project_path(project_dir: Path) -> Path:
    return project_dir / "project.json"


def project_file_revision(project_dir: Path) -> str | None:
    try:
        payload = project_path(project_dir).read_bytes()
    except FileNotFoundError:
        return None
    return sha256(payload).hexdigest()


def save_project(
    project_dir: Path, project: Project, *, expected_revision: str | None | Literal[False] = False,
) -> str:
    """Save atomically. None expects a new file, and False skips the revision check."""
    destination = project_path(project_dir)
    project_dir.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(project_dir / ".project.lock"))
    if not lock.tryLock(0):
        if lock.error() == QLockFile.PermissionError:
            raise OSError(f"Mapa projekta ne dovoli pisanja.\n{project_dir}")
        raise ProjectSaveConflict("Projekt trenutno shranjuje drug proces. Poskusite znova.")

    try:
        if expected_revision is not False and project_file_revision(project_dir) != expected_revision:
            raise ProjectSaveConflict(
                "Datoteka projekta se je med urejanjem spremenila. "
                "Svoje spremembe lahko shranite v drugo mapo z možnostjo Shrani kot."
            )
        updated_at = _now_iso()
        data = project.to_dict()
        data["modified_at"] = updated_at
        revision = write_json_atomically(destination, data)
        project.modified_at = updated_at
        return revision
    finally:
        lock.unlock()


def write_json_atomically(destination: Path, data: Dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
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


def load_project_snapshot(project_dir: Path) -> tuple[Project, str]:
    payload = project_path(project_dir).read_bytes()
    project = Project.from_dict(json.loads(payload.decode("utf-8-sig")))
    return project, sha256(payload).hexdigest()


def load_project(project_dir: Path) -> Project:
    return load_project_snapshot(project_dir)[0]
