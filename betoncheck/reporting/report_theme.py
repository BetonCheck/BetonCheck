"""Typography and print layout shared by all BetonCheck PDF chapters."""

from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, Table, TableStyle

from betoncheck.tasks.concrete_checks import report_font_name


PAGE_SIDE_MARGIN = 50
PAGE_TOP_MARGIN = 66
PAGE_BOTTOM_MARGIN = 54
REPORT_WIDTH = 483
INK = colors.HexColor("#202932")
MUTED = colors.HexColor("#4d5966")
RULE = colors.HexColor("#aebac5")
LIGHT_RULE = colors.HexColor("#d4dce4")
ACCENT = colors.HexColor("#2b5b82")
HEADER_FILL = colors.HexColor("#f4f6f8")
MATH_SIZE = 10.3
MATH_LEADING = 14


def report_type_styles() -> dict[str, ParagraphStyle]:
    font = report_font_name()
    body = ParagraphStyle("ReportBody", fontName=font, fontSize=9.5, leading=13.2, textColor=INK)

    def style(name, size, leading, **kwargs):
        return ParagraphStyle(name, parent=body, fontSize=size, leading=leading, **kwargs)

    return {
        "title": style("ReportTitle", 21, 25, fontName=font + "Bold"),
        "project": style("ReportProject", 12.5, 17),
        "chapter": style("ReportChapter", 12, 15.5, fontName=font + "Bold",
                         spaceBefore=11, spaceAfter=5, keepWithNext=True),
        "element": style("ReportElement", 10.5, 14, fontName=font + "Bold",
                         spaceBefore=8, spaceAfter=3.5, keepWithNext=True),
        "heading": style("ReportHeading", 9.5, 12.5, fontName=font + "Bold",
                         spaceBefore=6, spaceAfter=3, keepWithNext=True),
        "body": body,
        "contents": style("ReportContents", 9.25, 13.2, rightIndent=23),
        "caption": style("ReportCaption", 8.3, 10.8, textColor=MUTED),
        "figure_caption": style("ReportFigureCaption", 8.4, 11, fontName=font + "Italic",
                                alignment=TA_CENTER, textColor=MUTED),
        "cell": style("ReportCell", 8.9, 12),
        "number": style("ReportNumber", 8.9, 12, alignment=TA_RIGHT, splitLongWords=False),
        "headcell": style("ReportHeaderCell", 8.6, 11.5, fontName=font + "Bold"),
        "headnumber": style("ReportHeaderNumber", 8.6, 11.5, fontName=font + "Bold", alignment=TA_RIGHT),
    }


def para(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(text), style)


def table_rules(*, header=True):
    rules = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, LIGHT_RULE),
    ]
    if header:
        rules.extend([
            ("BACKGROUND", (0, 0), (-1, 0), HEADER_FILL),
            ("LINEABOVE", (0, 0), (-1, 0), 0.6, RULE),
            ("LINEBELOW", (0, 0), (-1, 0), 0.5, RULE),
        ])
    return rules


def formatted_table(rows, widths, *, highlight=None):
    table = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
    rules = table_rules()
    if highlight is not None:
        rules.append(("LINEBELOW", (0, highlight), (-1, highlight), 0.55, ACCENT))
    table.setStyle(TableStyle(rules))
    return table


def plain_block(*, top=0, bottom=0):
    return TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), top),
        ("BOTTOMPADDING", (0, 0), (-1, -1), bottom),
    ])
