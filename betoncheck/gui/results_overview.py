from __future__ import annotations

from collections import Counter
import csv
from dataclasses import dataclass
from io import StringIO
from math import isfinite
from unicodedata import combining, normalize

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
)

from betoncheck.gui.ui_language import localize, localize_item
from betoncheck.localization import tr
from betoncheck.core.calculation import visible_element
from betoncheck.core.models import FAIL, INCOMPLETE, Project, RECALCULABLE_STATUSES, RESULT_STATUSES
from betoncheck.gui.export_file import choose_export_path, save_export
from betoncheck.tasks.concrete_checks import display_ratio
from betoncheck.tasks.registry import all_tasks


def search_text(value: str) -> str:
    return "".join(char for char in normalize("NFD", value.casefold()) if not combining(char))


@dataclass(frozen=True)
class ResultRow:
    task_id: str
    task_title: str
    element_id: str
    element_name: str
    status: str
    ratio: float | None
    included: bool


class ResultItem(QTreeWidgetItem):
    def __init__(self, row: ResultRow):
        ratio_text = display_ratio(row.ratio) if row.ratio is not None else "–"
        super().__init__([tr(row.task_title), row.element_name, tr(row.status), ratio_text])
        self.row = row
        report = tr("Vključeno v PDF") if row.included else tr("Izključeno iz PDF")
        self.setToolTip(0, f"{row.task_title}\n{report}")
        self.setToolTip(1, row.element_name)
        self.setToolTip(3, ratio_text)
        if row.status in (FAIL, INCOMPLETE):
            font = self.font(2)
            font.setUnderline(True)
            self.setFont(2, font)
            self.setToolTip(2, tr("Pokaži formulo, vnos in skico"))
        self.setTextAlignment(3, Qt.AlignRight | Qt.AlignVCenter)

    def __lt__(self, other):
        tree = self.treeWidget()
        if tree is None or not isinstance(other, ResultItem):
            return super().__lt__(other)
        column = tree.sortColumn()
        if column == 3:
            return self.sort_ratio() < other.sort_ratio()
        return search_text(self.text(column)) < search_text(other.text(column))

    def sort_ratio(self) -> float:
        return self.row.ratio if self.row.ratio is not None else float("-inf")


def _excel_text(value: str) -> str:
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value


def results_csv(rows: list[ResultRow]) -> bytes:
    stream = StringIO(newline="")
    writer = csv.writer(stream, delimiter=";")
    writer.writerow((tr("Kontrola"), "Element", "Status", tr("Največja izkoriščenost [%]"), tr("Vključeno v PDF")))
    for row in rows:
        ratio = row.ratio
        writer.writerow((
            _excel_text(row.task_title), _excel_text(row.element_name), row.status,
            f"{100 * ratio:.12g}".replace(".", ",") if ratio is not None and isfinite(ratio) else "",
            "Da" if row.included else "Ne",
        ))
    return stream.getvalue().encode("utf-8-sig")


class ResultsOverview(QWidget):
    open_element = Signal(str, str)
    open_warning = Signal(str, str)
    export_requested = Signal()
    calculate_requested = Signal(list)

    def __init__(self, project: Project):
        super().__init__()
        self.project = project
        root = QVBoxLayout(self)
        heading = localize(QLabel(""), "Rezultati projekta")
        heading.setObjectName("pageTitle")
        root.addWidget(heading)

        filters = QHBoxLayout()
        self.search = QLineEdit()
        localize(self.search, "Poišči kontrolo ali element", "setPlaceholderText")
        localize(self.search, "Iskanje po rezultatih", "setAccessibleName")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh)
        filters.addWidget(self.search, 1)
        self.filter = QComboBox()
        localize_item(self.filter, "Vsi statusi")
        for status in RESULT_STATUSES:
            localize_item(self.filter, status, status)
        localize(self.filter, "Filtriraj rezultate po statusu", "setAccessibleName")
        self.filter.currentIndexChanged.connect(self.refresh)
        filters.addWidget(self.filter)
        root.addLayout(filters)

        actions = QHBoxLayout()
        self.report_filter = QComboBox()
        localize(self.report_filter, "Vključenost v poročilo PDF", "setAccessibleName")
        localize_item(self.report_filter, "Vsi elementi")
        localize_item(self.report_filter, "Vključeni v PDF", True)
        localize_item(self.report_filter, "Izključeni iz PDF", False)
        self.report_filter.currentIndexChanged.connect(self.refresh)
        actions.addWidget(self.report_filter)
        actions.addStretch()

        self.open_button = localize(QPushButton(""), "Odpri")
        localize(self.open_button, "Odpri izbrani element", "setToolTip")
        self.open_button.clicked.connect(self.open_selected)
        actions.addWidget(self.open_button)

        self.export_csv_button = localize(QPushButton(""), "Izvozi CSV")
        localize(self.export_csv_button, "Izvozi prikazane vrstice za Excel", "setToolTip")
        self.export_csv_button.clicked.connect(self.export_csv)
        actions.addWidget(self.export_csv_button)
        export = localize(QPushButton(""), "Izvozi PDF")
        export.clicked.connect(self.export_requested)
        actions.addWidget(export)
        root.addLayout(actions)

        summary_row = QHBoxLayout()
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        summary_row.addWidget(self.summary, 1)
        self.calculate_button = localize(QPushButton(""), "Izračunaj neizvedene")
        localize(self.calculate_button, "Izračunaj neizvedene elemente med prikazanimi vrsticami", "setToolTip")
        self.calculate_button.clicked.connect(self.calculate_pending)
        summary_row.addWidget(self.calculate_button)
        root.addLayout(summary_row)
        self.table = QTreeWidget()
        localize(self.table, lambda: [tr(label) for label in ("Kontrola", "Element", "Status", "Izk.")],
                 "setHeaderLabels")
        self.table.headerItem().setToolTip(3, tr("Največja izkoriščenost med pogoji kontrole"))
        header = self.table.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for column, width in ((1, 100), (2, 112), (3, 70)):
            header.setSectionResizeMode(column, QHeaderView.Interactive)
            self.table.setColumnWidth(column, width)
        self.table.setRootIsDecorated(False)
        self.table.setAlternatingRowColors(True)
        self.table.setUniformRowHeights(True)
        self.table.setSortingEnabled(True)
        self.table.sortItems(0, Qt.AscendingOrder)
        self.table.itemSelectionChanged.connect(
            lambda: self.open_button.setEnabled(self.table.currentItem() is not None)
        )
        self.table.itemClicked.connect(self.inspect_status)
        self.table.itemActivated.connect(self.activate_result)
        root.addWidget(self.table, 1)
        self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def retranslate_ui(self):
        self.refresh()

    def refresh(self):
        if not hasattr(self, "table"):
            return
        selected = self.table.currentItem()
        selection = (selected.row.task_id, selected.row.element_id) if isinstance(selected, ResultItem) else None
        self.table.clear()
        counts = Counter()
        words = search_text(self.search.text()).split()
        report_filter = self.report_filter.currentData()
        status_filter = self.filter.currentData()
        chapters = self.project.report_configuration.get("chapters", {})
        items = []
        current = None
        definitions = all_tasks()
        for task in self.project.tasks:
            title = search_text(f"{task.title} {tr(task.title)}")
            excluded = set(chapters.get(task.id, {}).get("excluded_elements", ()))
            for element in task.elements:
                element = visible_element(definitions.get(task.definition_id), element)
                status = element.status
                counts[status] += 1
                if status_filter is not None and status != status_filter:
                    continue
                included = task.include_in_report and element.id not in excluded
                if report_filter is not None and included != report_filter:
                    continue
                text = f"{title} {search_text(element.name)}"
                if not all(word in text for word in words):
                    continue
                ratios = [row["ratio"] for row in element.results.get("checks", [])]
                row = ResultRow(task.id, task.title, element.id, element.name, status,
                                max(ratios) if ratios else None, included)
                item = ResultItem(row)
                items.append(item)
                if (task.id, element.id) == selection:
                    current = item
        self.table.addTopLevelItems(items)
        self.table.setCurrentItem(current)

        self.summary.setText(
            tr("Prikazano {shown} od {total} elementov", shown=len(items), total=counts.total()) + "\n"
            + " · ".join(f"{tr(status)}\u00a0{counts[status]}" for status in RESULT_STATUSES if counts[status])
            if counts else tr("Projekt še nima elementov za pregled.")
        )
        self.open_button.setEnabled(current is not None)
        self.export_csv_button.setEnabled(bool(items))
        self.calculate_button.setEnabled(any(item.row.status in RECALCULABLE_STATUSES for item in items))

    def calculate_pending(self):
        pending = [(row.task_id, row.element_id) for row in self.shown_rows() if row.status in RECALCULABLE_STATUSES]
        if pending:
            self.calculate_requested.emit(pending)

    def shown_rows(self) -> list[ResultRow]:
        return [self.table.topLevelItem(index).row for index in range(self.table.topLevelItemCount())]

    def export_csv(self):
        rows = self.shown_rows()
        if not rows:
            return
        path = choose_export_path(self, "Izvozi pregled rezultatov", "BetonCheck-rezultati.csv", ".csv", "CSV (*.csv)")
        if path is None:
            return
        data = results_csv(rows)
        save_export(self, tr("Izvoz CSV"), path, lambda file: file.write(data) == len(data))

    def open_selected(self):
        item = self.table.currentItem()
        if isinstance(item, ResultItem):
            self.open_element.emit(item.row.task_id, item.row.element_id)

    def inspect_status(self, item, column):
        if column == 2 and isinstance(item, ResultItem) and item.row.status in (FAIL, INCOMPLETE):
            self.open_warning.emit(item.row.task_id, item.row.element_id)
            return True
        return False

    def activate_result(self, item, column):
        if not self.inspect_status(item, column):
            self.open_selected()
