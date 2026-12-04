from __future__ import annotations
from typing import Dict
from .base import TaskDefinition
from .beam_design import BEAM_DESIGN
from .circular_nonlinear import CIRCULAR_NONLINEAR
from .column_checks import COLUMN_CHECKS
from .concrete_checks import BEAM, PUNCHING, SLAB
from .detailing_checks import DETAILING_CHECKS
from .project_checks import PROJECT_CHECKS
from .punching_reinforcement import PUNCHING_REINFORCEMENT
from .service_checks import SERVICE_CHECKS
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
register(BEAM)
register(SLAB)
register(PUNCHING)

for definition in (*BEAM_DESIGN, *SERVICE_CHECKS, *DETAILING_CHECKS, *COLUMN_CHECKS, *PROJECT_CHECKS):
    register(definition)

register(CIRCULAR_NONLINEAR)

register(PUNCHING_REINFORCEMENT)
