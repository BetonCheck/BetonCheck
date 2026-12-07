from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, QSignalBlocker, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from betoncheck.gui.ui_language import localize, localize_row, localize_tab
from betoncheck.localization import tr
from betoncheck.core.calculation import calculate_element
from betoncheck.core.models import Element, TaskInstance, result_status
from betoncheck.gui.concrete_check_widget import show_calculation_trace
from betoncheck.gui.drawing_workspace import DrawingWorkspace
from betoncheck.gui.element_visualization import ElementVisualization
from betoncheck.gui.workspace_icons import workspace_icon
from betoncheck.reporting.element_diagram import numeric
from betoncheck.tasks.concrete_checks import display_ratio, display_value
from betoncheck.tasks.registry import get as get_task


class ShearSlabWidget(QWidget):
    changed = Signal()

    def __init__(self, task: TaskInstance, parent=None):
        super().__init__(parent)
        self.task = task
        self.task_def = get_task(task.definition_id)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        command_bar = QWidget()
        command_bar.setObjectName("calculationCommandBar")
        command_layout = QVBoxLayout(command_bar)
        command_layout.setContentsMargins(10, 7, 10, 7)
        command_layout.setSpacing(5)
        header = QHBoxLayout()
        self.title_label = localize(QLabel(), lambda: tr(self.task.title))
        self.title_label.setObjectName("pageTitle")
        self.title_label.setTextFormat(Qt.PlainText)
        self.title_label.setWordWrap(True)
        header.addWidget(self.title_label, 1)
        self.run_btn = localize(QPushButton(""), "Izračunaj")
        self.run_btn.setObjectName("primaryButton")
        header.addWidget(self.run_btn, 0, Qt.AlignVCenter)
        command_layout.addLayout(header)

        controls = QHBoxLayout()
        label = QLabel("Element")
        controls.addWidget(label)
        self.elements = QComboBox()
        localize(self.elements, "Izbrani element", "setAccessibleName")
        self.elements.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.elements.setMinimumContentsLength(12)
        label.setBuddy(self.elements)
        controls.addWidget(self.elements, 1)
        self.add_btn = localize(QPushButton(""), "Nov")
        self.add_btn.setIcon(workspace_icon("add"))
        localize(self.add_btn, "Nov element", "setToolTip")
        controls.addWidget(self.add_btn)
        options = localize(QPushButton(""), "Možnosti")
        menu = QMenu(options)
        self.del_btn = localize(menu.addAction(""), "Odstrani element …")
        options.setMenu(menu)
        controls.addWidget(options)
        self.status = QLabel()
        self.status.setObjectName("calculationStatus")
        self.status.setMaximumWidth(360)
        self.status.setWordWrap(True)
        controls.addWidget(self.status, 1)
        command_layout.addLayout(controls)
        root.addWidget(command_bar)

        self.report_checkbox = localize(QCheckBox(""), "Vključi v poročilo PDF")
        self.report_checkbox.setChecked(task.include_in_report)
        editor = QWidget()
        form = QFormLayout(editor)
        form.setContentsMargins(12, 9, 12, 9)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(5)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        geometry = localize(QLabel(""), "Geometrija, vplivi in materiali")
        geometry.setObjectName("fieldGroupHeading")
        form.addRow(geometry)
        self.in_b = QDoubleSpinBox()
        self.in_b.setRange(1, 10000)
        self.in_b.setDecimals(2)
        self.in_b.setSuffix(" cm")
        self.in_h = QDoubleSpinBox()
        self.in_h.setRange(1, 10000)
        self.in_h.setDecimals(2)
        self.in_h.setSuffix(" cm")
        self.in_as = QDoubleSpinBox()
        self.in_as.setRange(0, 1000)
        self.in_as.setDecimals(2)
        self.in_as.setSuffix(" cm")
        self.in_Asl = QDoubleSpinBox()
        self.in_Asl.setRange(0, 10000)
        self.in_Asl.setDecimals(3)
        self.in_Asl.setSuffix(" cm^2")
        self.in_VEd = QDoubleSpinBox()
        self.in_VEd.setRange(0, 1e9)
        self.in_VEd.setDecimals(2)
        self.in_VEd.setSuffix(" kN")
        self.in_NEd = QDoubleSpinBox()
        self.in_NEd.setRange(-1e9, 1e9)
        self.in_NEd.setDecimals(2)
        self.in_NEd.setSuffix(" kN")
        self.in_fck = QDoubleSpinBox()
        self.in_fck.setRange(5, 200)
        self.in_fck.setDecimals(1)
        self.in_fck.setSuffix(" MPa")
        self.in_fyk = QDoubleSpinBox()
        self.in_fyk.setRange(200, 800)
        self.in_fyk.setDecimals(0)
        self.in_fyk.setSuffix(" MPa")

        form.addRow("b", self.in_b)
        form.addRow("h", self.in_h)
        localize_row(form, "a_s spodaj", self.in_as)
        form.addRow("Asl", self.in_Asl)
        form.addRow("VEd,max", self.in_VEd)
        localize_row(form, "NEd, tlak", self.in_NEd)
        form.addRow("fck", self.in_fck)
        form.addRow("fyk", self.in_fyk)
        reinforcement_title = localize(QLabel(""), "Strižna armatura")
        reinforcement_title.setObjectName("fieldGroupHeading")
        form.addRow(reinforcement_title)
        self.re_phi = QDoubleSpinBox()
        self.re_phi.setRange(4, 40)
        self.re_phi.setDecimals(0)
        self.re_phi.setSuffix(" mm")
        self.re_legs = QSpinBox()
        self.re_legs.setRange(1, 10)
        self.re_s = QDoubleSpinBox()
        self.re_s.setRange(2, 100)
        self.re_s.setDecimals(1)
        self.re_s.setSuffix(" cm")
        localize_row(form, "Premer stremena", self.re_phi)
        localize_row(form, "Število krakov", self.re_legs)
        localize_row(form, "Razmik s", self.re_s)
        form.addRow(self.report_checkbox)

        self.input_page = QScrollArea()
        self.input_page.setWidgetResizable(True)
        self.input_page.setWidget(editor)
        self.result_page = QWidget()
        result_layout = QVBoxLayout(self.result_page)
        result_layout.setContentsMargins(12, 9, 12, 9)
        self.trace_btn = localize(QPushButton(""), "Postopek")
        self.trace_btn.setEnabled(False)
        self.trace_btn.clicked.connect(self.show_trace)
        result_layout.addWidget(self.trace_btn, 0, Qt.AlignLeft)
        self.res_lbl = localize(QLabel(""), "Rezultat še ni izračunan.")
        self.res_lbl.setObjectName("resultPanel")
        self.res_lbl.setTextFormat(Qt.PlainText)
        self.res_lbl.setWordWrap(True)
        self.res_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        result_layout.addWidget(self.res_lbl)
        result_layout.addStretch(1)

        self.sections = QTabWidget()
        self.sections.setObjectName("calculationSections")
        localize_tab(self.sections, self.input_page, "Vhodni podatki", workspace_icon("detail"))
        localize_tab(self.sections, self.result_page, "Rezultat", workspace_icon("chart"))
        self.visualization = ElementVisualization(self.task_def)
        self.drawing_workspace = DrawingWorkspace(self.sections, self.visualization, self)
        root.addWidget(self.drawing_workspace, 1)

        self.add_btn.clicked.connect(self.add_element)
        self.del_btn.triggered.connect(self.delete_element)
        self.elements.currentIndexChanged.connect(self.on_select)
        self.run_btn.clicked.connect(self.run_calc)
        self.report_checkbox.toggled.connect(self.on_include_toggled)
        self._input_controls = (
            self.in_b, self.in_h, self.in_as, self.in_Asl, self.in_VEd, self.in_NEd,
            self.in_fck, self.in_fyk, self.re_phi, self.re_legs, self.re_s,
        )
        for field in self._input_controls:
            field.valueChanged.connect(self.invalidate_result)

        self.refresh_elements()
        self.on_select()

    def on_include_toggled(self, v: bool):
        self.task.include_in_report = bool(v)
        self.changed.emit()

    def refresh_elements(self):
        previous = self.elements.currentIndex()
        with QSignalBlocker(self.elements):
            self.elements.clear()
            for element in self.task.elements:
                self.elements.addItem(self.element_label(element))
            self.elements.setCurrentIndex(min(max(previous, 0), self.elements.count() - 1))

    def current_element(self) -> Optional[Element]:
        index = self.elements.currentIndex()
        if 0 <= index < len(self.task.elements):
            return self.task.elements[index]
        return None

    def add_element(self):
        e = Element(name=f"Element {len(self.task.elements)+1}")
        e.inputs = self.task_def.default_element_inputs()
        e.chosen_reinf = self.task_def.default_chosen_reinf()
        self.task.elements.append(e)
        self.refresh_elements()
        self.elements.setCurrentIndex(len(self.task.elements) - 1)
        self.on_select()
        self.sections.setCurrentWidget(self.input_page)
        self.changed.emit()

    def delete_element(self):
        r = self.elements.currentIndex()
        element = self.current_element()
        if element is None:
            return
        response = QMessageBox.question(
            self, tr("Odstrani element"), f'Odstranim element »{element.name}« iz te kontrole?',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if response != QMessageBox.Yes:
            return
        self.task.elements.pop(r)
        self.refresh_elements()
        self.on_select()
        self.changed.emit()

    def on_select(self):
        e = self.current_element()
        self.run_btn.setEnabled(e is not None)
        self.del_btn.setEnabled(e is not None)
        self.input_page.setEnabled(e is not None)
        if e is None:
            self.trace_btn.setEnabled(False)
            self.res_lbl.setText(tr("Rezultat še ni izračunan."))
            self.set_status(tr("Izberite element."), "pending")
            self.visualization.set_element(None)
            return
        blockers = [QSignalBlocker(field) for field in self._input_controls]
        try:
            inp = {**self.task_def.default_element_inputs(), **(e.inputs or {})}
            self.in_b.setValue(float(inp["b_cm"]))
            self.in_h.setValue(float(inp["h_cm"]))
            self.in_as.setValue(float(inp["a_s_tension_cm"]))
            self.in_Asl.setValue(float(inp["Asl_cm2"]))
            self.in_VEd.setValue(float(inp["VEd_kN"]))
            self.in_NEd.setValue(float(inp.get("NEd_kN", 0.0)))
            self.in_fck.setValue(float(inp["fck_MPa"]))
            self.in_fyk.setValue(float(inp["fyk_MPa"]))

            ch = {**self.task_def.default_chosen_reinf(), **(e.chosen_reinf or {})}
            self.re_phi.setValue(float(ch["phi_mm"]))
            self.re_legs.setValue(int(ch["n_legs"]))
            self.re_s.setValue(float(ch["s_cm"]))

        finally:
            for blocker in blockers:
                blocker.unblock()

        self.update_results_label(e)

    def update_results_label(self, e: Element):
        self.visualization.set_element(e)
        res = e.results or {}
        self.trace_btn.setEnabled(bool(res))
        if not res:
            self.res_lbl.setText(tr("Rezultat še ni izračunan."))
            self.set_status(tr("Pripravljeno za izračun"), "pending")
            return
        status = result_status(e.status, res)
        self.set_status(tr(status), "pass" if status == "USTREZA" else "fail")
        labels = (
            ("VRd,c", "VRd_c_kN", "kN"),
            ("VRd,max", "VRd_max_kN", "kN"),
            (tr("Potrebni Asw/s"), "Asw_s_req_cm2_per_m", "cm²/m"),
            (tr("Dejanski Asw/s"), "Asw_s_act_cm2_per_m", "cm²/m"),
            (tr("Največji vzdolžni razmik"), "sl_max_cm", "cm"),
        )
        lines = [tr(status), tr(str(res.get("req_type") or ""))]
        lines.extend(
            f"{tr(label)} = {display_value(value, unit)}"
            for label, key, unit in labels if (value := numeric(res.get(key))) is not None
        )
        if (ratio := numeric(res.get("utilization"))) is not None:
            lines.append(tr("Izkoriščenost izbrane strižne armature: {ratio}", ratio=display_ratio(ratio)))
        txt = "\n".join(filter(None, lines))
        self.res_lbl.setText(txt)

    def set_status(self, text: str, state: str):
        self.status.setText(text)
        self.status.setProperty("resultState", state)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def show_results(self):
        element = self.current_element()
        if element is not None and element.results:
            self.sections.setCurrentWidget(self.result_page)

    def show_trace(self):
        element = self.current_element()
        if element is not None:
            data = {**element.inputs, **element.chosen_reinf}
            show_calculation_trace(
                self, element.name, tr("MSN · Strig plošče"), tr("Obstoječi model v BetonChecku."),
                list(data.items()), element.results,
            )

    def store_inputs(self, e: Element):
        e.inputs = dict(e.inputs or {})
        e.inputs.update({
            "b_cm": float(self.in_b.value()),
            "h_cm": float(self.in_h.value()),
            "a_s_tension_cm": float(self.in_as.value()),
            "Asl_cm2": float(self.in_Asl.value()),
            "VEd_kN": float(self.in_VEd.value()),
            "NEd_kN": float(self.in_NEd.value()),
            "fck_MPa": float(self.in_fck.value()),
            "fyk_MPa": float(self.in_fyk.value()),
        })
        e.chosen_reinf = dict(e.chosen_reinf or {})
        e.chosen_reinf.update({
            "phi_mm": float(self.re_phi.value()),
            "n_legs": int(self.re_legs.value()),
            "s_cm": float(self.re_s.value()),
        })

    def invalidate_result(self, _value):
        e = self.current_element()
        if e is None:
            return
        self.store_inputs(e)
        e.results = {}
        e.status = "NEIZVEDENO"
        self.elements.setItemText(self.elements.currentIndex(), f"{e.name} · {tr(e.status)}")
        self.update_results_label(e)
        self.changed.emit()

    def sync_results(self):
        self.refresh_elements()
        if (element := self.current_element()) is not None:
            self.update_results_label(element)

    @staticmethod
    def element_label(element):
        return f"{element.name} · {tr(result_status(element.status, element.results))}"

    def retranslate_ui(self):
        for index, element in enumerate(self.task.elements):
            self.elements.setItemText(index, self.element_label(element))
        if (element := self.current_element()) is not None:
            self.update_results_label(element)
        else:
            self.set_status(tr("Izberite element."), "pending")

    def run_calc(self):
        e = self.current_element()
        if not e:
            QMessageBox.warning(self, "BetonCheck", tr("Najprej izberi element."))
            return
        self.invalidate_result(None)
        try:
            calculate_element(self.task_def, e)
        except Exception as ex:
            QMessageBox.critical(self, tr("Napaka"), tr(str(ex)))
            return

        self.refresh_elements()
        self.update_results_label(e)
        self.show_results()
        self.changed.emit()
