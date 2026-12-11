"""Connect saved check rows to their formula steps and the editor's visual context."""

from html import escape

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout
from shiboken6 import isValid

from betoncheck.gui.ui_language import localize
from betoncheck.gui.workspace_icons import workspace_icon
from betoncheck.localization import tr
from betoncheck.reporting.equations import math_markup
from betoncheck.tasks.concrete_checks import display_ratio, display_value


# Each rule names the most useful editable input, the actual recorded steps, and
# the drawing view and region. Keys and labels refer to the unlocalized model.
FLEXURE = {
    "Upogib |MEd|": ("MEd", ("Upogibna nosilnost prereza",), "section", "compression"),
    "Najmanjša natezna": ("As", ("Najmanjša natezna armatura",), "section", "tension"),
    "Največja natezna": ("As", (), "section", "tension"),
    "Meja modela upogiba": ("d", ("Globina nevtralne osi", "Omejitev globine v modelu"), "section", "compression"),
}
SHEAR = {
    "Tlačna diagonala": ("V", ("Velikost projektne prečne sile", "Meja tlačne diagonale"), "section", "section"),
    "Strižna armatura": ("s", ("Najmanjša strižna armatura", "Vgrajena strižna armatura"), "section", "section"),
    "Vzdolžni razmik": ("s", ("Največji vzdolžni razmik za izbrano streme",), "section", "section"),
    "Prečni razmik": ("st", ("Največji prečni razmik krakov",), "section", "section"),
}
STRESSES = {
    "Tlačna napetost betona": ("M", ("Robna tlačna napetost", "Mejna tlačna napetost"), "section", "compression"),
    "Natezna napetost jekla": ("M", ("Natezna napetost jekla", "Mejna natezna napetost"), "section", "tension"),
    "Računska širina razpoke": ("wmax", ("Največji razmik razpok", "Računska širina razpoke"), "section", "tension"),
}
PUNCHING = {
    "Preboj ob stebru": ("VEd", ("Napetost ob stebru", "Mejna napetost ob stebru"), "plan", "support"),
    "Preboj pri u1 z armaturo": ("sr", ("Napetost na kontrolnem obsegu", "Nosilnost na u1 z armaturo"), "plan", "u1"),
    "Preboj pri u1": ("VEd", ("Napetost na kontrolnem obsegu", "Nosilnost brez prebojne armature"), "plan", "u1"),
}
LINKS = {
    "Najmanjši prerez": "phi", "Radialni razmik": "sr", "Prva vrsta": "first",
    "Tangencialni razmik znotraj": "st_in", "Skladnost vnesenega razmika in števila krakov znotraj": "st_in",
    "Doseg zadnje vrste": "rings", "Zadnja vrsta je znotraj": "rings", "Tangencialni razmik zunaj": "st_out",
    "Skladnost vnesenega razmika in števila krakov zunaj": "st_out",
}
RULES = {
    "shear_slab": {label: (legacy, steps, mode, zone) for (label, (_, steps, mode, zone)), legacy in
                   zip(SHEAR.items(), ("VEd_kN", "s_cm", "s_cm", "st_cm"))},
    "uls_shear_detail": SHEAR,
    "rc_slab_flexure": FLEXURE,
    "rc_beam": {**FLEXURE,
                "Strig |VEd| / VRd,s": ("Asw", ("Nosilnost stremen",), "section", "section"),
                "Strig |VEd| / VRd,max": ("VEd", ("Nosilnost tlačne diagonale",), "section", "section"),
                "Najmanjša strižna": ("Asw", ("Najmanjša strižna armatura",), "section", "section"),
                "Vzdolžni razmik": ("s", ("Vzdolžna meja razmika",), "section", "section"),
                "Prečni razmik": ("st", ("Prečna meja razmika",), "section", "section")},
    "rc_punching": PUNCHING,
    "ec2_punching_links": {**PUNCHING, **{label: (key, (), "plan", "u1" if key != "st_out" else "uout")
                                         for label, key in LINKS.items()},
                          "Doseg zadnje vrste": ("rings", ("Izračunana oddaljenost zadnje vrste",
                                                            "Oddaljenost zunanjega obsega od roba stebra"), "plan", "uout")},
    "uls_reinforcement": {
        "Meja enojno": ("M", ("Moment glede na natezno armaturo", "Tlačna sila tlačnega bloka"), "section", "compression"),
        "Potrebna vzdolžna": ("n1", ("Računska natezna armatura", "Dejanska armatura"), "section", "tension"),
        "Največja vzdolžna": ("n1", ("Dejanska armatura",), "section", "tension"),
        "Število palic": ("n1", ("Največ palic v eni vrsti",), "section", "tension"),
        "Vertikalna svetla": ("gap2", ("Najmanjša svetla razdalja med palicami",), "section", "tension"),
    },
    "sls_rect": STRESSES,
    "sls_round": STRESSES,
    "sls_round_nonlinear": {
        "Tlačna napetost betona": ("M", ("Tlačna napetost betona na robu", "Mejna tlačna napetost"), "section", "compression"),
        "Natezna napetost jekla": ("M", ("Izbrana natezna napetost jekla", "Mejna natezna deformacija jekla"), "section", "tension"),
        "Računska širina razpoke": ("wmax", ("Največji razmik razpok", "Širina razpoke"), "section", "tension"),
    },
    "sls_slenderness": {"Vitkost": ("span", ("Dejansko razmerje", "Mejno razmerje"), "slenderness", "span")},
    "sls_deflection": {"Največji absolutni pomik": ("q", ("Največji pomik glede na tetivo podpor", "Mejni pomik"),
                                                  "deflections", "deflection")},
    "sls_stress_limits": {"Največja tlačna": ("sc", ("Mejna napetost betona",), None, None),
                          "Največja natezna": ("ss", ("Mejna napetost armature",), None, None)},
    "ec2_cover": {"Zahtevani nazivni": ("chosen", ("Nazivni krovni sloj",), "cover", "chosen")},
    "ec2_anchorage": {"": ("available", ("Osnovna sidrna dolžina",), "anchorage", "available")},
    "ec2_wall_detail": {label: (key, (step,), "wall", "wall") for label, key, step in (
        ("Najmanjša navpična", "vs", "Navpična armatura na obeh straneh"),
        ("Največja navpična", "vs", "Navpična armatura na obeh straneh"),
        ("Najmanjša vodoravna", "hs", "Zahtevana vodoravna armatura"),
        ("Največji razmik navpičnih", "vs", ""), ("Največji razmik vodoravnih", "hs", ""))},
    "ec2_local_bearing": {"Lokalni tlak": ("force", ("Lokalna tlačna odpornost",), "bearing", "bearing"),
                          "Prečna natezna": ("as_tie", ("Prečna natezna sila", "Nosilnost zasidrane natezne vezi"), "bearing", "bearing")},
    "ec2_rect_uls": {"Osni tlak": ("N", ("Največja tlačna osna sila ovojnice",), "section", "section"),
                     "Osni nateg": ("N", ("Skrajna natezna osna sila",), "section", "section"),
                     "Odmik od sredine": ("M", ("Spodnja meja M pri vneseni N", "Zgornja meja M pri vneseni N"),
                                         "section", "section")},
    "ec2_column_second_order": {"Kritična sila": ("N", ("Nazivna togost", "Kritična sila"), "section", "section")},
    "ec2_strip_shear": {f"Pas {axis}": (f"V_{axis}", (f"Nosilnost brez stremen · {axis}",), "section", "section") for axis in "xy"},
    "ec2_strip_steel_min": {"Glavna armatura": ("s_main", ("Zahtevana glavna armatura", "Glavna armatura iz razmika in premera"),
                                               "section", "tension"),
                          "Razdelilna armatura": ("s_cross", ("Zahtevana razdelilna armatura",), "section", "tension")},
}
VALIDATION_RULES = {
    "Statična višina d mora biti manjša": ("d", "0 < d < h"),
    "Odmika težišč armature morata biti manjša": ("a", "a < h / 2; a_t < h / 2"),
    "Negativni moment povzroča razpoke na zgornji strani": ("nt", "n_t > 0"),
    "Za kt izberite": ("kt", "k_t ∈ {0,4; 0,6}"),
    "Za beta izberite": ("beta", "beta ∈ {0,5; 1,0}"),
    "Pri rho > rho0 mora biti delež tlačne armature manjši": ("as_top_req", "rho′ < rho"),
}


class InspectionLink(QLabel):
    requested = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("calculationStatus")
        self.setWordWrap(True)
        self.setMaximumWidth(360)
        self.linkActivated.connect(lambda _: self.requested.emit())

    def show_value(self, text, *, linked=False):
        self.setTextInteractionFlags(Qt.LinksAccessibleByMouse | Qt.LinksAccessibleByKeyboard if linked else Qt.NoTextInteraction)
        self.setTextFormat(Qt.RichText if linked else Qt.PlainText)
        self.setText(f'<a href="check" style="color:inherit">{escape(text)}</a>' if linked else text)


class CheckInspection(QFrame):
    def __init__(self, definition, workspace, input_page, inputs):
        super().__init__()
        self.setObjectName("checkInspection")
        self.definition = definition
        self.workspace = workspace
        self.input_page = input_page
        self.inputs = inputs
        self.origin = None
        self.return_to = None
        self.control = None
        self.diagnostic = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 5, 10, 5)
        layout.setSpacing(3)
        header = QHBoxLayout()
        self.title = QLabel()
        self.title.setTextFormat(Qt.PlainText)
        self.title.setWordWrap(True)
        self.title.setObjectName("inspectionTitle")
        header.addWidget(self.title, 1)
        self.input_button = localize(QPushButton(), "Pokaži vnos")
        self.sketch_button = localize(QPushButton(), "Pokaži na skici")
        self.input_button.setIcon(workspace_icon("detail"))
        self.sketch_button.setIcon(workspace_icon("section"))
        back = localize(QPushButton(), "Nazaj")
        for button, callback in ((self.input_button, self.show_input), (self.sketch_button, self.show_sketch),
                                 (back, self.go_back)):
            header.addWidget(button)
            button.clicked.connect(callback)
        layout.addLayout(header)
        self.formula = QLabel()
        self.formula.setTextFormat(Qt.RichText)
        self.formula.setWordWrap(True)
        self.formula.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.formula)
        self.hide()

    def show_check(self, row, results):
        label = row["label"]
        rules = RULES.get(self.definition.meta.id, {})
        field, labels, mode, zone = next((rule for prefix, rule in rules.items() if label.startswith(prefix)),
                                         (None, (), None, None))
        steps = {step["label"]: step for step in results.get("steps", ())}
        if label.startswith("Strižna armatura"):
            calculated = "Računska količina stremen pri VEd > VRd,c"
            minimum = steps.get("Najmanjša strižna armatura", {}).get("value")
            if minimum is not None and row["demand"] > minimum:
                labels = (calculated, *labels[1:])
        self.open(label, field, mode, zone, [steps[name] for name in labels if name in steps], row=row)

    def show_validation(self, field, message):
        formula = ""
        if field is None or field == "a_s_tension_cm":
            key, formula = next((value for prefix, value in VALIDATION_RULES.items() if message.startswith(prefix)), (None, ""))
            field = field or key
        spec = next((spec for spec in getattr(self.definition, "fields", ()) if spec.key == field), None)
        if spec is not None and ("dovoljeni razpon" in message or "ustrezno enoto" in message):
            formula = f"{spec.minimum:g} ≤ {spec.key} ≤ {spec.maximum:g} {spec.unit}".rstrip()
        diagram = self.workspace.drawing
        mode = diagram.mode.itemData(0) if diagram is not None else None
        region = field if field in {"b", "h", "D", "span", "d", "chosen", "available", "a", "at", "n", "nt",
                                    "diameter", "diameter_top", "side_axis"} else None
        if mode == "section" and region not in {"b", "h", "D"}:
            region = {"a": "tension", "at": "compression", "n": "tension", "nt": "compression",
                      "diameter": "tension", "diameter_top": "compression"}.get(region, "section")
        if mode == "plan":
            region = "support"
        self.open(message, field, mode if region else None, region, (), equation=formula)

    def open(self, label, field, mode, region, steps, *, row=None, equation=""):
        diagram = self.workspace.drawing
        if self.origin is None:
            self.origin = (self.workspace.inspector.currentWidget(), diagram.mode.currentData() if diagram else None,
                           diagram.inspector_toggle.isChecked() if diagram else False, QApplication.focusWidget())
        self._mark_control(self.inputs.get(field))
        has_sketch = bool(diagram is not None and mode and diagram.mode.findData(mode) >= 0)
        self.diagnostic = (label, mode if has_sketch else None, region, steps, row, equation)
        self.input_button.setVisible(self.control is not None)
        self.sketch_button.setVisible(has_sketch)
        self.retranslate_ui()
        self.show()
        if has_sketch:
            self.show_sketch()
        if self.control is not None and (self.workspace.split or not has_sketch or row is None):
            self.show_input()
        elif not has_sketch:
            self.title.setFocus(Qt.OtherFocusReason)

    def _mark_control(self, control):
        for widget, enabled in ((self.control, False), (control, True)):
            if widget is not None:
                widget.setProperty("inspectionInput", enabled)
                widget.style().unpolish(widget)
                widget.style().polish(widget)
        self.control = control

    def show_input(self):
        if self.control is None:
            return
        diagram = self.workspace.drawing
        if self.workspace.split and diagram is not None:
            diagram.inspector_toggle.setChecked(True)
        self.workspace.inspector.setCurrentWidget(self.input_page)
        self.input_page.ensureWidgetVisible(self.control)
        self.control.setFocus(Qt.OtherFocusReason)

    def show_sketch(self):
        if self.diagnostic is None or self.diagnostic[1] is None:
            return
        _, mode, region, *_ = self.diagnostic
        diagram = self.workspace.drawing
        diagram.show_mode(mode)
        diagram.canvas.fit_view()
        diagram.canvas.highlight_inspection(region)
        self.workspace.show_drawing()

    def retranslate_ui(self):
        if self.diagnostic is None:
            return
        label, _, _, steps, row, equation = self.diagnostic
        title = tr(label)
        body = []
        if row is not None:
            demand, limit = (display_value(row[key], row["unit"]) for key in ("demand", "limit"))
            title += f" · {display_ratio(row['ratio'])}"
            relation = "≤" if row["ratio"] <= 1 else ">"
            body.append(f"{escape(demand)} {relation} {escape(limit)}")
        if equation:
            body.append(math_markup(equation))
        for step in steps:
            value = display_value(step["value"], step["unit"])
            formula = math_markup(tr(step["formula"])).replace("<super>", "<sup>").replace("</super>", "</sup>")
            body.append(f"<b>{escape(tr(step['label']))}</b> · {formula} · {escape(value)}")
        self.title.setText(title)
        self.formula.setText("<br/>".join(body))
        self.formula.setVisible(bool(body))

    def go_back(self):
        origin = self.origin
        callback = self.return_to
        self.clear()
        if origin is not None:
            page, mode, inspector_visible, previous_focus = origin
            diagram = self.workspace.drawing
            if diagram is not None:
                diagram.show_mode(mode)
                diagram.inspector_toggle.setChecked(inspector_visible)
            if page is not None:
                self.workspace.inspector.setCurrentWidget(page)
            if callback is not None:
                callback()
            if previous_focus is not None and isValid(previous_focus) and previous_focus.isVisible():
                previous_focus.setFocus(Qt.OtherFocusReason)

    def clear(self):
        self._mark_control(None)
        if diagram := self.workspace.drawing:
            diagram.canvas.highlight_inspection(None)
        self.origin = self.diagnostic = self.return_to = None
        self.hide()
