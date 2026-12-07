"""Typeset the notation stored by the calculation engine without changing its values."""

from pathlib import Path
import re
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, Table, TableStyle


_FONT = "BetonCheckEquation"
INK = colors.HexColor("#172944")
MUTED = colors.HexColor("#4b6078")
RULE = colors.HexColor("#bccada")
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
    if _FONT not in pdfmetrics.getRegisteredFontNames():
        path = Path(__file__).with_name("fonts") / "DejaVuSans.ttf"
        pdfmetrics.registerFont(TTFont(_FONT, str(path)))
    return _FONT


def formula_style(*, size: float = 11, alignment: int = 0) -> ParagraphStyle:
    return ParagraphStyle(
        "BetonCheckFormula", fontName=equation_font(), fontSize=size, leading=size * 1.4,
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
    symbols = r"[\w.,]+"
    if not (
        re.fullmatch(symbols, denominator)
        or denominator[:1] in _PAIRS and denominator.endswith(_PAIRS[denominator[0]])
        and not _top_level(denominator, " ")
    ):
        return None
    return lhs, numerator, denominator


def fraction_equation(left: str, numerator: str, denominator: str, right: str, width: float, *, formatted=True):
    """Return a print-ready stacked fraction when it fits the available line."""
    font = equation_font()
    size = 11
    widths = [pdfmetrics.stringWidth(text, font, size) for text in (left, numerator, denominator, right)]
    columns = [widths[0] + 20, max(widths[1:3]) + 18, widths[3] + 22 if right else 2]
    if sum(columns) > width:
        return None
    plain = math_markup if formatted else escape
    fraction = Table([
        [Paragraph(plain(numerator), formula_style(alignment=1))],
        [Paragraph(plain(denominator), formula_style(alignment=1))],
    ], colWidths=[columns[1]])
    fraction.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (0, 0), 0.65, INK),
        ("TOPPADDING", (0, 0), (-1, -1), 0.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0.5),
    ]))
    line = Table([[
        Paragraph(math_markup(left), formula_style(alignment=2)),
        fraction,
        Paragraph(escape(right), formula_style()) if right else "",
    ]], colWidths=columns, hAlign="LEFT")
    line.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (1, 0), (1, 0), 0),
        ("RIGHTPADDING", (1, 0), (1, 0), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return line


def equation_flowable(formula: str, width: float):
    expression, note = formula, ""
    semicolons = _top_level(formula, ";")
    if len(semicolons) == 1:
        at = semicolons[0]
        suffix = formula[at + 1:].strip()
        if suffix and suffix[0].islower() and not any(op in suffix for op in ("=", "≤", "≥", "×", "/")):
            expression, note = formula[:at], suffix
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
                         style=[("TOPPADDING", (0, 0), (-1, -1), 0.5),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 0.5),
                                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                ("RIGHTPADDING", (0, 0), (-1, -1), 0)])
    return Paragraph(math_markup(formula), formula_style())
