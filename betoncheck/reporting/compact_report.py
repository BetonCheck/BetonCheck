"""Shared styles and calculation sections for standard and detailed PDF reports."""

from math import isfinite
from xml.sax.saxutils import escape

from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

from betoncheck.core.models import Element, INVALID, STALE, result_status
from betoncheck.reporting.element_diagram import VIEW_LABELS, ElementDiagram, element_views, numeric
from betoncheck.reporting.equations import equation_flowable, equation_font, formula_style, fraction_equation, math_markup, measurement_markup
from betoncheck.localization import report_tr
from betoncheck.reporting.interaction_plot import interaction_drawing
from betoncheck.reporting.report_theme import ACCENT, INK, MUTED, REPORT_WIDTH, formatted_table, para, plain_block, report_type_styles, table_rules
from betoncheck.reporting.report_substitution import step_substitution
from betoncheck.tasks.concrete_checks import display_ratio, display_value


STATUS_COLORS = {"NE USTREZA": INK, "IZRAČUNANO": ACCENT}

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
    "shear_slab": ("Statična višina", "Redukcijski faktor tlačne trdnosti", "Meja tlačne diagonale"),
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


def status_badge(status: str, style) -> Paragraph:
    color = STATUS_COLORS.get(status, MUTED)
    return Paragraph(f'<font color="{color.hexval()}"><b>{escape(report_tr(status))}</b></font>', style)


def checks_for(element: dict) -> list[dict]:
    results = element.get("results") or {}
    return [
        {**row, "passes": row["ratio"] <= 1}
        for row in results.get("checks", ())
    ]


def element_status(definition, element):
    results = element.get("results") or {}
    return result_status(element.get("status") or definition.summarize_status(results), results)


def governing_check(checks):
    return max(checks, key=lambda row: (not row["passes"], row["ratio"]), default=None)


def _ratio(value):
    return display_ratio(value) if isfinite(value) else "∞"


def _utilization_block(row: dict, styles):
    demand, limit = (display_value(row[key], row["unit"]) for key in ("demand", "limit"))
    ratio = _ratio(row["ratio"])
    if row["limit"] > 0:
        equation = fraction_equation("eta_izk =", demand, limit, f"= {ratio}", REPORT_WIDTH, formatted=False,
                                     symbolic=("X_d", "X_lim"))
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
            Spacer(1, 2), equation, Spacer(1, 2),
            condition,
        ]
    ]], colWidths=[REPORT_WIDTH], hAlign="LEFT")
    box.setStyle(plain_block(top=2, bottom=2))
    return box


def _inputs(definition, element: dict, detailed=False) -> list[tuple[str, str]]:
    inp = definition.default_element_inputs() | (element.get("inputs") or {})
    if definition.meta.id == "shear_slab":
        defaults = definition.default_element_inputs() | definition.default_chosen_reinf()
        data = defaults | inp | (element.get("chosen_reinf") or {})
        rows = [
            (label, display_value(value, unit))
            for key, label, unit in (
                ("b_cm", "b", "cm"), ("h_cm", "h", "cm"), ("a_s_tension_cm", "a_s", "cm"),
                ("Asl_cm2", "Asl", "cm²"), ("VEd_kN", "VEd", "kN"), ("NEd_kN", "NEd", "kN"),
                ("phi_mm", "φ", "mm"), ("n_legs", "Krakov", ""), ("s_cm", "s", "cm"), ("st_cm", "s_t", "cm"),
            ) if (value := numeric(data.get(key))) is not None
        ]
        for key, label, unit in (
            ("alpha_deg", "Naklon strižne armature", "°"), ("theta_deg", "Naklon tlačne diagonale", "°"),
            ("gamma_c", "γ_c", ""), ("gamma_s", "γ_s", ""), ("fck_MPa", "fck", "MPa"), ("fyk_MPa", "fyk", "MPa"),
        ):
            value = numeric(data.get(key))
            if value is not None and (detailed or value != defaults.get(key)):
                rows.append((label, display_value(value, unit)))
        return rows
    fields = {field.key: field for field in getattr(definition, "fields", ())}
    if detailed:
        return [(field.label, field.display_input(inp[key])) for key, field in fields.items()]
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
    result.setStyle(TableStyle(table_rules(header=False)))
    return result


def _result_table(checks, governing, styles):
    rows = [[para(report_tr(text), styles["headnumber" if index in (1, 2, 3) else "headcell"])
             for index, text in enumerate(("Kontrola", "Zahteva", "Meja / na voljo", "Izkoriščenost", "Status"))]]
    for row in checks:
        status = "USTREZA" if row["passes"] else "NE USTREZA"
        rows.append([
            para(report_tr(row["label"]), styles["cell"]),
            Paragraph(measurement_markup(display_value(row["demand"], row["unit"])), styles["number"]),
            Paragraph(measurement_markup(display_value(row["limit"], row["unit"])), styles["number"]),
            para(_ratio(row["ratio"]), styles["number"]), status_badge(status, styles["cell"]),
        ])
    highlight = next((index for index, row in enumerate(checks, 1) if row is governing), None)
    return formatted_table(rows, [146, 88, 90, 80, 79], highlight=highlight)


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


def _method_steps(definition, element, steps, styles, *, detailed):
    if definition.meta.id == "ec0_combinations" and not detailed:
        extremes = {}
        for step in steps:
            label, _, bound = step["label"].rpartition(" · ")
            extremes.setdefault(label, {})[bound] = step
        rows = [[para(report_tr(value), styles["headnumber" if index else "headcell"])
                 for index, value in enumerate(("Kombinacija", "Najmanj", "Največ"))]]
        for label, entries in extremes.items():
            cells = [Paragraph(measurement_markup(display_value(entries[bound]["value"], entries[bound]["unit"])), styles["number"])
                     if bound in entries else "" for bound in ("najmanj", "največ")]
            rows.append([para(report_tr(label), styles["cell"]), *cells])
        return [formatted_table(rows, [275, 104, 104])]

    blocks = []
    for step in steps:
        step_name = escape(report_tr(step["label"]))
        value = measurement_markup(display_value(step["value"], step["unit"]))
        formula = report_tr(step["formula"])
        label = Paragraph(f"<b>{step_name}</b>", styles["cell"])
        results_width = 92
        equation_width = REPORT_WIDTH - results_width
        result_cell = Paragraph(f"<b>{value}</b>", styles["number"])
        symbolic = equation_flowable(formula, equation_width)
        if substitution := step_substitution(definition, element, step):
            lines = [[symbolic, ""], [equation_flowable(substitution, equation_width), result_cell]]
        else:
            lines = [[symbolic, result_cell]]
        line = Table(lines, colWidths=[equation_width, results_width], hAlign="LEFT",
                     style=plain_block(top=1, bottom=1))
        line.setStyle(TableStyle([("VALIGN", (1, 0), (1, -1), "MIDDLE")]))
        block = Table([[[label, line]]], colWidths=[REPORT_WIDTH], hAlign="LEFT", style=plain_block(top=1, bottom=3))
        blocks.append(block)
    return blocks


def _figures(definition, element_data, include_sketches, include_interaction, styles, section, detailed=False):
    results = element_data.get("results") or {}
    interaction = results.get("interaction")
    figures = []
    if include_interaction and interaction and interaction.get("curve"):
        drawing = interaction_drawing(interaction, compact=True, print_style=True)
        moment, normal = interaction["load"]
        caption = report_tr("Vnesena kombinacija · M = {moment} · N = {normal}",
                            moment=display_value(moment, "kNm"), normal=display_value(normal, "kN"))
        figures.append((drawing, "Interakcijski diagram N–M", caption, True))
    if include_sketches and (modes := element_views(definition.meta.id)):
        element = Element(inputs=element_data.get("inputs") or {}, chosen_reinf=element_data.get("chosen_reinf") or {},
                          results=results)
        diagram = ElementDiagram(definition, element, print_style=True)
        preferred = ("deflections", "span") if definition.meta.id == "sls_deflection" else ()
        for mode in dict.fromkeys((*preferred, *modes)):
            drawing = diagram.drawing(mode)
            if drawing is not None:
                caption, _ = diagram.caption(mode)
                figures.append((drawing, VIEW_LABELS[mode], caption, mode in {"moment", "deflections", "stress"}))
                if not detailed:
                    break
    blocks = []
    index = 0
    while index < len(figures):
        pair = index + 1 < len(figures) and not (figures[index][3] or figures[index + 1][3])
        if pair:
            width = (REPORT_WIDTH - 12) / 2
            blocks.append(Table([[
                _figure_block(*figures[index], styles, f"{section}-{index + 1}", width=width), "",
                _figure_block(*figures[index + 1], styles, f"{section}-{index + 2}", width=width),
            ]], colWidths=[width, 12, width], hAlign="CENTER", style=plain_block()))
            index += 2
        else:
            blocks.append(_figure_block(*figures[index], styles, f"{section}-{index + 1}"))
            index += 1
    return blocks


def _figure_block(drawing, label, caption, wide, styles, figure, *, width=REPORT_WIDTH):
    max_width = min(width, 368 if wide else 306)
    min_x, min_y, max_x, max_y = drawing.getBounds()
    padding = 8
    natural_width = max_x - min_x + 2 * padding
    natural_height = max_y - min_y + 2 * padding
    scale = min(max_width / natural_width, (198 if wide else 154) / natural_height, 1 if wide else 0.72)
    drawing.transform = (scale, 0, 0, scale, (padding - min_x) * scale, (padding - min_y) * scale)
    drawing.width = natural_width * scale
    drawing.height = natural_height * scale
    gutter = (width - drawing.width) / 2
    centered_image = Table([["", drawing, ""]], colWidths=[gutter, drawing.width, gutter], style=plain_block())
    description = f"{report_tr('Slika')} {figure} · {report_tr(label)} · {report_tr(caption)}"
    return Table([[[centered_image, Spacer(1, 2), para(description, styles["figure_caption"])]]],
                 colWidths=[width], hAlign="CENTER", style=plain_block(top=3, bottom=6))


def _applicability_note(definition, element, results, checks):
    if definition.meta.id == "shear_slab" and results.get("transverse_missing"):
        return "Vnesite prečni razmik krakov stremen za dokončanje kontrole."
    task_id = definition.meta.id
    independently_failed = {row["label"] for row in checks if not row["passes"]}
    if task_id == "sls_round_nonlinear" and numeric((element.get("inputs") or {}).get("bar_selection")) == 2:
        return "Izbor po predlogi MSU lahko zajame tudi palice zunaj geometrijskega učinkovitega območja."
    if task_id == "uls_reinforcement" and "Meja enojno armiranega modela" in independently_failed:
        return "Pri preseženi meji tlačnega bloka je armatura izračunana pri mejni vrednosti modela."
    if task_id == "ec2_rect_uls" and not results.get("interaction"):
        return results.get("details", "")
    return ""


def calculation_chapter(definition, title, elements, include_sketches, include_interaction, styles, chapter_number,
                        bookmark, *, detailed=False):
    heading = Paragraph(f'<font color="{ACCENT.hexval()}">{chapter_number:02d}</font>  {escape(title)}', styles["chapter"])
    intro = [bookmark, heading]
    if not elements:
        return [*intro, para(report_tr("Kontrola še nima elementov."), styles["body"])]
    basis = report_tr(getattr(definition, "basis", "") or "")
    sources = report_tr(getattr(definition, "sources", "") or "")
    if not detailed and sources.startswith(("EC2 ", "EC0 ", "EN ", "SIST ")):
        clause = sources.split(". ", 1)[0].rstrip(".")
        lead, separator, remainder = clause.partition(", ")
        if separator and lead in basis:
            clause = remainder
        if clause not in basis:
            basis = "  ·  ".join(filter(None, (basis, clause)))
    if basis:
        intro.append(para(basis, styles["body"]))
    if detailed and sources:
        intro.append(para(sources, styles["caption"]))
    flow = intro
    for index, element in enumerate(elements, 1):
        block = []
        section = f"{chapter_number:02d}.{index:02d}"
        subsections = 0

        def subheading(label):
            nonlocal subsections
            subsections += 1
            return para(f"{section}.{subsections}  {report_tr(label)}", styles["heading"])

        name = escape(element.get("name") or "Element")
        status = element_status(definition, element)
        status_color = STATUS_COLORS.get(status, MUTED).hexval()
        block.extend([
            Paragraph(f'{section}  {name}  ·  <font color="{status_color}">{escape(report_tr(status))}</font>', styles["element"]),
        ])
        if values := _inputs(definition, element, detailed):
            block.extend([subheading("Vhodni podatki"), _input_table(values, styles)])
        results = element.get("results") or {}
        if results:
            checks = checks_for(element)
            governing = governing_check(checks)
            if governing:
                block.extend([subheading("Rezultati preveritev"), _utilization_block(governing, styles), Spacer(1, 5),
                              _result_table(checks, governing, styles), Spacer(1, 7)])
            if (detailed or not checks) and (details := results.get("details")):
                block.extend(para(report_tr(line), styles["body"]) for line in str(details).splitlines())
            if checks and (note := _applicability_note(definition, element, results, checks)):
                block.extend([para(report_tr(note), styles["caption"]), Spacer(1, 5)])
            steps = results.get("steps") if detailed else select_key_steps(definition.meta.id, results, governing)
            if steps:
                block.extend([
                    subheading("Računski postopek" if detailed else "Ključne enačbe in vrednosti"),
                    *_method_steps(definition, element, steps, styles, detailed=detailed),
                ])
        else:
            message = "Za objavo rezultata ponovno izvedite kontrolo." if status == STALE else (
                "Izračun nima veljavnega številskega rezultata." if status == INVALID else
                "Izračun tega elementa še ni izveden."
            )
            block.append(para(report_tr(message), styles["body"]))
        flow.extend(block)
        if figures := _figures(definition, element, include_sketches, include_interaction, styles, section, detailed):
            flow.extend([subheading("Skice in diagrami"), *figures])
    return flow
