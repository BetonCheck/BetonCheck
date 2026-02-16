from __future__ import annotations
from pathlib import Path
from typing import Any, Dict, List
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet

from betoncheck.tasks.registry import get as get_task

def build_project_report_pdf(out_path: Path, project_dict: Dict[str, Any]) -> None:
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(str(out_path), pagesize=A4, title=f'BetonCheck - {project_dict.get("name","")}')
    flow = []

    flow.append(Paragraph("BetonCheck – Poročilo", styles["Title"]))
    flow.append(Paragraph(f'Projekt: <b>{project_dict.get("name","")}</b>', styles["BodyText"]))
    flow.append(Paragraph(f'Ustvarjeno: {project_dict.get("created_at","")}', styles["BodyText"]))
    flow.append(Paragraph(f'Posodobljeno: {project_dict.get("modified_at","")}', styles["BodyText"]))
    flow.append(Spacer(1, 12))

    for t in project_dict.get("tasks", []):
        if not t.get("include_in_report", True):
            continue
        task_def = get_task(t["definition_id"])
        elements = t.get("elements", [])
        flow.extend(task_def.report_chapter(t.get("title", task_def.meta.name), elements))
        flow.append(PageBreak())

    doc.build(flow)
