from __future__ import annotations
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTreeWidget, QTreeWidgetItem,
    QFileDialog, QMessageBox, QStackedWidget, QLabel
)
from PySide6.QtGui import QAction
from PySide6.QtCore import Qt

from betoncheck.core.models import Project, TaskInstance, Element, save_project, load_project
from betoncheck.tasks.registry import all_tasks
from betoncheck.gui.diagnostics_dialog import DiagnosticsDialog
from betoncheck.gui.shear_slab_widget import ShearSlabWidget
from betoncheck.reporting.pdf_report import build_project_report_pdf


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("BetonCheck")
        self.resize(1200, 720)

        self.project_dir: Optional[Path] = None
        self.project: Optional[Project] = None

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Projekt / Taski"])
        self.stack = QStackedWidget()

        placeholder = QWidget()
        pl = QVBoxLayout(placeholder)
        pl.addWidget(QLabel("Ustvari ali odpri projekt."), alignment=Qt.AlignCenter)
        self.stack.addWidget(placeholder)

        central = QWidget()
        layout = QHBoxLayout(central)
        layout.addWidget(self.tree, 1)
        layout.addWidget(self.stack, 3)
        self.setCentralWidget(central)

        self._make_actions()
        self.tree.itemSelectionChanged.connect(self.on_tree_select)

    def _make_actions(self):
        menubar = self.menuBar()

        # ---- File menu
        filem = menubar.addMenu("Datoteka")

        a_new = QAction("Nov projekt", self)
        a_new.triggered.connect(self.new_project)
        filem.addAction(a_new)

        a_open = QAction("Odpri projekt…", self)
        a_open.triggered.connect(self.open_project)
        filem.addAction(a_open)

        a_save = QAction("Shrani", self)
        a_save.triggered.connect(self.save)
        filem.addAction(a_save)

        filem.addSeparator()

        a_add_task = QAction("Dodaj task…", self)
        a_add_task.triggered.connect(self.add_task)
        filem.addAction(a_add_task)

        filem.addSeparator()

        a_report = QAction("Izvozi poročilo (PDF)…", self)
        a_report.triggered.connect(self.export_report)
        filem.addAction(a_report)

        filem.addSeparator()

        a_exit = QAction("Izhod", self)
        a_exit.triggered.connect(self.close)
        filem.addAction(a_exit)

        # ---- Help menu (Diagnostics)
        helpm = menubar.addMenu("Pomoč")
        a_diag = QAction("Diagnostika…", self)
        a_diag.triggered.connect(self.show_diagnostics)
        helpm.addAction(a_diag)

    def show_diagnostics(self):
        dlg = DiagnosticsDialog(self)
        dlg.exec()

    def new_project(self):
        d = QFileDialog.getExistingDirectory(self, "Izberi mapo projekta")
        if not d:
            return
        self.project_dir = Path(d)
        self.project = Project(name=self.project_dir.name)
        save_project(self.project_dir, self.project)
        self.refresh_tree()

    def open_project(self):
        d = QFileDialog.getExistingDirectory(self, "Odpri mapo projekta")
        if not d:
            return
        self.project_dir = Path(d)
        try:
            self.project = load_project(self.project_dir)
        except Exception as ex:
            QMessageBox.critical(self, "Napaka", f"Ne morem odpreti projekta: {ex}")
            return
        self.refresh_tree()

    def save(self):
        if not self.project_dir or not self.project:
            return
        save_project(self.project_dir, self.project)

    def add_task(self):
        if not self.project:
            QMessageBox.information(self, "BetonCheck", "Najprej ustvari ali odpri projekt.")
            return
        task_def = all_tasks().get("shear_slab")
        if not task_def:
            QMessageBox.critical(self, "Napaka", "Task shear_slab ni registriran.")
            return
        t = TaskInstance(definition_id=task_def.meta.id, title=task_def.meta.name)

        e = Element(name="Element 1")
        e.inputs = task_def.default_element_inputs()
        e.chosen_reinf = task_def.default_chosen_reinf()
        t.elements.append(e)

        self.project.tasks.append(t)
        self.save()
        self.refresh_tree()

    def refresh_tree(self):
        self.tree.clear()
        self.stack.setCurrentIndex(0)

        if not self.project:
            return

        root = QTreeWidgetItem([self.project.name])
        root.setData(0, Qt.UserRole, ("project", None))
        self.tree.addTopLevelItem(root)
        root.setExpanded(True)

        for ti in self.project.tasks:
            t_item = QTreeWidgetItem([ti.title])
            t_item.setData(0, Qt.UserRole, ("task", ti.id))
            root.addChild(t_item)

        self.tree.expandAll()

    def on_tree_select(self):
        items = self.tree.selectedItems()
        if not items:
            return
        kind, obj_id = items[0].data(0, Qt.UserRole) or (None, None)
        if kind == "task":
            self.open_task(obj_id)

    def open_task(self, task_instance_id: str):
        if not self.project:
            return
        ti = next((t for t in self.project.tasks if t.id == task_instance_id), None)
        if not ti:
            return

        if ti.definition_id == "shear_slab":
            w = ShearSlabWidget(ti)
        else:
            w = QWidget()
            lay = QVBoxLayout(w)
            lay.addWidget(QLabel(f"Task '{ti.definition_id}' še ni implementiran."))

        self.stack.addWidget(w)
        self.stack.setCurrentWidget(w)

    def export_report(self):
        if not self.project_dir or not self.project:
            QMessageBox.information(self, "BetonCheck", "Najprej odpri projekt.")
            return

        out, _ = QFileDialog.getSaveFileName(
            self,
            "Shrani PDF poročilo",
            str(self.project_dir / "porocilo.pdf"),
            "PDF (*.pdf)"
        )
        if not out:
            return

        self.save()
        try:
            build_project_report_pdf(Path(out), self.project.to_dict())
            QMessageBox.information(self, "BetonCheck", "Poročilo ustvarjeno.")
        except Exception as ex:
            QMessageBox.critical(self, "Napaka", f"Napaka pri poročilu: {ex}")
