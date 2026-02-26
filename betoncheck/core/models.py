from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid
import json
import datetime as dt

def _now_iso() -> str:
    return dt.datetime.now().replace(microsecond=0).isoformat()

@dataclass
class Element:
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    name: str = "Element 1"
    inputs: Dict[str, Any] = field(default_factory=dict)
    chosen_reinf: Dict[str, Any] = field(default_factory=dict)
    results: Dict[str, Any] = field(default_factory=dict)
    status: str = "NEIZVEDENO"  # OK / NI OK / ...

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
                        }
                        for e in t.elements
                    ],
                }
                for t in self.tasks
            ],
        }

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "Project":
        p = Project(
            version=d.get("version", "0.1.0"),
            id=d.get("id", uuid.uuid4().hex),
            name=d.get("name", "Projekt"),
            created_at=d.get("created_at", _now_iso()),
            modified_at=d.get("modified_at", _now_iso()),
            author=d.get("author", ""),
            company_logo_path=d.get("company_logo_path", ""),
            tasks=[],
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
                    status=ed.get("status", "NEIZVEDENO"),
                )
                t.elements.append(e)
            p.tasks.append(t)
        return p

def project_path(project_dir: Path) -> Path:
    return project_dir / "project.json"

def save_project(project_dir: Path, project: Project) -> None:
    project.touch()
    project_dir.mkdir(parents=True, exist_ok=True)
    project_path(project_dir).write_text(
        json.dumps(project.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

def load_project(project_dir: Path) -> Project:
    p = project_path(project_dir)
    data = json.loads(p.read_text(encoding="utf-8"))
    return Project.from_dict(data)
