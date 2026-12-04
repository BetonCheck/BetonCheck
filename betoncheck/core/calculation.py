"""Apply a calculation result to its element after evaluation succeeds."""

from betoncheck.core.models import Element
from betoncheck.tasks.base import TaskDefinition


def calculate_element(definition: TaskDefinition, element: Element) -> None:
    result = definition.run(element.inputs, element.chosen_reinf)
    status = definition.summarize_status(result)
    element.results = result
    element.status = status
