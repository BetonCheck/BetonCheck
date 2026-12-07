from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Dict, List, Protocol

@dataclass(frozen=True)
class TaskMeta:
    id: str
    name: str
    description: str

class TaskDefinition(Protocol):
    meta: TaskMeta

    def default_element_inputs(self) -> Dict[str, Any]:
        ...

    def default_chosen_reinf(self) -> Dict[str, Any]:
        ...

    def run(self, inputs: Dict[str, Any], chosen_reinf: Dict[str, Any]) -> Dict[str, Any]:
        ...

    def summarize_status(self, results: Dict[str, Any]) -> str:
        ...

    def report_chapter(self, task_title: str, elements: List[Dict[str, Any]], *, include_sketches: bool = False,
                       include_interaction: bool = True) -> List[Any]:
        ...
