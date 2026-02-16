from __future__ import annotations
from typing import Optional
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QPushButton,
    QLabel, QTableWidget, QTableWidgetItem, QMessageBox, QSpinBox, QDoubleSpinBox, QCheckBox
)
from PySide6.QtCore import Qt

from betoncheck.core.models import TaskInstance, Element
from betoncheck.tasks.registry import get as get_task

class ShearSlabWidget(QWidget):
    def __init__(self, task: TaskInstance, parent=None):
        super().__init__(parent)
        self.task = task
        self.task_def = get_task(task.definition_id)

        root = QHBoxLayout(self)

        left = QVBoxLayout()
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Element", "Status"])
        self.table.horizontalHeader().setStretchLastSection(True)
        left.addWidget(QLabel("Elementi"))
        left.addWidget(self.table)

        btnrow = QHBoxLayout()
        self.add_btn = QPushButton("Dodaj element")
        self.del_btn = QPushButton("Izbriši")
        btnrow.addWidget(self.add_btn)
        btnrow.addWidget(self.del_btn)
        left.addLayout(btnrow)

        self.include_chk = QCheckBox("Vključi poglavje v poročilo")
        self.include_chk.setChecked(self.task.include_in_report)
        left.addWidget(self.include_chk)

        root.addLayout(left, 1)

        right = QVBoxLayout()
        right.addWidget(QLabel("Vhodni podatki"))

        form = QFormLayout()
        self.in_b = QDoubleSpinBox(); self.in_b.setRange(1, 10000); self.in_b.setDecimals(2); self.in_b.setSuffix(" cm")
        self.in_h = QDoubleSpinBox(); self.in_h.setRange(1, 10000); self.in_h.setDecimals(2); self.in_h.setSuffix(" cm")
        self.in_as = QDoubleSpinBox(); self.in_as.setRange(0, 1000); self.in_as.setDecimals(2); self.in_as.setSuffix(" cm")
        self.in_Asl = QDoubleSpinBox(); self.in_Asl.setRange(0, 10000); self.in_Asl.setDecimals(3); self.in_Asl.setSuffix(" cm²")
        self.in_VEd = QDoubleSpinBox(); self.in_VEd.setRange(0, 1e9); self.in_VEd.setDecimals(2); self.in_VEd.setSuffix(" kN")
        self.in_NEd = QDoubleSpinBox(); self.in_NEd.setRange(-1e9, 1e9); self.in_NEd.setDecimals(2); self.in_NEd.setSuffix(" kN")
        self.in_fck = QDoubleSpinBox(); self.in_fck.setRange(5, 200); self.in_fck.setDecimals(1); self.in_fck.setSuffix(" MPa")
        self.in_fyk = QDoubleSpinBox(); self.in_fyk.setRange(200, 800); self.in_fyk.setDecimals(0); self.in_fyk.setSuffix(" MPa")

        form.addRow("b", self.in_b)
        form.addRow("h", self.in_h)
        form.addRow("a_s (spodaj)", self.in_as)
        form.addRow("Asl", self.in_Asl)
        form.addRow("VEd,max", self.in_VEd)
        form.addRow("NEd,prip (+ tlačno)", self.in_NEd)
        form.addRow("fck", self.in_fck)
        form.addRow("fyk", self.in_fyk)
        right.addLayout(form)

        right.addWidget(QLabel("Izbira dejanske strižne armature"))

        form2 = QFormLayout()
        self.re_phi = QDoubleSpinBox(); self.re_phi.setRange(4, 40); self.re_phi.setDecimals(0); self.re_phi.setSuffix(" mm")
        self.re_legs = QSpinBox(); self.re_legs.setRange(1, 10)
        self.re_s = QDoubleSpinBox(); self.re_s.setRange(2, 100); self.re_s.setDecimals(1); self.re_s.setSuffix(" cm")
        form2.addRow("ϕ", self.re_phi)
        form2.addRow("št. krakov", self.re_legs)
        form2.addRow("razmak s", self.re_s)
        right.addLayout(form2)

        self.run_btn = QPushButton("Izvedi kontrolo")
        right.addWidget(self.run_btn)

        self.res_lbl = QLabel("Rezultati: -")
        self.res_lbl.setWordWrap(True)
        right.addWidget(self.res_lbl, 1)

        root.addLayout(right, 2)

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
        self.table.selectRow(len(self.task.elements)-1)

    def delete_element(self):
        r = self.table.currentRow()
        if r < 0:
            return
        self.task.elements.pop(r)
        self.refresh_table()
        if self.task.elements:
            self.table.selectRow(max(0, r-1))
        else:
            self.res_lbl.setText("Rezultati: -")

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
            self.res_lbl.setText("Rezultati: -")
            return
        txt = (
            f"VRd,c = {res.get('VRd_c_kN', 0):.2f} kN,  VRd,max = {res.get('VRd_max_kN', 0):.2f} kN\n"
            f"{res.get('req_type','')}\n"
            f"Asw/s potrebna = {res.get('Asw_s_req_cm2_per_m', 0):.2f} cm²/m\n"
            f"Asw/s dejanska = {res.get('Asw_s_act_cm2_per_m', 0):.2f} cm²/m\n"
            f"sl,max = {res.get('sl_max_cm', 0):.2f} cm\n"
            f"Izkoriščenost = {res.get('utilization', 0):.3f} (<=1 OK)\n"
            f"Status: {e.status}"
        )
        self.res_lbl.setText(txt)

    def run_calc(self):
        e = self.current_element()
        if not e:
            QMessageBox.warning(self, "BetonCheck", "Najprej izberi element.")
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
            QMessageBox.critical(self, "Napaka", str(ex))
            return

        self.refresh_table()
        self.update_results_label(e)
