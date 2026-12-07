"""Evaluate one immutable input snapshot outside the Qt GUI thread."""

import logging

from PySide6.QtCore import QObject, QRunnable, Signal

from betoncheck.core.calculation import calculate_element


class CalculationSignals(QObject):
    finished = Signal(object)


class CalculationWorker(QRunnable):
    def __init__(self, definition, snapshot):
        super().__init__()
        self.definition = definition
        self.snapshot = snapshot
        self.signals = CalculationSignals()

    def run(self):
        error = None
        try:
            calculate_element(self.definition, self.snapshot)
        except ValueError as exc:
            error = exc
        except Exception:
            logging.getLogger(__name__).exception("Calculation failed for %s", self.definition.meta.id)
            error = ValueError("Izračun je prekinila notranja napaka. Podrobnosti so v diagnostičnem dnevniku.")
        self.signals.finished.emit(error)
