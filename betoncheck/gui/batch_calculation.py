"""Run pending elements one at a time while the review window remains responsive."""

from __future__ import annotations

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QProgressBar, QVBoxLayout

from betoncheck.gui.ui_language import localize
from betoncheck.localization import tr
from betoncheck.core.calculation import calculate_element, retire_calculation
from betoncheck.core.models import Element, INVALID, TaskInstance
from betoncheck.tasks.registry import get as get_task


class BatchCalculationDialog(QDialog):
    def __init__(self, pending: list[tuple[TaskInstance, Element]], parent=None):
        super().__init__(parent)
        localize(self, "Izračun neizvedenih elementov", "setWindowTitle")
        self.setMinimumWidth(420)
        self.pending = pending
        self.processed = 0
        self.completed_task_ids: set[str] = set()
        self.errors: list[str] = []

        layout = QVBoxLayout(self)
        self.label = localize(QLabel(""), "Priprava izračunov.")
        self.label.setTextFormat(Qt.PlainText)
        self.label.setWordWrap(True)
        layout.addWidget(self.label)
        self.progress = QProgressBar()
        self.progress.setRange(0, len(pending))
        self.progress.setValue(0)
        self.progress.setFormat("%v / %m")
        layout.addWidget(self.progress)

        buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Cancel).setText(tr("Prekliči"))
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.calculate_next)
        self.finished.connect(self.timer.stop)

    def start(self):
        self.timer.start(15)
        self.exec()

    def calculate_next(self):
        if self.processed == len(self.pending):
            self.accept()
            return
        task, element = self.pending[self.processed]
        self.label.setText(f"{tr(task.title)} · {element.name}")
        try:
            calculate_element(get_task(task.definition_id), element)
        except (ValueError, KeyError, ArithmeticError, TypeError) as error:
            retire_calculation(element, INVALID)
            self.errors.append(f"{tr(task.title)} · {element.name}\n{tr(str(error))}")
        self.completed_task_ids.add(task.id)

        self.processed += 1
        self.progress.setValue(self.processed)
        self.timer.start(15)
