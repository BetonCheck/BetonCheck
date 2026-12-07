from __future__ import annotations

from collections import Counter
from datetime import datetime
from math import isfinite
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import Flowable, Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from betoncheck.core.models import INCOMPLETE, INVALID, RESULT_STATUSES, STALE, UNSUPPORTED
from betoncheck.localization import report_language, report_tr
from betoncheck.reporting.compact_report import (
    ACCENT, MUTED, REPORT_WIDTH, RULE, checks_for, compact_chapter, element_status,
    formatted_table, governing_check, para, report_type_styles, status_badge,
)
from betoncheck.reporting.element_diagram import element_views
from betoncheck.tasks.concrete_checks import CHECK_SCOPE, display_ratio, report_font_name
from betoncheck.core.calculation import publish_record
from betoncheck.tasks.registry import all_tasks


class ChapterBookmark(Flowable):
    def __init__(self, destination: str, title: str):
        super().__init__()
        self.destination = destination
        self.title = title

    def draw(self):
        self.canv.bookmarkHorizontal(self.destination, 0, 7)
        self.canv.addOutlineEntry(self.title, self.destination)


def _page_chrome(canvas, document) -> None:
    canvas.saveState()
    font = report_font_name()
    left = document.leftMargin + 6
    right = left + REPORT_WIDTH
    header_y = document.pagesize[1] - 33
    canvas.setStrokeColor(RULE)
    canvas.setLineWidth(0.55)
    canvas.line(left, header_y - 9, right, header_y - 9)
    canvas.line(left, 45, right, 45)
    canvas.setFont(font + "Bold", 9)
    canvas.setFillColor(ACCENT)
    canvas.drawString(left, header_y, "BETONCHECK")
    canvas.setFont(font, 8)
    canvas.setFillColor(MUTED)
    canvas.drawRightString(right, header_y, report_tr("ARMIRANOBETONSKE KONSTRUKCIJE"))
    reference = document.project_reference
    if stringWidth(reference, font, 8) > 350:
        reference = reference[:160]
        while stringWidth(reference + "…", font, 8) > 350:
            reference = reference[:-1]
        reference += "…"
    if reference:
        canvas.drawString(left, 32, reference)
    canvas.drawRightString(right, 32, f"{report_tr('Stran')} {document.page}")
    canvas.restoreState()


def _display_date(value: str) -> str:
    try:
        return datetime.fromisoformat(value).strftime("%d.%m.%Y %H:%M")
    except (ValueError, TypeError):
        return str(value or "-")


def _project_logo(path: str) -> Image | None:
    if not path:
        return None

    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QImage

    logo = QImage(path)
    if logo.isNull():
        return None
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    if not logo.save(buffer, "PNG"):
        return None
    scale = min(144 / logo.width(), 54 / logo.height(), 1)
    image = Image(BytesIO(bytes(buffer.data())), logo.width() * scale, logo.height() * scale)
    image.hAlign = "LEFT"
    return image


def build_project_report_pdf(
    out_path: Path, project_dict: dict, *, include_sketches: bool = False, detailed: bool = False,
) -> None:
    with report_language(project_dict.get("report_language", "sl")):
        _build_project_report_pdf(out_path, project_dict, include_sketches, detailed)


def _build_project_report_pdf(out_path: Path, project_dict: dict, include_sketches: bool, detailed: bool) -> None:
    config = project_dict.get("report_configuration") or {}
    include_interaction = project_dict.get("report_interaction_diagrams", config.get("interaction_diagrams", True))
    styles = report_type_styles()
    project_name = str(project_dict.get("name") or report_tr("Projekt"))
    author = str(project_dict.get("author") or "")
    reference = str(project_dict.get("reference") or "")
    revision = str(project_dict.get("revision") or "")
    client = str(project_dict.get("client") or "")
    notes = str(project_dict.get("report_notes") or "")
    tasks = [task for task in project_dict.get("tasks", []) if task.get("include_in_report", True)]
    flow = [ChapterBookmark("pregled", report_tr("Pregled kontrol"))]
    title = [para(report_tr("Računsko poročilo"), styles["title"]), Spacer(1, 4), para(project_name, styles["project"])]
    logo = _project_logo(project_dict.get("company_logo_path", ""))
    if logo is not None:
        cap = Table([[title, logo]], colWidths=[REPORT_WIDTH - 153, 153], hAlign="LEFT")
        cap.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ]))
        flow.append(cap)
    else:
        flow.extend(title)
    flow.append(Spacer(1, 10))
    metadata = [
        (label, value) for label, value in (
            ("Oznaka projekta", reference), ("Revizija", revision), ("Naročnik", client), ("Pripravil", author),
            ("Posodobljeno", _display_date(project_dict.get("modified_at"))),
        ) if value
    ]
    info_rows = [
        [para(report_tr(label), styles["caption"]), para(value, styles["body"])]
        for label, value in metadata
    ]
    info = Table(info_rows, colWidths=[111, REPORT_WIDTH - 111], hAlign="LEFT")
    info.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 0.6, RULE), ("LINEBELOW", (0, -1), (-1, -1), 0.6, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    flow.append(info)
    if notes:
        flow.extend([
            Spacer(1, 9), para(report_tr("Opombe"), styles["heading"]),
            Paragraph("<br/>".join(escape(line) for line in notes.splitlines()), styles["body"]),
        ])
    flow.extend([Spacer(1, 13), para(report_tr("Pregled kontrol"), styles["chapter"]), Spacer(1, 5)])

    headings = ("Kontrola", "Elementi", "Merodajna izk.", "Status")
    rows = [[para(report_tr(heading), styles["headcell"]) for heading in headings]]
    total = Counter()
    chapters = []
    definitions = all_tasks()
    unsupported = []
    for index, task in enumerate(tasks, 1):
        definition = definitions.get(task["definition_id"])
        title = report_tr(task.get("title") or (definition.meta.name if definition else task["definition_id"]))
        elements = [publish_record(definition, element) for element in task.get("elements", [])]
        counts = Counter(element["status"] for element in elements)
        if definition is None:
            unsupported.append(title)
        total.update(counts)
        worst = governing_check([row for element in elements for row in checks_for(element)])
        priority = ("NE USTREZA", INVALID, STALE, INCOMPLETE, "NEIZVEDENO", "USTREZA", "IZRAČUNANO")
        status = next((name for name in priority if counts[name]), "NEIZVEDENO") if definition else UNSUPPORTED
        destination = f"kontrola-{index}"
        level = task.get("report_level", "detailed" if detailed else "standard")
        heading = f"{index:02d}  {escape(title)}"
        if level != "summary" and definition:
            heading = f'<link href="#{destination}" color="{ACCENT.hexval()}">{heading}</link>'
        title_link = Paragraph(heading, styles["cell"])
        ratio = "–" if worst is None else display_ratio(worst["ratio"]) if isfinite(worst["ratio"]) else "∞"
        rows.append([title_link, para(str(len(elements)), styles["cell"]), para(ratio, styles["cell"]),
                     status_badge(status, styles["cell"])])
        bookmark = ChapterBookmark(destination, title)
        if level == "summary" or definition is None:
            continue
        if level == "detailed":
            chapter = definition.report_chapter(
                title, elements, include_sketches=include_sketches and bool(element_views(definition.meta.id)),
                include_interaction=include_interaction,
            )
            chapters.extend([PageBreak(), bookmark, *chapter])
        else:
            chapters.extend(compact_chapter(definition, title, elements, include_sketches, include_interaction,
                                            styles, index, bookmark))

    if tasks:
        flow.append(formatted_table(rows, [248, 64, 89, 82]))
        flow.extend([
            Spacer(1, 6),
            para("  ·  ".join(f"{report_tr(status)} {total[status]}" for status in RESULT_STATUSES if total[status])
                 or report_tr("Elementi še niso dodani."), styles["caption"]),
        ])
    else:
        flow.append(para(report_tr("V poročilo ni vključena nobena kontrola."), styles["body"]))
    if unsupported:
        message = report_tr("Trenutna izdaja ne podpira teh kontrol: {controls}.", controls=", ".join(unsupported))
        flow.extend([Spacer(1, 5), para(message, styles["body"])])
    omitted_chapters = project_dict.get("omitted_chapters", 0)
    omitted_elements = project_dict.get("omitted_elements", 0)
    if omitted_chapters or omitted_elements:
        omitted_failures = project_dict.get("omitted_failures", 0)
        exclusion = report_tr("Izpuščeno iz poročila · poglavja {chapters}, elementi {elements}.",
                              chapters=omitted_chapters, elements=omitted_elements)
        flow.extend([Spacer(1, 7), para(exclusion, styles["body"])])
        if omitted_failures:
            flow.append(para(report_tr("Med izpuščenimi elementi jih {count} ne ustreza kontroli.",
                                       count=omitted_failures), styles["body"]))
        if omitted_pending := project_dict.get("omitted_pending", 0):
            flow.append(para(report_tr("Med izpuščenimi elementi jih {count} nima veljavnega izračuna.",
                                       count=omitted_pending), styles["body"]))
    flow.extend([Spacer(1, 5), para(report_tr(CHECK_SCOPE), styles["caption"]), Spacer(1, 15), *chapters])

    with TemporaryDirectory(prefix=".betoncheck-pdf-", dir=out_path.parent) as temp_dir:
        draft = Path(temp_dir) / out_path.name
        document = SimpleDocTemplate(
            str(draft), pagesize=A4, title=f"BetonCheck - {project_name}", author=author,
            leftMargin=50, rightMargin=50, topMargin=53, bottomMargin=58,
        )
        document.project_reference = "  ·  ".join(filter(None, (reference, f"{report_tr('Revizija')} {revision}" if revision else "")))
        document.build(flow, onFirstPage=_page_chrome, onLaterPages=_page_chrome)
        draft.replace(out_path)
