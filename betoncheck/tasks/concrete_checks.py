from __future__ import annotations

from dataclasses import dataclass
from math import isfinite, pi, sqrt
from pathlib import Path
from threading import Lock
from typing import Callable
from xml.sax.saxutils import escape

from betoncheck.core.numeric_input import parse_number
from betoncheck.localization import report_tr

from .base import TaskMeta


DESIGN_BASIS = (
    "MSN • EN 1992-1-1:2004 + AC:2010, prva generacija. "
    "Uporabljene so priporočene vrednosti EC2; faktorje materiala preverite za projekt."
)
PDF_SYMBOLS = str.maketrans({
    "α": "alpha_", "β": "beta", "γ": "gamma_", "θ": "theta", "ρ": "rho_",
    "φ": "phi", "π": "pi", "Δ": "Delta ", "√": "sqrt ", "‰": " promila",
    "ν": "nu ", "ξ": "xi ", "ψ": "psi", "σ": "sigma", "λ": "lambda", "ε": "epsilon", "⁴": "^4",
})
CHECK_SCOPE = (
    "Status velja za prikazane kontrole. Za projektiranje preverite veljavno izdajo "
    "standarda, nacionalni dodatek, detajliranje in zahteve za obravnavani element."
)
NO_RESULT = "NEIZVEDENO"
_report_fonts_lock = Lock()


class FieldInputError(ValueError):
    def __init__(self, key: str, message: str):
        super().__init__(message)
        self.key = key


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    unit: str
    default: float | None
    minimum: float
    maximum: float
    optional: bool = False
    choices: tuple[str, ...] = ()

    def read(self, inputs: dict) -> float | None:
        raw = str(inputs.get(self.key, "")).strip()
        if not raw and (self.default is None or self.optional):
            return None
        try:
            value = float(raw.replace(",", ".")) if self.choices else parse_number(raw, self.unit)
        except ValueError:
            raise FieldInputError(self.key, f"{self.label} — vnesite število ali računski izraz z ustrezno enoto.") from None
        if not isfinite(value) or not self.minimum <= value <= self.maximum:
            bounds = f"{self.minimum:g} do {self.maximum:g} {self.unit}".rstrip()
            raise FieldInputError(self.key, f"{self.label} — dovoljeni razpon je {bounds}.")
        if self.choices and value != int(value):
            raise FieldInputError(self.key, f"{self.label} — izberite možnost s seznama.")
        return value

    def display_input(self, value) -> str:
        raw = str(value).strip()
        try:
            number = self.read({self.key: raw})
        except ValueError:
            return f"{raw[:32]} {self.unit}".rstrip() if raw else "–"
        if number is None:
            return "–"
        if self.choices:
            if number.is_integer() and 1 <= number <= len(self.choices):
                return self.choices[int(number) - 1]
            return "–"
        return f"{number:.8g} {self.unit}".rstrip().replace(".", ",")


MATERIAL = (
    Field("fck", "fck · tlačna trdnost betona", "MPa", 30, 12, 50),
    Field("gamma_c", "γc · delni faktor za beton", "", 1.5, 1, 3),
    Field("alpha_cc", "αcc · faktor tlačne trdnosti", "", 1, 0.5, 1),
)
STEEL = (
    Field("fyk", "fyk · meja tečenja jekla", "MPa", 500, 400, 600),
    Field("gamma_s", "γs · delni faktor za jeklo", "", 1.15, 1, 2),
)


@dataclass(frozen=True)
class ConcreteCheck:
    meta: TaskMeta
    fields: tuple[Field, ...]
    evaluate: Callable
    basis: str = DESIGN_BASIS
    sources: str = ""
    examples: tuple[tuple[str, dict], ...] = ()

    def default_element_inputs(self) -> dict:
        return {field.key: field.default if field.default is not None else "" for field in self.fields}

    def default_chosen_reinf(self) -> dict:
        return {}

    def normalized_inputs(self, inputs: dict, chosen_reinf: dict) -> dict:
        values = self.default_element_inputs() | inputs
        return {field.key: field.read(values) for field in self.fields}

    def run(self, inputs: dict, chosen_reinf: dict) -> dict:
        values = self.normalized_inputs(inputs, chosen_reinf)
        evaluation = self.evaluate(values)
        if isinstance(evaluation, dict):
            return evaluation
        checks, details, steps = evaluation
        return {"checks": checks, "details": details, "steps": steps}

    def summarize_status(self, results: dict) -> str:
        if not results.get("checks"):
            return "IZRAČUNANO" if results.get("steps") else NO_RESULT
        return "USTREZA" if all(row["ratio"] <= 1 for row in results["checks"]) else "NE USTREZA"

    def report_chapter(self, task_title: str, elements: list[dict], *, include_sketches: bool = False,
                       include_interaction: bool = True) -> list:
        from reportlab.lib import colors
        from reportlab.platypus import KeepTogether, PageBreak, Paragraph, Spacer, Table, TableStyle

        from betoncheck.reporting.element_diagram import report_element_sketches

        styles = report_styles()
        font_name = styles["BodyText"].fontName

        flow = [Paragraph(escape(task_title), styles["Heading2"])]
        has_diagram = include_interaction and any(element.get("results", {}).get("interaction") for element in elements)
        descriptions = (self.basis, CHECK_SCOPE) if has_diagram else (self.basis, self.meta.description, CHECK_SCOPE)
        for description in descriptions:
            flow.append(Paragraph(escape(report_tr(description).translate(PDF_SYMBOLS)), styles["BodyText"]))
        for index, element in enumerate(elements):
            results = element.get("results", {})
            interaction = results.get("interaction") if include_interaction else None
            if index and interaction:
                flow.append(PageBreak())
                flow.append(Paragraph(escape(task_title), styles["Heading2"]))
            status = report_tr(element.get("status") or self.summarize_status(results))
            name = escape(element.get("name", "Element"))
            flow.append(Paragraph(f"{name} · {status}", styles["Heading3"]))
            inputs = element.get("inputs", {})
            input_pairs = []
            for field in self.fields:
                input_pairs.append(f"{report_tr(field.label)} = {report_tr(field.display_input(inputs.get(field.key, '')))}")
            input_text = Paragraph(escape("  |  ".join(input_pairs).translate(PDF_SYMBOLS)), styles["BodyText"])
            if self.meta.id == "sls_rect":
                from betoncheck.reporting.compact_report import rectangular_inputs_table

                flow.extend([rectangular_inputs_table(self, element), Spacer(1, 5)])
            elif not interaction:
                flow.append(input_text)
            if not results.get("checks"):
                if results.get("steps"):
                    flow.append(Paragraph(escape(report_tr(results["details"]).translate(PDF_SYMBOLS)), styles["BodyText"]))
                    flow.extend(report_trace(results, self.sources))
                if include_sketches:
                    flow.extend(report_element_sketches(self, element))
                continue
            flow.append(Paragraph(escape(report_tr(results["details"]).translate(PDF_SYMBOLS)), styles["BodyText"]))
            rows = [[report_tr(heading) for heading in ("Kontrola", "Zahteva", "Meja", "Izkoriščenost", "Status")]]
            for row in results["checks"]:
                rows.append([
                    Paragraph(escape(report_tr(row["label"])), styles["BodyText"]),
                    display_value(row["demand"], row["unit"]),
                    display_value(row["limit"], row["unit"]),
                    display_ratio(row["ratio"]),
                    "OK" if row["ratio"] <= 1 else report_tr("NI OK"),
                ])
            table = Table(rows, colWidths=(145, 85, 85, 77, 48), repeatRows=1, hAlign="LEFT")
            table.setStyle(TableStyle([
                ("FONTNAME", (0, 0), (-1, -1), font_name),
                ("FONTSIZE", (1, 0), (-1, -1), 9),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eaf0f6")),
                ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f7f9")]),
            ]))
            flow.extend([Spacer(1, 5), table, Spacer(1, 8)])
            if interaction:
                from betoncheck.reporting.interaction_plot import interaction_drawing

                moment, normal = interaction["load"]
                demand = f"Vnesena kombinacija · M = {display_value(moment, 'kNm')}, N = {display_value(normal, 'kN')}."
                drawing = interaction_drawing(interaction)
                drawing.scale(0.88, 0.88)
                drawing.width *= 0.88
                drawing.height *= 0.88
                flow.append(KeepTogether([
                    Paragraph(report_tr("Interakcijski diagram N–M"), styles["Heading3"]),
                    drawing,
                    Paragraph(escape(report_tr(demand)), styles["BodyText"]),
                ]))
                flow.extend([PageBreak(), Paragraph(name, styles["Heading2"]),
                             Paragraph(report_tr("Vhodni podatki"), styles["Heading3"]), input_text])
            flow.extend(report_trace(results, self.sources, context=name if interaction else ""))
            if include_sketches:
                flow.extend(report_element_sketches(self, element))
        return flow


def report_font_name() -> str:
    from reportlab import __file__ as reportlab_path
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    font_name = "BetonCheckVera"
    with _report_fonts_lock:
        if font_name not in pdfmetrics.getRegisteredFontNames():
            font_path = Path(reportlab_path).parent / "fonts" / "Vera.ttf"
            pdfmetrics.registerFont(TTFont(font_name, str(font_path)))
            pdfmetrics.registerFont(TTFont(font_name + "Bold", str(font_path.with_name("VeraBd.ttf"))))
            pdfmetrics.registerFont(TTFont(font_name + "Italic", str(font_path.with_name("VeraIt.ttf"))))
            pdfmetrics.registerFont(TTFont(font_name + "BoldItalic", str(font_path.with_name("VeraBI.ttf"))))
            pdfmetrics.registerFontFamily(font_name, normal=font_name, bold=font_name + "Bold",
                                          italic=font_name + "Italic", boldItalic=font_name + "BoldItalic")
    return font_name


def report_styles():
    from reportlab.lib.styles import getSampleStyleSheet

    font_name = report_font_name()
    styles = getSampleStyleSheet()
    for name in ("Heading2", "Heading3", "BodyText"):
        styles[name].fontName = font_name
    styles["Title"].fontName = font_name + "Bold"
    return styles


def report_trace(results: dict, sources: str = "", context: str = "") -> list:
    from reportlab.lib import colors
    from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

    from betoncheck.reporting.equations import formula_style, math_markup

    styles = report_styles()
    body = styles["BodyText"]
    if context:
        body.fontSize, body.leading = 9, 11

    def paragraph(value: str):
        return Paragraph(escape(report_tr(value).translate(PDF_SYMBOLS)), body)

    flow = [Paragraph(report_tr("Postopek izračuna"), styles["Heading3"])]
    if sources:
        flow.append(paragraph(sources))
    steps = results.get("steps")
    if not steps:
        flow.append(paragraph("Za prikaz formul ponovno izračunajte kontrolo v BetonChecku."))
        return flow
    rows = [[paragraph(value) for value in ("Vmesna količina", "Formula ali postopek", "Vrednost")]]
    if context:
        rows.insert(0, [Paragraph(context, body), "", ""])
    for entry in steps:
        values = (entry["label"], entry["formula"], display_value(entry["value"], entry["unit"]))
        label, formula, value = values
        rows.append([
            paragraph(label),
            Paragraph(math_markup(report_tr(formula)), formula_style(size=body.fontSize)),
            Paragraph(escape(value), formula_style(size=body.fontSize)),
        ])
    table = Table(rows, colWidths=(110, 239, 91), repeatRows=2 if context else 1, hAlign="LEFT")
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eaf0f6")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f7f9")]),
    ]
    if context:
        style.extend([
            ("SPAN", (0, 0), (-1, 0)),
            ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#eaf0f6")),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ])
    table.setStyle(TableStyle(style))
    flow.extend([Spacer(1, 5), table, Spacer(1, 8)])
    return flow


def display_value(value: float, unit: str) -> str:
    return f"{value:.5g} {unit}".rstrip().replace(".", ",")


def display_ratio(ratio: float) -> str:
    percent = f"{ratio:.1%}"
    if percent == "100.0%" and ratio > 1:
        return ">100 %"
    return percent.replace(".", ",").replace("%", " %")


def check(label: str, demand: float, limit: float, unit: str = "") -> dict:
    return {"label": label, "demand": demand, "limit": limit, "unit": unit, "ratio": demand / limit}


def step(label: str, formula: str, value: float, unit: str = "") -> dict:
    return {"label": label, "formula": formula, "value": value, "unit": unit}


def concrete_strength(values: dict) -> float:
    return values["alpha_cc"] * values["fck"] / values["gamma_c"]


def flexure(values: dict, width: float, moment_unit: str) -> tuple[list[dict], str, list[dict]]:
    h, d, steel_area = values["h"], values["d"], values["As"]
    if d >= h:
        raise ValueError("Statična višina d mora biti manjša od višine prereza h.")
    fck, fyk = values["fck"], values["fyk"]
    fcd = concrete_strength(values)
    fyd = fyk / values["gamma_s"]

    # EC2 3.1.7 and 6.1, rectangular stress block for fck <= 50 MPa.
    # Limit x/d to both the steel-yield condition and the adopted 0.45 model bound.
    x = steel_area * fyd / (0.8 * width * fcd)
    x_limit = d * min(0.45, 0.0035 / (0.0035 + fyd / 200_000))
    x_resistance = min(x, x_limit)
    moment_resistance = 0.8 * x_resistance * width * fcd * (d - 0.4 * x_resistance) / 1e6
    fctm = 0.30 * fck ** (2 / 3)
    minimum_steel = max(0.26 * fctm / fyk, 0.0013) * width * d
    steel_unit = "mm²/m" if moment_unit.endswith("/m") else "mm²"

    checks = [
        check("Upogib |MEd| / MRd", abs(values["MEd"]), moment_resistance, moment_unit),
        check("Najmanjša natezna armatura", minimum_steel, steel_area, steel_unit),
        check("Največja natezna armatura", steel_area, 0.04 * width * h, steel_unit),
        check("Meja modela upogiba x/d", x / d, x_limit / d),
    ]
    face = "spodaj" if values["MEd"] >= 0 else "zgoraj"
    details = (
        f"Natezna stran {face}. fcd = {display_value(fcd, 'MPa')}, "
        f"fyd = {display_value(fyd, 'MPa')}. "
        "Pri preseženi meji x/d je prikazana mejna nosilnost računskega modela."
    )
    return checks, details, [
        step("Projektna trdnost betona", "fcd = alpha_cc × fck / gamma_c", fcd, "MPa"),
        step("Projektna trdnost jekla", "fyd = fyk / gamma_s", fyd, "MPa"),
        step("Globina nevtralne osi", "x = As × fyd / (0,8 × b × fcd)", x, "mm"),
        step("Omejitev globine v modelu", "x_mej = d × min(0,45; 0,0035 / (0,0035 + fyd/Es))", x_limit, "mm"),
        step("Upogibna nosilnost prereza", "MRd = 0,8 × x_rač × b × fcd × (d − 0,4 × x_rač), kjer x_rač = min(x; x_mej)", moment_resistance, moment_unit),
        step("Najmanjša natezna armatura", "As,min = max(0,26 × fctm/fyk; 0,0013) × b × d", minimum_steel, steel_unit),
    ]


def beam(values: dict) -> tuple[list[dict], str, list[dict]]:
    width, d, fck = values["b"], values["d"], values["fck"]
    checks, details, steps = flexure(values, width, "kNm")

    # EC2 6.2.3 and 9.2.2, vertical links and alpha_cw = 1.
    z = 0.9 * d
    cot = values["cot_theta"]
    fcd = concrete_strength(values)
    fywd = values["fywk"] / values["gamma_s"]
    nu = 0.6 * (1 - fck / 250)
    asw_per_s = values["Asw"] / values["s"]
    vrd_s = asw_per_s * z * fywd * cot / 1e3
    vrd_max = width * z * nu * fcd / (cot + 1 / cot) / 1e3
    min_asw_per_s = 0.08 * sqrt(fck) * width / values["fywk"]

    checks.extend([
        check("Strig |VEd| / VRd,s (stremena)", abs(values["VEd"]), vrd_s, "kN"),
        check("Strig |VEd| / VRd,max (beton)", abs(values["VEd"]), vrd_max, "kN"),
        check("Najmanjša strižna armatura", min_asw_per_s * 1000, asw_per_s * 1000, "mm²/m"),
        check("Vzdolžni razmik stremen", values["s"], 0.75 * d, "mm"),
        check("Prečni razmik krakov stremen", values["st"], min(0.75 * d, 600), "mm"),
    ])
    steps.extend([
        step("Ročica za strig", "z = 0,9 × d", z, "mm"),
        step("Nosilnost stremen", "VRd,s = (Asw/s) × z × fywd × cot theta", vrd_s, "kN"),
        step("Nosilnost tlačne diagonale", "VRd,max = b × z × nu × fcd / (cot theta + 1/cot theta)", vrd_max, "kN"),
        step("Najmanjša strižna armatura", "(Asw/s)min = 0,08 × sqrt(fck) × b / fywk", min_asw_per_s * 1000, "mm²/m"),
        step("Vzdolžna meja razmika", "s_max = 0,75 × d", 0.75 * d, "mm"),
        step("Prečna meja razmika", "st,max = min(0,75 × d, 600 mm)", min(0.75 * d, 600), "mm"),
    ])
    return checks, details, steps


def slab(values: dict) -> tuple[list[dict], str, list[dict]]:
    return flexure(values, 1000, "kNm/m")


def punching(values: dict) -> tuple[list[dict], str, list[dict]]:
    # EC2 6.4.2–6.4.5, full control perimeters and no membrane force.
    dx, dy = values["dx"], values["dy"]
    if max(dx, dy) >= values["h"]:
        raise ValueError("Statični višini dx in dy morata biti manjši od debeline plošče h.")

    d = (dx + dy) / 2
    u0 = 2 * (values["cx"] + values["cy"])
    u1 = u0 + 4 * pi * d
    if values["edge_gap"] <= 2 * d:
        raise ValueError("Polni obseg u1 zahteva, da je prosti rob oddaljen več kot 2d od stebra.")
    opening = values["opening_gap"]
    if opening is not None and opening <= 6 * d:
        raise ValueError("Odprtina v območju 6d zmanjša kontrolni obseg in je zunaj področja modula.")

    fck = values["fck"]
    k = min(1 + sqrt(200 / d), 2)
    rho = min(sqrt(values["rho_x"] * values["rho_y"]) / 100, 0.02)
    vrd_c = max(
        (0.18 / values["gamma_c"]) * k * (100 * rho * fck) ** (1 / 3),
        0.035 * k ** 1.5 * sqrt(fck),
    )
    vrd_max = 0.4 * 0.6 * (1 - fck / 250) * concrete_strength(values)
    weighted_force = values["beta"] * values["VEd"] * 1000
    checks = [
        check("Preboj ob stebru vEd,0 / vRd,max", weighted_force / (u0 * d), vrd_max, "MPa"),
        check("Preboj pri u1 vEd,1 / vRd,c", weighted_force / (u1 * d), vrd_c, "MPa"),
    ]
    details = " · ".join([
        f"d = {display_value(d, 'mm')}",
        f"u0 = {display_value(u0, 'mm')}",
        f"u1 = {display_value(u1, 'mm')}",
        f"ρl = {display_value(100 * rho, '%')}",
    ])
    if checks[0]["ratio"] > 1:
        details += ". Presežena je meja ob stebru. Preverite geometrijo, materiale ali obtežbo."
    elif checks[1]["ratio"] > 1:
        details += ". Pri u1 je potrebna sprememba zasnove ali ločeno dimenzioniranje prebojne armature."
    return checks, details, [
        step("Srednja statična višina", "d = (dx + dy) / 2", d, "mm"),
        step("Obseg ob stebru", "u0 = 2 × (cx + cy)", u0, "mm"),
        step("Kontrolni obseg u1", "u1 = u0 + 4 × π × d", u1, "mm"),
        step("Delež vzdolžne armature", "rho_l = min(sqrt(rho_x × rho_y), 0,02)", rho),
        step("Napetost ob stebru", "vEd,0 = beta × VEd / (u0 × d)", checks[0]["demand"], "MPa"),
        step("Mejna napetost ob stebru", "vRd,max = 0,4 × 0,6 × (1 − fck/250) × fcd", vrd_max, "MPa"),
        step("Napetost na kontrolnem obsegu", "vEd,1 = beta × VEd / (u1 × d)", checks[1]["demand"], "MPa"),
        step("Nosilnost brez prebojne armature", "vRd,c = max(0,18/gamma_c × k × (100 × rho_l × fck)^(1/3); 0,035 × k^1,5 × sqrt(fck))", vrd_c, "MPa"),
    ]


BEAM = ConcreteCheck(
    TaskMeta("rc_beam", "AB nosilec – upogib in strig",
             "Pravokotni prerez brez osne sile, torzije in prednapetja. "
             "Upogib preverja eno natezno armaturo v izbrani kombinaciji, strig pa navpična stremena."),
    (
        Field("b", "b · širina prereza", "mm", 300, 50, 10_000),
        Field("h", "h · višina prereza", "mm", 500, 50, 10_000),
        Field("d", "d · statična višina", "mm", 450, 25, 10_000),
        Field("MEd", "MEd · projektni moment (− zgoraj)", "kNm", 120, -1e6, 1e6),
        Field("VEd", "VEd · projektna prečna sila", "kN", 95, -1e6, 1e6),
        Field("As", "As · vzdolžna natezna armatura", "mm²", 1256.64, 1, 1e6),
        Field("Asw", "Asw · vsota prerezov krakov", "mm²", 100.53, 1, 1e5),
        Field("s", "s · vzdolžni razmik stremen", "mm", 200, 1, 10_000),
        Field("st", "st · prečni razmik krakov", "mm", 220, 1, 10_000),
        Field("cot_theta", "cot θ · naklon tlačne diagonale", "", 2, 1, 2.5),
        Field("fywk", "fywk · meja tečenja stremen", "MPa", 500, 400, 600),
        *MATERIAL,
        *STEEL,
    ),
    beam,
)

SLAB = ConcreteCheck(
    TaskMeta("rc_slab_flexure", "AB plošča – upogib",
             "Pravokotni pas širine 1 m v eni smeri z eno natezno armaturo, brez osne sile in prednapetja."),
    (
        Field("h", "h · debelina plošče", "mm", 200, 50, 5000),
        Field("d", "d · statična višina", "mm", 165, 25, 5000),
        Field("MEd", "MEd · projektni moment (− zgoraj)", "kNm/m", 35, -1e5, 1e5),
        Field("As", "As · natezna armatura na meter", "mm²/m", 565.49, 1, 1e5),
        *MATERIAL,
        *STEEL,
    ),
    slab,
)

PUNCHING = ConcreteCheck(
    TaskMeta("rc_punching", "AB plošča – preboj",
             "Ravna plošča na notranjem pravokotnem stebru, brez prebojne armature in membranskih sil. "
             "Vnesite projektno silo in pripadajoči β za isto kombinacijo. "
             "ρx in ρy sta deleža zasidrane natezne armature v pasovih širine stebra + 3d na vsaki strani."),
    (
        Field("h", "h · debelina plošče", "mm", 240, 50, 5000),
        Field("cx", "cx · dimenzija stebra v smeri x", "mm", 400, 50, 10_000),
        Field("cy", "cy · dimenzija stebra v smeri y", "mm", 400, 50, 10_000),
        Field("dx", "dx · statična višina v smeri x", "mm", 200, 25, 5000),
        Field("dy", "dy · statična višina v smeri y", "mm", 180, 25, 5000),
        Field("edge_gap", "Razdalja od stebra do prostega roba", "mm", 3000, 0, 1e6),
        Field("opening_gap", "Razdalja od stebra do odprtine", "mm", None, 0, 1e6),
        Field("VEd", "VEd · projektna prebojna sila", "kN", 300, 0, 1e6),
        Field("beta", "β · faktor neenakomernega striga", "", 1.15, 1, 10),
        Field("rho_x", "ρx · natezna armatura v smeri x", "%", 0.8, 0.01, 4),
        Field("rho_y", "ρy · natezna armatura v smeri y", "%", 0.8, 0.01, 4),
        *MATERIAL,
    ),
    punching,
)
