"""Project report presentation for BetonCheck's essential calculation output."""

from math import isfinite
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, Spacer, Table, TableStyle
from reportlab.platypus.flowables import KeepTogetherSplitAtTop

from betoncheck.core.models import Element, result_status
from betoncheck.reporting.element_diagram import VIEW_LABELS, WIDTH as SKETCH_WIDTH, ElementDiagram, element_views, numeric
from betoncheck.reporting.equations import INK, MUTED, RULE, equation_flowable, equation_font, formula_style, fraction_equation, math_markup
from betoncheck.localization import report_tr
from betoncheck.reporting.interaction_plot import interaction_drawing
from betoncheck.tasks.concrete_checks import display_ratio, display_value, report_font_name


REPORT_WIDTH = 483
ACCENT = colors.HexColor("#174d8f")
PALE = colors.HexColor("#f0f5fa")
STRIPE = colors.HexColor("#f7f9fc")
BAD = colors.HexColor("#8b282e")
GOOD = colors.HexColor("#25523f")
STATUS_COLORS = {"USTREZA": GOOD, "NE USTREZA": BAD, "NEIZVEDENO": colors.HexColor("#7d531a"), "IZRAČUNANO": ACCENT}

ESSENTIAL_INPUTS = {
    "rc_beam": "b h d MEd VEd As Asw s st fck fyk",
    "rc_slab_flexure": "h d MEd As fck fyk",
    "rc_punching": "h cx cy dx dy VEd beta rho_x rho_y fck edge_gap opening_gap",
    "uls_shear_detail": "b h d V N phi legs s st alpha cot_theta fck",
    "uls_reinforcement": "b h M N n1 n2 phi cover link fck fyk",
    "sls_rect": "b h N M n diameter nt diameter_top a at side_axis fck fyk wmax",
    "sls_round": "D N M n diameter a fck fyk wmax",
    "sls_round_nonlinear": "D N M n diameter a fck age bar_selection stress_selection wmax",
    "sls_slenderness": "span b d K fck as_req as_top_req sigma span_cap",
    "sls_deflection": "span q MA MB b h n diameter nt diameter_top creep shrinkage beta limit_divisor",
    "sls_stress_limits": "sc ss fck fyk kc ks",
    "ec2_cover": "class exposure phi dg dc chosen",
    "ec2_anchorage": "mode bond phi sigma fctm lap_pct available",
    "ec2_wall_detail": "t length vphi vs hphi hs",
    "ec2_local_bearing": "force ac0 ac1 a h as_tie fck",
    "ec2_rect_uls": "b h N M as_top a_top as_bottom a_bottom fck fyk",
    "ec2_column_second_order": "b h l0 N M0 Mqp creep as_top as_bottom fck",
    "ec0_combinations": "unit method G1 G2 Q1 Q2 Q3",
    "ec2_strip_shear": "b h d_x d_y V_x V_y N_x N_y as_x as_y fck",
    "ec2_strip_steel_min": "b h d phi_main s_main phi_cross s_cross fyk",
    "ec2_punching_links": "h cx cy dx dy VEd Mx My rings legs phi sr first edge_gap opening_gap",
}

KEY_STEPS = {
    "shear_slab": ("Statična višina", "Mejna nosilnost tlačne diagonale", "Zahtevana strižna armatura"),
    "rc_beam": ("Globina nevtralne osi", "Upogibna nosilnost prereza", "Nosilnost stremen"),
    "rc_slab_flexure": ("Globina nevtralne osi", "Upogibna nosilnost prereza"),
    "rc_punching": ("Srednja statična višina", "Napetost ob stebru", "Napetost na kontrolnem obsegu"),
    "uls_shear_detail": ("Meja tlačne diagonale", "Računska količina stremen pri VEd > VRd,c", "Vgrajena strižna armatura"),
    "uls_reinforcement": ("Statična višina", "Računska natezna armatura", "Dejanska armatura"),
    "sls_rect": ("Višina tlačne cone", "Robna tlačna napetost", "Računska širina razpoke"),
    "sls_round": ("Višina tlačne cone", "Robna tlačna napetost", "Računska širina razpoke"),
    "sls_round_nonlinear": ("Koeficient nelinearnega zakona", "Tlačna napetost betona na robu"),
    "sls_slenderness": ("Dejansko razmerje", "Mejno razmerje"),
    "sls_deflection": ("Največji absolutni moment v razponu", "Največji pomik glede na tetivo podpor", "Mejni pomik"),
    "sls_stress_limits": ("Mejna napetost betona", "Mejna napetost armature"),
    "ec2_cover": ("Najmanjši krovni sloj", "Nazivni krovni sloj"),
    "ec2_anchorage": ("Mejna sprijemna napetost", "Osnovna sidrna dolžina", "Projektna sidrna dolžina lbd"),
    "ec2_wall_detail": ("Navpična armatura na obeh straneh", "Zahtevana vodoravna armatura"),
    "ec2_local_bearing": ("Lokalna tlačna odpornost", "Prečna natezna sila", "Nosilnost zasidrane natezne vezi"),
    "ec2_rect_uls": ("Spodnja meja M pri vneseni N", "Zgornja meja M pri vneseni N", "Vneseni M"),
    "ec2_column_second_order": ("Vitkost", "Mejna vitkost", "Projektni moment za kontrolo prereza"),
    "ec0_combinations": tuple(
        f"{combination} · {bound}" for combination in (
            "Merodajna osnovna kombinacija MSN", "Karakteristična MSU", "Pogosta MSU", "Navidezno stalna MSU",
        ) for bound in ("največ", "najmanj")
    ),
    "ec2_strip_shear": ("Nosilnost brez stremen · x", "Nosilnost brez stremen · y"),
    "ec2_strip_steel_min": ("Zahtevana glavna armatura", "Glavna armatura iz razmika in premera", "Zahtevana razdelilna armatura"),
    "ec2_punching_links": ("Faktor ekscentričnosti", "Napetost na kontrolnem obsegu", "Nosilnost na u1 z armaturo"),
}

GOVERNING_STEPS = {
    "rc_beam": (
        ("Strig |VEd| / VRd,max", ("Ročica za strig", "Nosilnost tlačne diagonale")),
        ("Strig |VEd| / VRd,s", ("Ročica za strig", "Nosilnost stremen")),
        ("Vzdolžni razmik", ("Vzdolžna meja razmika",)),
        ("Prečni razmik", ("Prečna meja razmika",)),
        ("Najmanjša natezna", ("Najmanjša natezna armatura",)),
        ("Najmanjša strižna", ("Najmanjša strižna armatura",)),
    ),
    "rc_punching": (
        ("Preboj ob stebru", ("Srednja statična višina", "Napetost ob stebru", "Mejna napetost ob stebru")),
        ("Preboj pri u1", ("Kontrolni obseg u1", "Napetost na kontrolnem obsegu", "Nosilnost brez prebojne armature")),
    ),
    "ec2_punching_links": (
        ("Preboj ob stebru", ("Faktor ekscentričnosti", "Napetost ob stebru", "Mejna napetost ob stebru")),
        ("Preboj pri u1", ("Napetost na kontrolnem obsegu", "Nosilnost na u1 z armaturo", "Nosilnost brez prebojne armature")),
        ("Doseg", ("Oddaljenost zunanjega obsega od roba stebra", "Izračunana oddaljenost zadnje vrste")),
    ),
    "sls_round_nonlinear": (
        ("Računska širina", ("Delež učinkovite armature", "Največji razmik razpok", "Širina razpoke")),
        ("Natezna napetost", ("Deformacija tlačnega roba", "Rezultanta armature", "Izbrana natezna napetost jekla")),
    ),
    **{
        check_id: (
            ("Računska širina", ("Največji razmik razpok", "Razlika srednjih deformacij", "Računska širina razpoke")),
            ("Natezna napetost", ("Razmerje modulov", "Višina tlačne cone", "Natezna napetost jekla")),
        ) for check_id in ("sls_rect", "sls_round")
    },
    "uls_shear_detail": (
        ("Tlačna diagonala", ("Ročica notranjih sil", "Meja tlačne diagonale")),
        ("Strižna armatura", ("Računska količina stremen pri VEd > VRd,c", "Najmanjša strižna armatura", "Vgrajena strižna armatura")),
        ("Vzdolžni razmik", ("Največji vzdolžni razmik za izbrano streme",)),
    ),
}


def report_type_styles() -> dict[str, ParagraphStyle]:
    font = report_font_name()
    bold = font + "Bold"
    return {
        "title": ParagraphStyle("ReportTitle", fontName=bold, fontSize=24, leading=29, textColor=INK),
        "project": ParagraphStyle("ReportProject", fontName=font, fontSize=14, leading=19, textColor=ACCENT),
        "chapter": ParagraphStyle("ReportChapter", fontName=bold, fontSize=14, leading=19, textColor=INK),
        "element": ParagraphStyle("ReportElement", fontName=bold, fontSize=11, leading=15, textColor=INK),
        "heading": ParagraphStyle("ReportHeading", fontName=bold, fontSize=9.5, leading=13, textColor=ACCENT),
        "body": ParagraphStyle("ReportBody", fontName=font, fontSize=9.5, leading=13, textColor=INK),
        "caption": ParagraphStyle("ReportCaption", fontName=font, fontSize=8, leading=11, textColor=MUTED),
        "cell": ParagraphStyle("ReportCell", fontName=font, fontSize=9, leading=12, textColor=INK),
        "headcell": ParagraphStyle("ReportHeaderCell", fontName=bold, fontSize=8.5, leading=11, textColor=colors.white),
    }


def para(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(text), style)


def formatted_table(rows, widths, *, highlight=None):
    table = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
    commands = [
        ("BACKGROUND", (0, 0), (-1, 0), INK),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, STRIPE]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.3, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]
    if highlight is not None:
        commands.append(("BACKGROUND", (0, highlight), (-1, highlight), colors.HexColor("#e4edf9")))
    table.setStyle(TableStyle(commands))
    return table


def status_badge(status: str, style: ParagraphStyle) -> Paragraph:
    color = STATUS_COLORS.get(status, MUTED)
    return Paragraph(f'<font color="{color.hexval()}"><b>{escape(report_tr(status))}</b></font>', style)


def checks_for(definition, element: dict) -> list[dict]:
    results = element.get("results") or {}
    checks = [
        {**row, "passes": row["ratio"] <= 1}
        for row in results.get("checks", ())
    ]
    if checks or definition.meta.id != "shear_slab":
        return checks
    inp = definition.default_element_inputs() | (element.get("inputs") or {})
    steel = definition.default_chosen_reinf() | (element.get("chosen_reinf") or {})
    for label, demand, limit, unit, flag, strict in (
        ("Tlačna diagonala", inp.get("VEd_kN"), results.get("VRd_max_kN"), "kN", "ok_VRdmax", True),
        ("Strižna armatura", results.get("Asw_s_req_cm2_per_m"), results.get("Asw_s_act_cm2_per_m"), "cm²/m", "ok_Asw", False),
        ("Vzdolžni razmik stremen", steel.get("s_cm"), results.get("sl_max_cm"), "cm", "ok_spacing", False),
        ("Delež vzdolžne armature", _percentage(results.get("rho_l")), 2, "%", "rho_l_ok", False),
    ):
        demand, limit = numeric(demand), numeric(limit)
        if demand is not None and limit is not None and flag in results:
            checks.append(dict(label=label, demand=demand, limit=limit, unit=unit,
                               ratio=demand / limit if limit > 0 else float("inf"),
                               passes=bool(results[flag]), strict=strict))
    return checks


def _percentage(value):
    number = numeric(value)
    return 100 * number if number is not None else None


def element_status(definition, element):
    results = element.get("results") or {}
    if results:
        if definition.meta.id == "shear_slab" and "overall_ok" not in results:
            return result_status(element.get("status", "NEIZVEDENO"), results)
        return result_status(definition.summarize_status(results), results)
    return "NEIZVEDENO"


def governing_check(checks):
    return max(checks, key=lambda row: (not row["passes"], row["ratio"]), default=None)


def _ratio(value):
    return display_ratio(value) if isfinite(value) else "∞"


def _utilization_block(row: dict, styles):
    demand, limit = (display_value(row[key], row["unit"]) for key in ("demand", "limit"))
    ratio = _ratio(row["ratio"])
    if row["limit"] > 0:
        equation = fraction_equation("eta_izk =", demand, limit, f"= {ratio}", REPORT_WIDTH - 18, formatted=False)
        if equation is None:
            equation = Paragraph(f"{math_markup('eta_izk')} = {escape(demand)} / {escape(limit)} = {escape(ratio)}", formula_style())
        relation = "&lt;" if row.get("strict") else "≤"
        condition = Paragraph(f'{report_tr("Zahteva")}  <font name="{equation_font()}">{math_markup("eta_izk")} {relation}</font> 100 %', styles["caption"])
    else:
        equation = Paragraph(report_tr("Izkoriščenost ni določena, ker je meja enaka nič."), styles["body"])
        condition = Spacer(1, 0)
    box = Table([[
        [
            Paragraph(f'<b>{escape(report_tr("Merodajna kontrola"))}</b>  ·  {escape(report_tr(row["label"]))}', styles["body"]),
            Spacer(1, 3), equation, Spacer(1, 3),
            condition,
        ]
    ]], colWidths=[REPORT_WIDTH], hAlign="LEFT")
    box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PALE),
        ("LINEBEFORE", (0, 0), (0, -1), 2, ACCENT),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return box


def _inputs(definition, element: dict) -> list[tuple[str, str]]:
    inp = element.get("inputs") or {}
    if definition.meta.id == "shear_slab":
        defaults = definition.default_element_inputs() | definition.default_chosen_reinf()
        data = defaults | inp | (element.get("chosen_reinf") or {})
        rows = [
            (label, display_value(value, unit))
            for key, label, unit in (
                ("b_cm", "b", "cm"), ("h_cm", "h", "cm"), ("VEd_kN", "VEd", "kN"), ("NEd_kN", "NEd", "kN"),
                ("phi_mm", "φ", "mm"), ("n_legs", "Krakov", ""), ("s_cm", "s", "cm"),
            ) if (value := numeric(data.get(key))) is not None
        ]
        for key, label, unit in (
            ("alpha_deg", "Naklon strižne armature", "°"), ("theta_deg", "Naklon tlačne diagonale", "°"),
            ("gamma_c", "γ_c", ""), ("gamma_s", "γ_s", ""), ("fck_MPa", "fck", "MPa"), ("fyk_MPa", "fyk", "MPa"),
        ):
            value = numeric(data.get(key))
            if value is not None and value != defaults.get(key):
                rows.append((label, display_value(value, unit)))
        return rows
    fields = {field.key: field for field in getattr(definition, "fields", ())}
    selected = ESSENTIAL_INPUTS.get(definition.meta.id, " ".join(tuple(fields)[:6])).split()
    selected.extend(
        key for key, field in fields.items()
        if key not in selected and (value := numeric(inp.get(key))) is not None and value != field.default
    )
    compact_values = []
    for key in selected:
        field = fields.get(key)
        raw = inp.get(key)
        if field is None or raw is None or raw == "":
            continue
        if key == "n" and "diameter" in selected and inp.get("diameter") is not None:
            label = "Armatura spodaj" if "nt" in selected else "Vzdolžna armatura"
            compact_values.append((label, f"{field.display_input(raw)} × Ø{fields['diameter'].display_input(inp['diameter'])}"))
        elif key == "nt" and "diameter_top" in selected and inp.get("diameter_top") is not None:
            value = "0 palic" if numeric(raw) == 0 else f"{field.display_input(raw)} × Ø{fields['diameter_top'].display_input(inp['diameter_top'])}"
            compact_values.append(("Armatura zgoraj", value))
        elif key == "diameter" and "n" in selected and inp.get("n") is not None:
            continue
        elif key == "diameter_top" and "nt" in selected and inp.get("nt") is not None:
            continue
        elif key == "bar_selection":
            choices = {1: "območje Ac,eff", 2: "pravilo predloge MSU"}
            compact_values.append(("Izbor palic", choices.get(numeric(raw), field.display_input(raw))))
        elif key == "stress_selection":
            choices = {1: "povprečna", 2: "največja"}
            compact_values.append(("Natezna napetost", choices.get(numeric(raw), field.display_input(raw))))
        else:
            label = "Lezenje φ" if key == "creep" else field.label.split(" · ", 1)[0]
            compact_values.append((label, field.display_input(raw)))
    return compact_values


def rectangular_inputs_table(definition, element):
    styles = report_type_styles()
    fields = {field.key: field for field in definition.fields}
    inputs = element.get("inputs") or {}

    def value(key):
        return fields[key].display_input(inputs.get(key, ""))

    def row_bars(top=False):
        count, diameter, offset = ("nt", "diameter_top", "at") if top else ("n", "diameter", "a")
        if value(count) == "0":
            return report_tr("0 palic")
        return report_tr("{count} × Ø{diameter} · odmik osi {offset}",
                         count=value(count), diameter=value(diameter), offset=value(offset))

    precracking = report_tr({"0": "ne", "1": "da"}.get(value("prior"), "–"))
    rows = (
        ("Prerez", f"b = {value('b')} · h = {value('h')}"),
        ("Vzdolžna armatura", report_tr("Spodaj {bottom} · zgoraj {top}", bottom=row_bars(), top=row_bars(True))),
        ("Bočni odmik osi", value("side_axis")),
        ("Vplivi", report_tr("N = {normal} (+ tlak) · M = {moment} (+ nateg spodaj)", normal=value("N"), moment=value("M"))),
        ("Beton", f"fck = {value('fck')} · Ecm = {value('ec')} · fct,eff = {value('fct')}"),
        ("Jeklo", f"fyk = {value('fyk')} · Es = {value('es')}"),
        ("Meje in predpostavke", report_tr(
            "Beton {kc} × fck · jeklo {ks} × fyk · wk,mej = {width} · kt = {kt} · predhodne razpoke {cracked}",
            kc=value("kc"), ks=value("ks"), width=value("wmax"), kt=value("kt"), cracked=precracking)),
    )
    cells = [[para(report_tr("Vhodni podatek"), styles["headcell"]), para(report_tr("Vrednost"), styles["headcell"])]]
    cells.extend([para(report_tr(label), styles["cell"]), para(text, styles["cell"])] for label, text in rows)
    return formatted_table(cells, [124, REPORT_WIDTH - 124])


def _input_table(values, styles):
    cells = [
        Paragraph(f'<font name="{equation_font()}">{math_markup(report_tr(label))}</font>'
                  f' <font color="{MUTED.hexval()}">=</font> <b>{escape(report_tr(value))}</b>', styles["cell"])
        for label, value in values
    ]
    rows = [cells[i:i + 3] + [""] * (3 - len(cells[i:i + 3])) for i in range(0, len(cells), 3)]
    result = Table(rows, colWidths=[REPORT_WIDTH / 3] * 3, hAlign="LEFT")
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), STRIPE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return result


def _result_table(checks, governing, styles):
    rows = [[para(report_tr(text), styles["headcell"])
             for text in ("Kontrola", "Zahteva", "Meja / na voljo", "Izkoriščenost", "Status")]]
    for row in checks:
        status = "USTREZA" if row["passes"] else "NE USTREZA"
        rows.append([
            para(report_tr(row["label"]), styles["cell"]), para(display_value(row["demand"], row["unit"]), styles["cell"]),
            para(display_value(row["limit"], row["unit"]), styles["cell"]),
            para(_ratio(row["ratio"]), styles["cell"]), status_badge(status, styles["cell"]),
        ])
    highlight = next((index for index, row in enumerate(checks, 1) if row is governing), None)
    return formatted_table(rows, [161, 75, 82, 83, 82], highlight=highlight)


def select_key_steps(task_id: str, results: dict, governing=None) -> list[dict]:
    stored = {step["label"]: step for step in (results.get("steps") or ())}
    selected = KEY_STEPS.get(task_id, tuple(stored)[:2])
    if governing is not None:
        label = governing["label"]
        for prefix, alternative in GOVERNING_STEPS.get(task_id, ()):
            if label.startswith(prefix):
                selected = alternative
                break
    if task_id == "sls_deflection" and "Referenčni pomik v Excelu" in stored:
        selected += ("Referenčni pomik v Excelu", "Razlika glede na Excel")
    chosen = [stored[label] for label in selected if label in stored]
    return chosen or [stored[label] for label in KEY_STEPS.get(task_id, ()) if label in stored]


def _method_steps(task_id, steps, styles):
    if task_id == "ec0_combinations":
        extremes = {}
        for step in steps:
            label, _, bound = step["label"].rpartition(" · ")
            extremes.setdefault(label, {})[bound] = step
        rows = [[para(report_tr(value), styles["headcell"]) for value in ("Kombinacija", "Najmanj", "Največ")]]
        for label, entries in extremes.items():
            cells = [para(display_value(entries[bound]["value"], entries[bound]["unit"]), styles["cell"])
                     if bound in entries else "" for bound in ("najmanj", "največ")]
            rows.append([para(report_tr(label), styles["cell"]), *cells])
        return [formatted_table(rows, [275, 104, 104])]

    blocks = []
    for step in steps:
        step_name = escape(report_tr(step["label"]))
        value = escape(display_value(step["value"], step["unit"]))
        formula = report_tr(step["formula"])
        block = Table([[
            [Paragraph(f"<b>{step_name}</b>  ·  {value}", styles["cell"]),
             equation_flowable(formula, REPORT_WIDTH), Spacer(1, 4)]
        ]], colWidths=[REPORT_WIDTH], hAlign="LEFT")
        block.setStyle(TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        blocks.append(block)
    return blocks


def _figure(definition, element_data, include_sketches, styles):
    results = element_data.get("results") or {}
    interaction = results.get("interaction")
    if interaction and interaction.get("curve"):
        drawing = interaction_drawing(interaction, compact=True)
        label = "Interakcijski diagram N–M"
        moment, normal = interaction["load"]
        caption = f"Vnesena kombinacija  ·  M = {display_value(moment, 'kNm')}  ·  N = {display_value(normal, 'kN')}"
    else:
        modes = element_views(definition.meta.id) if include_sketches else ()
        if not modes:
            return []
        element = Element(inputs=element_data.get("inputs") or {}, chosen_reinf=element_data.get("chosen_reinf") or {},
                          results=results)
        diagram = ElementDiagram(definition, element)
        preferred = ("deflections", "span") if definition.meta.id == "sls_deflection" else ()
        drawing = None
        for mode in dict.fromkeys((*preferred, *modes)):
            drawing = diagram.drawing(mode)
            if drawing is not None:
                label = VIEW_LABELS[mode]
                caption, _ = diagram.caption(mode)
                break
        if drawing is None:
            return []
    max_width = 331 if drawing.width == SKETCH_WIDTH else 339
    scale = max_width / drawing.width
    drawing.scale(scale, scale)
    drawing.width *= scale
    drawing.height *= scale
    drawing.hAlign = "LEFT"
    block = Table([[
        [para(report_tr(label), styles["heading"]), Spacer(1, 3), drawing, Spacer(1, 3), para(report_tr(caption), styles["caption"])]
    ]], colWidths=[REPORT_WIDTH], hAlign="LEFT")
    block.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return [block]


def _applicability_note(definition, element, results, checks):
    task_id = definition.meta.id
    independently_failed = {row["label"] for row in checks if not row["passes"]}
    if task_id == "sls_round_nonlinear" and numeric((element.get("inputs") or {}).get("bar_selection")) == 2:
        return "Izbor po predlogi MSU lahko zajame tudi palice zunaj geometrijskega učinkovitega območja."
    if task_id == "uls_reinforcement" and "Meja enojno armiranega modela" in independently_failed:
        return "Pri preseženi meji tlačnega bloka je armatura izračunana pri mejni vrednosti modela."
    if task_id == "ec2_rect_uls" and not results.get("interaction"):
        return results.get("details", "")
    return ""


def compact_chapter(definition, title, elements, include_sketches, styles, chapter_number, bookmark):
    heading = Paragraph(f'<font color="{ACCENT.hexval()}">{chapter_number:02d}</font>  {escape(title)}', styles["chapter"])
    intro = [bookmark, heading, Spacer(1, 3)]
    if not elements:
        return [KeepTogetherSplitAtTop([*intro, para(report_tr("Kontrola še nima elementov."), styles["body"]), Spacer(1, 11)])]
    basis = report_tr(getattr(definition, "basis", "") or "")
    sources = report_tr(getattr(definition, "sources", "") or "")
    if sources.startswith(("EC2 ", "EC0 ", "EN ", "SIST ")):
        clause = sources.split(". ", 1)[0].rstrip(".")
        lead, separator, remainder = clause.partition(", ")
        if separator and lead in basis:
            clause = remainder
        if clause not in basis:
            basis = "  ·  ".join(filter(None, (basis, clause)))
    if basis:
        intro.extend([para(report_tr(basis), styles["caption"]), Spacer(1, 4)])
    flow = []
    for index, element in enumerate(elements):
        block = intro if index == 0 else []
        name = escape(element.get("name") or "Element")
        status = element_status(definition, element)
        status_color = STATUS_COLORS.get(status, MUTED).hexval()
        block.extend([
            Paragraph(f'{name}  ·  <font color="{status_color}">{escape(report_tr(status))}</font>', styles["element"]),
            Spacer(1, 3),
        ])
        if values := _inputs(definition, element):
            block.extend([_input_table(values, styles), Spacer(1, 5)])
        results = element.get("results") or {}
        if results:
            checks = checks_for(definition, element)
            governing = governing_check(checks)
            if governing:
                block.extend([_utilization_block(governing, styles), Spacer(1, 5),
                              _result_table(checks, governing, styles), Spacer(1, 7)])
            elif details := results.get("details"):
                block.extend([para(report_tr(str(details)), styles["body"]), Spacer(1, 5)])
            if checks and (note := _applicability_note(definition, element, results, checks)):
                block.extend([para(report_tr(note), styles["caption"]), Spacer(1, 5)])
            steps = select_key_steps(definition.meta.id, results, governing)
            if steps:
                block.extend([
                    para(report_tr("Ključne enačbe in vrednosti"), styles["heading"]), Spacer(1, 3),
                    *_method_steps(definition.meta.id, steps, styles),
                ])
            block.extend(_figure(definition, element, include_sketches, styles))
        else:
            block.append(para(report_tr("Izračun tega elementa še ni izveden."), styles["body"]))
        flow.append(KeepTogetherSplitAtTop([*block, Spacer(1, 11)]))
    return flow
