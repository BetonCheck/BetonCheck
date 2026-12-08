"""Typeset the notation stored by the calculation engine without changing its values."""

from pathlib import Path
import re
from threading import Lock
from xml.sax.saxutils import escape

from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, Table, TableStyle

from betoncheck.reporting.report_theme import INK, MATH_LEADING, MATH_SIZE, MUTED, plain_block


_FONT = "BetonCheckEquation"
_font_lock = Lock()
GREEK = dict(zip(
    ("alpha", "beta", "gamma", "delta", "Delta", "epsilon", "eta", "theta", "kappa", "lambda",
     "nu", "xi", "pi", "rho", "sigma", "phi", "psi", "zeta"),
    "αβγδΔεηθκλνξπρσφψζ",
))
SYMBOLS = {
    "fck": ("f", "ck"), "fcd": ("f", "cd"), "fcm": ("f", "cm"), "fct": ("f", "ct"),
    "fctm": ("f", "ctm"), "fctd": ("f", "ctd"), "fbd": ("f", "bd"),
    "fyk": ("f", "yk"), "fyd": ("f", "yd"), "fywd": ("f", "ywd"), "fywk": ("f", "ywk"),
    "Ac": ("A", "c"), "Ac0": ("A", "c0"), "Ac1": ("A", "c1"),
    "As": ("A", "s"), "Asl": ("A", "sl"), "Asw": ("A", "sw"),
    "Es": ("E", "s"), "Ec": ("E", "c"), "Ecm": ("E", "cm"),
    "MEd": ("M", "Ed"), "MRd": ("M", "Rd"), "MA": ("M", "A"), "MB": ("M", "B"),
    "Mcr": ("M", "cr"), "Mmin": ("M", "min"), "Mmax": ("M", "max"), "M0Ed": ("M", "0Ed"),
    "Ms": ("M", "s"), "Mc": ("M", "c"), "NEd": ("N", "Ed"), "NB": ("N", "B"), "Nc": ("N", "c"),
    "Ns": ("N", "s"), "Nmax": ("N", "max"), "Nmin": ("N", "min"),
    "VEd": ("V", "Ed"), "VRd": ("V", "Rd"), "vEd": ("v", "Ed"), "vRd": ("v", "Rd"),
    "vmin": ("v", "min"), "Ed": ("E", "d"), "Rd": ("R", "d"),
    "FEd": ("F", "Ed"), "FRdu": ("F", "Rdu"), "TRd": ("T", "Rd"),
    "cnom": ("c", "nom"), "cmin": ("c", "min"), "hc": ("h", "c"),
    "lb": ("l", "b"), "lbd": ("l", "bd"), "sr": ("s", "r"), "wk": ("w", "k"),
    "Ic": ("I", "c"), "Is": ("I", "s"), "Kc": ("K", "c"), "CRd": ("C", "Rd"),
}
OPERATORS = {"sqrt": "√", "integral": "∫", "suma": "∑", "sum": "∑"}
_WORD = r"[A-Za-zČŠŽčšž][A-Za-zČŠŽčšž0-9_]*"
_TOKEN = re.compile(rf"{_WORD}(?:,{_WORD})*|\^\([^()]+\)|\^(?:[+-]?\d+(?:[,.]\d+)?|{_WORD})")
_INDEXES = set("c cs d dur e eff ef i inst j k l lim max mej min neto nom p rač req rqd s t y z razd dej".split())
_PAIRS = {"(": ")", "[": "]", "{": "}"}


def equation_font() -> str:
    with _font_lock:
        if _FONT not in pdfmetrics.getRegisteredFontNames():
            path = Path(__file__).with_name("fonts") / "DejaVuSans.ttf"
            pdfmetrics.registerFont(TTFont(_FONT, str(path)))
    return _FONT


def formula_style(*, size: float = MATH_SIZE, alignment: int = 0) -> ParagraphStyle:
    return ParagraphStyle(
        "BetonCheckFormula", fontName=equation_font(), fontSize=size, leading=size * MATH_LEADING / MATH_SIZE,
        alignment=alignment, textColor=INK, splitLongWords=False,
    )


def math_markup(formula: str) -> str:
    result = []
    end = 0
    for match in _TOKEN.finditer(formula):
        result.append(escape(formula[end:match.start()]))
        token = match.group()
        if token.startswith("^"):
            value = token[1:].strip("()")
            result.append(f"<super>{escape(value)}</super>")
        else:
            result.append(_symbol_markup(token))
        end = match.end()
    result.append(escape(formula[end:]))
    return "".join(result)


def _symbol_markup(token: str) -> str:
    if token in OPERATORS:
        return OPERATORS[token]
    if "," in token:
        first, *extra = token.split(",")
        root = first.split("_", 1)[0]
        if (root in SYMBOLS or root in GREEK or "_" in first) and all(index in _INDEXES for index in extra):
            visual, indexes = _symbol_parts(first)
            index = ",".join(filter(None, (indexes, *extra)))
            return f"{escape(visual)}<sub>{escape(index)}</sub>"
        return ",".join(_symbol_markup(piece) for piece in token.split(","))
    visual, index = _symbol_parts(token)
    return f"{escape(visual)}<sub>{escape(index)}</sub>" if index else escape(visual)


def _symbol_parts(token: str) -> tuple[str, str]:
    root, separator, extra = token.partition("_")
    visual, index = SYMBOLS.get(root, (GREEK.get(root, root), ""))
    if separator and (root in SYMBOLS or root in GREEK or len(root) == 1 or len(root) == 2 and root[-1].isdigit()):
        index = ",".join(filter(None, (index, *extra.split("_"))))
    elif separator:
        return token, ""
    return visual, index


def _top_level(text: str, separators: str) -> list[int]:
    nesting = []
    marks = []
    for index, character in enumerate(text):
        if character in _PAIRS:
            nesting.append(_PAIRS[character])
        elif nesting and character == nesting[-1]:
            nesting.pop()
        elif not nesting and character in separators:
            marks.append(index)
    return marks


def standalone_fraction(formula: str) -> tuple[str, str, str] | None:
    equals = _top_level(formula, "=")
    if len(equals) != 1 or _top_level(formula, ";"):
        return None
    at = equals[0]
    lhs, rhs = formula[:at].strip(), formula[at + 1:].strip()
    slashes = _top_level(rhs, "/")
    if len(slashes) != 1 or any(index > 0 for index in _top_level(rhs, "+−-")):
        return None
    slash = slashes[0]
    if any(index > slash for index in _top_level(rhs, "×*÷")):
        return None
    numerator, denominator = rhs[:slash].strip(), rhs[slash + 1:].strip()
    if not lhs or not numerator or not denominator:
        return None
    # A trailing EC reference or explanatory phrase remains inline instead of becoming a denominator.
    symbols = r"(?:[\w.,]+|[+−-]?\d+(?:[.,]\d+)?\u00a0[\w°µ²³⁴]+)"
    if not (
        re.fullmatch(symbols, denominator)
        or denominator[:1] in _PAIRS and denominator.endswith(_PAIRS[denominator[0]])
        and not _top_level(denominator, " ")
    ):
        return None
    return lhs, numerator, denominator


def measurement_markup(text: str) -> str:
    def printed_units(value):
        markup = escape(value.replace(" ", "\u00a0"))
        return re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹]", lambda match: f"<super>{'⁰¹²³⁴⁵⁶⁷⁸⁹'.index(match[0])}</super>", markup)

    value = re.fullmatch(r"([-−+]?\d+(?:[.,]\d+)?)[eE]([+-]?\d+)(.*)", text)
    if value:
        magnitude, exponent, unit = value.groups()
        return f"{escape(magnitude)} × 10<super>{int(exponent)}</super>{printed_units(unit)}"
    return printed_units(text)


def fraction_equation(left: str, numerator: str, denominator: str, right: str, width: float, *, formatted=True,
                      symbolic=None):
    """Return a print-ready stacked fraction when it fits the available line."""
    font = equation_font()
    def measure(text):
        return pdfmetrics.stringWidth(text, font, MATH_SIZE)

    groups = [(numerator, denominator, math_markup if formatted else measurement_markup)]
    if symbolic:
        groups.insert(0, (*symbolic, math_markup))
    cells = [Paragraph(math_markup(left), formula_style(alignment=2))]
    columns = [measure(left) + 10]
    for top, bottom, markup in groups:
        cell_width = max(measure(top), measure(bottom)) + 12
        fraction = Table([[Paragraph(markup(value), formula_style(alignment=1))] for value in (top, bottom)],
                         colWidths=[cell_width], style=[
                             ("LINEBELOW", (0, 0), (0, 0), 0.55, INK),
                             ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                         ])
        cells.append(fraction)
        columns.append(cell_width)
        if symbolic and len(cells) == 2:
            cells.append(Paragraph("=", formula_style(alignment=1)))
            columns.append(16)
    if right:
        cells.append(Paragraph(escape(right), formula_style()))
        columns.append(measure(right) + 12)
    if sum(columns) > width:
        return None
    line = Table([cells], colWidths=columns, hAlign="LEFT", style=plain_block())
    line.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                              ("RIGHTPADDING", (0, 0), (0, 0), 4),
                              ("LEFTPADDING", (-1, 0), (-1, 0), 4 if right else 0)]))
    return line


def equation_flowable(formula: str, width: float):
    expression, note = formula, ""
    semicolons = _top_level(formula, ";")
    if len(semicolons) == 1:
        at = semicolons[0]
        suffix = formula[at + 1:].strip()
        if suffix and suffix[0].islower() and not any(op in suffix for op in ("=", "≤", "≥", "×", "/")):
            expression, note = formula[:at], suffix
    clause = re.search(r"\s+(\((?:EC[02]\s+)?\d+(?:\.\d+)+(?:[a-zA-Z])?\))$", expression)
    if clause:
        expression, note = expression[:clause.start()], "  ".join(filter(None, (clause.group(1), note)))
    fraction = standalone_fraction(expression)
    if fraction is not None:
        lhs, numerator, denominator = fraction
        line = fraction_equation(f"{lhs} =", numerator, denominator, "", width)
        if line is not None:
            if not note:
                return line
            explanation = formula_style(size=8)
            explanation.textColor = MUTED
            return Table([[line], [Paragraph(escape(note), explanation)]], colWidths=[width],
                         style=plain_block(bottom=0.5))
    return Paragraph(math_markup(formula), formula_style())
