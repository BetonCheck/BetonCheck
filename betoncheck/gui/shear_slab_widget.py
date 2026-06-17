from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from betoncheck.core.models import Element, TaskInstance
from betoncheck.tasks.registry import get as get_task


class ShearSlabWidget(QWidget):
    def __init__(self, task: TaskInstance, parent=None):
        super().__init__(parent)
        self.task = task
        self.task_def = get_task(task.definition_id)

        root = QHBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(16)

        sidebar = QWidget()
        sidebar.setObjectName("taskSidebar")
        sidebar.setMinimumWidth(280)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(16, 16, 16, 16)
        sidebar_layout.setSpacing(10)

        elements_title = QLabel("Elements")
        elements_title.setObjectName("sectionTitle")
        sidebar_layout.addWidget(elements_title)

        self.table = QTableWidget(0, 2)
        self.table.setObjectName("elementTable")
        self.table.setHorizontalHeaderLabels(["Element", "Status"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        sidebar_layout.addWidget(self.table, 1)

        btnrow = QHBoxLayout()
        btnrow.setContentsMargins(0, 0, 0, 0)
        btnrow.setSpacing(8)
        self.add_btn = QPushButton("Add element")
        self.add_btn.setObjectName("secondaryButton")
        self.del_btn = QPushButton("Delete")
        self.del_btn.setObjectName("dangerButton")
        btnrow.addWidget(self.add_btn, 1)
        btnrow.addWidget(self.del_btn, 1)
        sidebar_layout.addLayout(btnrow)

        self.include_chk = QCheckBox("Include in report")
        self.include_chk.setObjectName("reportToggle")
        self.include_chk.setChecked(self.task.include_in_report)
        sidebar_layout.addWidget(self.include_chk)

        root.addWidget(sidebar, 1)

        editor = QWidget()
        editor.setObjectName("contentCard")
        editor_layout = QVBoxLayout(editor)
        editor_layout.setContentsMargins(18, 18, 18, 18)
        editor_layout.setSpacing(14)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        title_block = QVBoxLayout()
        title_block.setContentsMargins(0, 0, 0, 0)
        title_block.setSpacing(2)
        title = QLabel("Shear Slab Check")
        title.setObjectName("pageTitle")
        subtitle = QLabel("EC2 / ULS")
        subtitle.setObjectName("mutedLabel")
        title_block.addWidget(title)
        title_block.addWidget(subtitle)
        header.addLayout(title_block, 1)
        self.run_btn = QPushButton("Run check")
        self.run_btn.setObjectName("primaryButton")
        self.run_btn.setMinimumWidth(140)
        header.addWidget(self.run_btn, 0, Qt.AlignTop)
        editor_layout.addLayout(header)

        forms = QHBoxLayout()
        forms.setContentsMargins(0, 0, 0, 0)
        forms.setSpacing(14)

        input_section = QWidget()
        input_section.setObjectName("formSection")
        input_layout = QVBoxLayout(input_section)
        input_layout.setContentsMargins(14, 14, 14, 14)
        input_layout.setSpacing(10)
        input_title = QLabel("Input Data")
        input_title.setObjectName("sectionTitle")
        input_layout.addWidget(input_title)

        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(9)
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
        form.addRow("a_s bottom", self.in_as)
        form.addRow("Asl", self.in_Asl)
        form.addRow("VEd,max", self.in_VEd)
        form.addRow("NEd,comp", self.in_NEd)
        form.addRow("fck", self.in_fck)
        form.addRow("fyk", self.in_fyk)
        input_layout.addLayout(form)
        forms.addWidget(input_section, 1)

        reinforcement_section = QWidget()
        reinforcement_section.setObjectName("formSection")
        reinforcement_layout = QVBoxLayout(reinforcement_section)
        reinforcement_layout.setContentsMargins(14, 14, 14, 14)
        reinforcement_layout.setSpacing(10)
        reinforcement_title = QLabel("Shear Reinforcement")
        reinforcement_title.setObjectName("sectionTitle")
        reinforcement_layout.addWidget(reinforcement_title)

        form2 = QFormLayout()
        form2.setContentsMargins(0, 0, 0, 0)
        form2.setHorizontalSpacing(14)
        form2.setVerticalSpacing(9)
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
        form2.addRow("phi", self.re_phi)
        form2.addRow("legs", self.re_legs)
        form2.addRow("spacing s", self.re_s)
        reinforcement_layout.addLayout(form2)
        reinforcement_layout.addStretch(1)
        forms.addWidget(reinforcement_section, 1)
        editor_layout.addLayout(forms)

        results_title = QLabel("Results")
        results_title.setObjectName("sectionTitle")
        editor_layout.addWidget(results_title)

        self.res_lbl = QLabel("Results: -")
        self.res_lbl.setObjectName("resultPanel")
        self.res_lbl.setWordWrap(True)
        self.res_lbl.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.res_lbl.setMinimumHeight(130)
        editor_layout.addWidget(self.res_lbl, 1)

        root.addWidget(editor, 2)

        self.add_btn.clicked.connect(self.add_element)
        self.del_btn.clicked.connect(self.delete_element)
        self.table.currentCellChanged.connect(self.on_select)
        self.run_btn.clicked.connect(self.run_calc)
        self.include_chk.toggled.connect(self.on_include_toggled)

        self.refresh_table()
        if self.task.elements:
            self.table.selectRow(0)

    def on_include_toggled(self, v: bool):
        self.task.include_in_report = bool(v)

    def refresh_table(self):
        self.table.setRowCount(len(self.task.elements))
        for i, e in enumerate(self.task.elements):
            self.table.setItem(i, 0, QTableWidgetItem(e.name))
            self.table.setItem(i, 1, QTableWidgetItem(e.status))
        self.table.resizeColumnsToContents()

    def current_element(self) -> Optional[Element]:
        r = self.table.currentRow()
        if r < 0 or r >= len(self.task.elements):
            return None
        return self.task.elements[r]

    def add_element(self):
        e = Element(name=f"Element {len(self.task.elements)+1}")
        e.inputs = self.task_def.default_element_inputs()
        e.chosen_reinf = self.task_def.default_chosen_reinf()
        self.task.elements.append(e)
        self.refresh_table()
        self.table.selectRow(len(self.task.elements) - 1)

    def delete_element(self):
        r = self.table.currentRow()
        if r < 0:
            return
        self.task.elements.pop(r)
        self.refresh_table()
        if self.task.elements:
            self.table.selectRow(max(0, r - 1))
        else:
            self.res_lbl.setText("Results: -")

    def on_select(self):
        e = self.current_element()
        if not e:
            return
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

        self.update_results_label(e)

    def update_results_label(self, e: Element):
        res = e.results or {}
        if not res:
            self.res_lbl.setText("Results: -")
            return
        txt = (
            f"VRd,c = {res.get('VRd_c_kN', 0):.2f} kN,  VRd,max = {res.get('VRd_max_kN', 0):.2f} kN\n"
            f"{res.get('req_type','')}\n"
            f"Asw/s required = {res.get('Asw_s_req_cm2_per_m', 0):.2f} cm^2/m\n"
            f"Asw/s actual = {res.get('Asw_s_act_cm2_per_m', 0):.2f} cm^2/m\n"
            f"sl,max = {res.get('sl_max_cm', 0):.2f} cm\n"
            f"Utilization = {res.get('utilization', 0):.3f} (<=1 OK)\n"
            f"Status: {e.status}"
        )
        self.res_lbl.setText(txt)

    def run_calc(self):
        e = self.current_element()
        if not e:
            QMessageBox.warning(self, "BetonCheck", "Select an element first.")
            return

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

        try:
            e.results = self.task_def.run(e.inputs, e.chosen_reinf)
            e.status = self.task_def.summarize_status(e.results)
        except Exception as ex:
            QMessageBox.critical(self, "Error", str(ex))
            return

        self.refresh_table()
        self.update_results_label(e)
