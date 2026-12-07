"""Prepare the published view of a project, without changing its calculations."""

from pathlib import Path
from betoncheck.localization import language_code


REPORT_LEVELS = (
    ("summary", "Povzetek"),
    ("standard", "Standardno"),
    ("detailed", "Podrobno"),
)
_LEVEL_KEYS = dict(REPORT_LEVELS)


def report_level(value, default):
    return value if isinstance(value, str) and value in _LEVEL_KEYS else default


def prepare_report(project: dict, directory: Path, *, sketches: bool, detailed: bool) -> dict:
    config = project.get("report_configuration") or {}
    level = report_level(config.get("level"), "detailed" if detailed else "standard")
    show_sketches = config.get("sketches")
    order = {key: index for index, key in enumerate(config.get("order", []))}
    sections = config.get("chapters", {})
    included = []
    omitted_chapters = omitted_elements = omitted_failures = 0
    for task in sorted(project["tasks"], key=lambda item: order.get(item["id"], len(order))):
        options = sections.get(task["id"], {})
        visible = task["include_in_report"]
        if not visible:
            omitted_chapters += 1
        excluded = set(options.get("excluded_elements", []))
        elements = []
        for element in task["elements"]:
            if visible and element["id"] not in excluded:
                elements.append(element)
            else:
                omitted_elements += 1
                omitted_failures += element["status"] == "NE USTREZA" and bool(element["results"])
        if visible:
            included.append({**task, "elements": elements, "include_in_report": True,
                             "report_level": report_level(options.get("level"), level)})
    logo = project.get("company_logo_path")
    return {
        **project, "tasks": included, "company_logo_path": str(directory / logo) if logo else "",
        "report_sketches": sketches if show_sketches is None else bool(show_sketches),
        "report_language": language_code(config.get("language")),
        "omitted_chapters": omitted_chapters,
        "omitted_elements": omitted_elements,
        "omitted_failures": omitted_failures,
    }
