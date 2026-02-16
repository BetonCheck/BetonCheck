from __future__ import annotations
from typing import Dict
from .base import TaskDefinition
from .shear_slab import ShearSlabTask

_TASKS: Dict[str, TaskDefinition] = {}

def register(task: TaskDefinition) -> None:
    _TASKS[task.meta.id] = task

def get(task_id: str) -> TaskDefinition:
    return _TASKS[task_id]

def all_tasks() -> Dict[str, TaskDefinition]:
    return dict(_TASKS)

# Register built-ins
register(ShearSlabTask())
