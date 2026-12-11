from __future__ import annotations

from copy import deepcopy
from csv import reader
from html import escape
from io import StringIO

from PySide6.QtCore import QByteArray, QThreadPool, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QKeySequence, QShortcut, QUndoStack
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QMenu,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from betoncheck.gui.ui_language import localize, localize_item, localize_tab
from betoncheck.localization import tr
from betoncheck.core.calculation import calculate_element, current_status, retire_calculation, visible_element
from betoncheck.core.models import Element, INVALID, STALE, TaskInstance
from betoncheck.gui.calculation_worker import CalculationWorker
from betoncheck.gui.check_inspection import CheckInspection, InspectionLink
from betoncheck.gui.commands import bind_shortcut, menu_command
from betoncheck.gui.drawing_workspace import DrawingWorkspace
from betoncheck.gui.form_layout import NUMBER_WIDTH, configure_form, engineering_row
from betoncheck.gui.element_visualization import ElementVisualization
from betoncheck.gui.input_history import InputEdit
from betoncheck.gui.table_layout import ContentColumns
from betoncheck.gui.workspace_icons import workspace_icon
from betoncheck.gui.window_layout import AdaptiveRow, size_dialog
from betoncheck.tasks.concrete_checks import (
    CHECK_SCOPE,
    NO_RESULT,
    ConcreteCheck,
    FieldInputError,
    display_ratio,
    display_value,
)


FIELD_GROUPS = (
    ("Geometrija in razpon", set("b h d a at D cx cy dx dy d_x d_y edge_gap opening_gap side_axis span t length l0 ac0 ac1".split())),
    ("Vplivi in kombinacije", set("MEd VEd M N V MA MB M0 Mqp Mx My q N_x N_y V_x V_y G1 G2 Q1 Q2 Q3 force sc ss sigma".split())),
    ("Materiali", set("fck fyk fywk fctm fct ec es gamma_c gamma_s gamma_e alpha_cc age cement peak dg".split())),
    ("Armatura in detajli", set("As Asw as_long as_req as_top_req as_top as_bottom a_top a_bottom as_x as_y rho_x rho_y n nt n1 n2 diameter diameter_top phi legs rings first sr st st_in st_out s gap2 cover link chosen phi_main s_main phi_cross s_cross as_tie vphi vs hphi hs".split())),
)


class ConcreteCheckWidget(QWidget):
    changed = Signal()

    def __init__(self, task: TaskInstance, definition: ConcreteCheck):
        super().__init__()
        self.task = task
        self.definition = definition
        self.field_specs = {field.key: field for field in definition.fields}
        self.history = QUndoStack(self)
        self.history.setUndoLimit(150)
        self.edit_session = object()
        self.active_calculation = None
        self.queued_calculation = None
        self.auto_timer = QTimer(self)
        self.auto_timer.setSingleShot(True)
        self.auto_timer.setInterval(450)
        self.auto_timer.timeout.connect(self.request_auto_calculation)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        command_bar = QWidget()
        command_bar.setObjectName("calculationCommandBar")
        command_layout = QVBoxLayout(command_bar)
        command_layout.setContentsMargins(10, 7, 10, 7)
        command_layout.setSpacing(5)
        self.command_heading = QWidget()
        heading = QHBoxLayout(self.command_heading)
        heading.setContentsMargins(0, 0, 0, 0)
        self.heading_layout = heading
        self.title_label = localize(QLabel(), lambda: tr(self.task.title))
        self.title_label.setObjectName("pageTitle")
        self.title_label.setTextFormat(Qt.PlainText)
        self.title_label.setWordWrap(True)
        heading.addWidget(self.title_label, 1)
        self.run_button = localize(QPushButton(""), "Izračunaj")
        self.run_button.setObjectName("primaryButton")
        self.run_button.clicked.connect(self.request_calculation)
        localize(self.run_button, "Izračunaj kontrolo (Ctrl+Enter)", "setToolTip")
        heading.addWidget(self.run_button, 0, Qt.AlignVCenter)
        command_layout.addWidget(self.command_heading)
        for key in ("Ctrl+Return", "Ctrl+Enter"):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setContext(Qt.WidgetWithChildrenShortcut)
            shortcut.activated.connect(self.request_calculation)
        self.auto_calc = localize(QPushButton(""), "Samodejni izračun")
        self.auto_calc.setCheckable(True)
        localize(self.auto_calc, "Ponovi kontrolo po končanem urejanju vhodnih podatkov", "setToolTip")
        self.auto_calc.toggled.connect(self.toggle_auto_calculation)
        heading.addWidget(self.auto_calc)

        controls = QHBoxLayout()
        self.element_controls = controls
        self.short_header = False
        controls.setSpacing(6)
        element_title = QLabel("Element")
        controls.addWidget(element_title)
        self.elements = QComboBox()
        localize(self.elements, "Izbrani element", "setAccessibleName")
        self.elements.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.elements.setMinimumContentsLength(12)
        controls.addWidget(self.elements, 1)
        element_title.setBuddy(self.elements)

        add = localize(QPushButton(""), "Nov")
        add.setIcon(workspace_icon("add"))
        localize(add, "Nov element", "setToolTip")
        add.clicked.connect(self.add_element)
        controls.addWidget(add)
        options = localize(QPushButton(""), "Možnosti")
        localize(options, "Možnosti izbranega elementa", "setToolTip")
        menu = QMenu(options)
        self.auto_action = localize(menu.addAction(""), "Samodejni izračun")
        self.auto_action.setCheckable(True)
        self.auto_action.setVisible(False)
        self.auto_action.toggled.connect(self.auto_calc.setChecked)
        self.auto_calc.toggled.connect(self.auto_action.setChecked)
        for label, shortcuts, command, availability in (
            ("Razveljavi", ["Ctrl+Z"], self.history.undo, self.history.canUndoChanged),
            ("Uveljavi znova", ["Ctrl+Y", "Ctrl+Shift+Z"], self.history.redo, self.history.canRedoChanged),
        ):
            action = localize(menu.addAction("", command), label)
            action.setEnabled(False)
            availability.connect(action.setEnabled)
            action.setShortcuts([QKeySequence(key) for key in shortcuts])
            action.setShortcutContext(Qt.WidgetWithChildrenShortcut)
            self.addAction(action)
        menu.addSeparator()
        paste = localize(menu.addAction("", self.paste_parameters), "Prilepi parametre iz Excela …")
        paste.setShortcut(QKeySequence("Ctrl+Shift+V"))
        paste.setShortcutContext(Qt.WidgetWithChildrenShortcut)
        self.addAction(paste)
        menu.addSeparator()
        self.duplicate = localize(menu.addAction("", self.duplicate_element), "Podvoji vhodne podatke")
        self.previous_result = localize(menu.addAction("", self.show_previous_result), "Prejšnji rezultat …")
        menu.aboutToShow.connect(lambda: self.previous_result.setEnabled(
            bool(self.current_element() and self.current_element().previous_calculation)))
        if definition.examples:
            examples = localize(menu.addMenu(""), "Referenčni primeri", "setTitle")
            for name, inputs in definition.examples:
                action = examples.addAction("", lambda checked=False, label=name, data=inputs: self.add_example(label, data))
                localize(action, name)
        self.remove = localize(menu.addAction("", self.remove_element), "Odstrani element …")
        options.setMenu(menu)
        controls.addWidget(options)

        self.status = InspectionLink()
        self.status.requested.connect(self.open_governing_context)
        controls.addWidget(self.status, 1)
        command_layout.addLayout(controls)
        layout.addWidget(command_bar)

        self.report_checkbox = localize(QCheckBox(""), "Vključi v poročilo PDF")
        self.report_checkbox.setChecked(task.include_in_report)
        self.report_checkbox.toggled.connect(self.set_report_inclusion)
        self.sections = QTabWidget()
        self.sections.setObjectName("calculationSections")

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        document = QWidget()
        content = QVBoxLayout(document)
        content.setContentsMargins(14, 12, 14, 12)
        self.scroll.setWidget(document)
        localize_tab(self.sections, self.scroll, "Vhodni podatki", workspace_icon("detail"))

        self.form_section = QWidget()
        forms_layout = QVBoxLayout(self.form_section)
        forms_layout.setContentsMargins(0, 0, 0, 0)
        form = QFormLayout()
        configure_form(form)
        self.name = QLineEdit()
        self.name.setMaxLength(100)
        self.name.textEdited.connect(self.rename_element)
        engineering_row(form, "Oznaka elementa", self.name, width=270)
        forms_layout.addLayout(form)
        self.fields: dict[str, QLineEdit | QComboBox] = {}
        self.invalid_field = None
        self.error_field = None
        grouped: dict[str, list] = {}
        for field in definition.fields:
            group = next((title for title, keys in FIELD_GROUPS if field.key in keys), "Računske nastavitve in meje")
            grouped.setdefault(group, []).append(field)
        order = [title for title, _ in FIELD_GROUPS] + ["Računske nastavitve in meje"]
        for title in order:
            if title not in grouped:
                continue
            group_heading = localize(QLabel(), title)
            group_heading.setObjectName("fieldGroupHeading")
            form.addRow(group_heading)
            for field in grouped[title]:
                self.add_field(form, field)
        content.addWidget(self.form_section)
        content.addStretch()

        self.result_page = QScrollArea()
        self.result_page.setWidgetResizable(True)
        result_form = QWidget()
        result_layout = QVBoxLayout(result_form)
        result_layout.setContentsMargins(14, 12, 14, 12)
        self.result_page.setWidget(result_form)
        localize_tab(self.sections, self.result_page, "Rezultat", workspace_icon("chart"))
        result_commands, chart_commands = QWidget(), QWidget()
        actions, charts = QHBoxLayout(result_commands), QHBoxLayout(chart_commands)
        for toolbar in (actions, charts):
            toolbar.setContentsMargins(0, 0, 0, 0)
        self.trace_button = localize(QPushButton(""), "Postopek")
        self.trace_button.clicked.connect(self.show_trace)
        actions.addWidget(self.trace_button)
        self.interaction_button = localize(QPushButton(), "Diagram N–M")
        self.interaction_button.setIcon(workspace_icon("interaction"))
        self.interaction_button.clicked.connect(self.show_interaction)
        charts.addWidget(self.interaction_button)
        self.span_charts_button = localize(QPushButton(""), "Diagrami razpona")
        self.span_charts_button.clicked.connect(self.show_span_charts)
        charts.addWidget(self.span_charts_button)
        self.stress_chart_button = localize(QPushButton(""), "Diagram napetosti")
        self.stress_chart_button.clicked.connect(self.show_section_stress)
        charts.addWidget(self.stress_chart_button)
        self.copy_button = localize(QPushButton(""), "Kopiraj")
        localize(self.copy_button, "Kopiraj povzetek in rezultate kontrole", "setToolTip")
        self.copy_button.clicked.connect(self.copy_result)
        actions.addWidget(self.copy_button)
        result_layout.addWidget(AdaptiveRow(result_commands, chart_commands))

        self.details = QLabel()
        self.details.setTextFormat(Qt.PlainText)
        self.details.setWordWrap(True)
        result_layout.addWidget(self.details)
        self.results = QTableWidget(0, 5)
        self.results.setObjectName("calculationResults")
        localize(self.results, lambda: [tr(label) for label in ("Kontrola", "Zahteva", "Meja", "Izk.", "Status")],
                 "setHorizontalHeaderLabels")
        localize(self.results.horizontalHeaderItem(3), "Izkoriščenost", "setToolTip")
        self.results.setWordWrap(True)
        self.results.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.results.setSelectionMode(QAbstractItemView.SingleSelection)
        self.results.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.results.clicked.connect(lambda index: self.open_check_context(index.row()))
        self.results.activated.connect(lambda index: self.open_check_context(index.row()))
        self.results.setContextMenuPolicy(Qt.CustomContextMenu)
        self.results.customContextMenuRequested.connect(self.show_result_menu)
        bind_shortcut(self.results, "Ctrl+C", self.copy_result)
        self.results.setAlternatingRowColors(True)
        self.results.verticalHeader().hide()
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.results.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.result_columns = ContentColumns(self.results, self.results.horizontalHeader(),
                                            wrapped_columns={0: 160}, rows_changed=self.resize_result_rows)
        self.result_columns.compact_changed.connect(self._display_result_rows)
        result_layout.addWidget(self.results)
        result_layout.addStretch()

        self.visualization = (
            ElementVisualization(definition, edit_parameter=self.edit_from_drawing)
            if ElementVisualization.supports(definition.meta.id) else None
        )

        basis_page = QWidget()
        basis_layout = QVBoxLayout(basis_page)
        basis_layout.setContentsMargins(14, 12, 14, 12)
        for text in (definition.basis, definition.meta.description, definition.sources, CHECK_SCOPE):
            if text:
                label = localize(QLabel(), text)
                label.setTextFormat(Qt.PlainText)
                label.setWordWrap(True)
                label.setTextInteractionFlags(Qt.TextSelectableByMouse)
                basis_layout.addWidget(label)
        basis_layout.addStretch()
        basis_layout.addWidget(self.report_checkbox)
        basis_scroll = QScrollArea()
        basis_scroll.setWidgetResizable(True)
        basis_scroll.setWidget(basis_page)
        localize_tab(self.sections, basis_scroll, "Podlaga", workspace_icon("paper"))
        self.drawing_workspace = DrawingWorkspace(self.sections, self.visualization, self)
        if self.visualization is not None:
            actions.addWidget(self.drawing_workspace.make_focus_button())
            self.drawing_workspace.content_width = (
                lambda: self.result_columns.minimum_content_width() + 46
                if self.sections.currentWidget() is self.result_page and self.result_columns.rows else 0
            )
        actions.addStretch()
        charts.addStretch()
        self.inspection = CheckInspection(definition, self.drawing_workspace, self.scroll, self.fields)
        layout.addWidget(self.inspection)
        layout.addWidget(self.drawing_workspace, 1)

        for element in task.elements:
            self.elements.addItem(self.element_label(element))
        self.elements.currentIndexChanged.connect(self.load_element)
        self.load_element(self.elements.currentIndex())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        short = event.size().height() < 285
        if short == self.short_header:
            return
        self.short_header = short
        if short:
            self.element_controls.addWidget(self.run_button)
        else:
            self.heading_layout.insertWidget(1, self.run_button, 0, Qt.AlignVCenter)
        self.auto_action.setVisible(short)
        self.command_heading.setVisible(not short)

    def add_field(self, form: QFormLayout, field):
        if field.choices:
            edit = QComboBox()
            edit.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            edit.setMinimumContentsLength(10)
            localize(edit, "Izberite možnost", "setPlaceholderText")
            for choice in field.choices:
                localize_item(edit, choice)
            edit.activated.connect(lambda index, key=field.key: self.edit_input(key, index + 1))
        else:
            edit = QLineEdit()
            edit.setMaxLength(128)
            edit.setAlignment(Qt.AlignRight)
            if field.optional or field.default is None:
                localize(edit, "Neobvezno", "setPlaceholderText")
            def tooltip():
                bounds = tr("Dovoljeni razpon {minimum}–{maximum}", minimum=f"{field.minimum:g}", maximum=f"{field.maximum:g}")
                return f"{bounds} {tr(field.unit)}".rstrip() + tr("\nVnesete lahko tudi izraz, denimo 2 × 15 cm za dolžino.")
            localize(edit, tooltip, "setToolTip")
            edit.textEdited.connect(lambda value, key=field.key: self.edit_input(key, value, self.edit_session))
            edit.editingFinished.connect(self.end_edit_session)
            edit.returnPressed.connect(self.request_calculation)
        edit.setObjectName(field.key)
        self.fields[field.key] = edit
        engineering_row(form, field.label, edit, unit=field.unit, width=240 if field.choices else NUMBER_WIDTH)
        edit.setContextMenuPolicy(Qt.CustomContextMenu)
        edit.customContextMenuRequested.connect(lambda point: self.show_field_menu(edit, field, point))

    def show_field_menu(self, edit, field, point):
        menu = QMenu(edit)
        if isinstance(edit, QLineEdit):
            for label, callback, keys, enabled in (
                ("Razveljavi", self.history.undo, "Ctrl+Z", self.history.canUndo()),
                ("Uveljavi znova", self.history.redo, "Ctrl+Y", self.history.canRedo()),
                ("Izreži", edit.cut, "Ctrl+X", edit.hasSelectedText()),
                ("Kopiraj", edit.copy, "Ctrl+C", edit.hasSelectedText()),
                ("Prilepi", edit.paste, "Ctrl+V", bool(QApplication.clipboard().text())),
                ("Izberi vse", edit.selectAll, "Ctrl+A", bool(edit.text())),
            ):
                menu_command(menu, label, callback, keys=keys, enabled=enabled)
            menu.addSeparator()
            if field.unit and edit.text().strip():
                menu_command(menu, "Kopiraj vrednost z enoto",
                             lambda: QApplication.clipboard().setText(f"{edit.text().strip()} {tr(field.unit)}"))
        default = self.definition.default_element_inputs().get(field.key, "")
        menu_command(menu, "Ponastavi na privzeto vrednost", lambda: self.edit_input(field.key, default))
        menu_command(menu, "Pojasnilo parametra", lambda: QMessageBox.information(
            edit, tr(field.label), edit.toolTip() or ", ".join(tr(choice) for choice in field.choices)))
        menu.exec(edit.mapToGlobal(point))
        menu.deleteLater()

    def element_label(self, element: Element) -> str:
        return f"{element.name} · {tr(current_status(self.definition, element))}"

    def current_element(self) -> Element | None:
        row = self.elements.currentIndex()
        if 0 <= row < len(self.task.elements):
            return self.task.elements[row]
        return None

    @Slot(bool)
    def set_report_inclusion(self, include: bool):
        self.task.include_in_report = include
        self.changed.emit()

    @Slot()
    def add_element(self):
        names = {element.name for element in self.task.elements}
        index = 1
        while f"Element {index}" in names:
            index += 1
        element = Element(
            name=f"Element {index}",
            inputs=self.definition.default_element_inputs(),
        )
        self.append_element(element)

    @Slot()
    def duplicate_element(self):
        element = self.current_element()
        if element is not None:
            self.add_example(f"{element.name} · kopija", element.inputs)

    def add_example(self, title: str, inputs: dict):
        names = {element.name for element in self.task.elements}
        name = title
        number = 2
        while name in names:
            name = f"{title} ({number})"
            number += 1
        self.append_element(Element(name=name, inputs={**self.definition.default_element_inputs(), **inputs}))

    def append_element(self, element: Element):
        self.task.elements.append(element)
        self.elements.addItem(self.element_label(element))
        self.elements.setCurrentIndex(len(self.task.elements) - 1)
        self.sections.setCurrentWidget(self.scroll)
        self.changed.emit()

    @Slot()
    def remove_element(self):
        element = self.current_element()
        if element is None:
            return
        answer = QMessageBox.question(
            self, tr("Odstrani element"), tr(f"Odstranim element {element.name} iz te kontrole?"),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            self.history.clear()
            row = self.elements.currentIndex()
            self.task.elements.pop(row)
            self.elements.removeItem(row)
            self.load_element(self.elements.currentIndex())
            self.changed.emit()

    @Slot(str)
    def rename_element(self, name: str):
        element = self.current_element()
        if element is not None:
            element.name = name.strip() or "Element"
            self.elements.setItemText(self.elements.currentIndex(), self.element_label(element))
            self.refresh_visualization()
            self.changed.emit()

    @Slot(int)
    def load_element(self, _row: int):
        self.inspection.clear()
        self.error_field = None
        self.auto_timer.stop()
        self.end_edit_session()
        element = self.current_element()
        self.form_section.setEnabled(element is not None)
        self.run_button.setEnabled(element is not None)
        self.remove.setEnabled(element is not None)
        self.duplicate.setEnabled(element is not None)
        self.mark_invalid_field(None)
        if element is not None:
            self.name.setText(element.name)
            for key, edit in self.fields.items():
                self.sync_input(element, key, edit)
        self.render_result(element)
        if (not element or not element.results) and self.sections.currentWidget() is self.result_page:
            self.sections.setCurrentWidget(self.scroll)
        self.scroll.verticalScrollBar().setValue(0)

    def end_edit_session(self):
        self.edit_session = object()

    def edit_input(self, key, value, session=None):
        element = self.current_element()
        if element is not None and element.inputs.get(key) != value:
            self.history.push(InputEdit(element, key, value, tr("vnos {field}", field=tr(self.field_specs[key].label)),
                                        self.input_changed, session))

    def edit_from_drawing(self, key: str, raw: str):
        self.edit_input(key, self.parameter_value(key, raw))

    def parameter_value(self, key: str, raw: str):
        field = self.field_specs[key]
        value = field.read({key: raw})
        if key in {"n", "nt"} and value is not None and value != int(value):
            raise FieldInputError(key, f"{field.label} — vnesite celo število.")
        return "" if value is None else format(value, ".14g").replace(".", ",")

    def paste_parameters(self):
        if self.current_element() is None:
            return
        keys = ", ".join(self.field_specs)
        text, accepted = QInputDialog.getMultiLineText(
            self, tr("Prilepi parametre iz Excela"),
            tr("Kopirajte dva stolpca. Prvi naj vsebuje oznako parametra, drugi vrednost.\n"
            f"Oznake za izbrano kontrolo: {keys}"),
            QApplication.clipboard().text()[:12_000],
        )
        if not accepted:
            return
        try:
            self.apply_parameter_table(text)
        except ValueError as exc:
            QMessageBox.warning(self, tr("Prilepi parametre"), tr(str(exc)))

    def apply_parameter_table(self, text: str):
        element = self.current_element()
        if element is None:
            return
        values = {}
        for line, row in enumerate(reader(StringIO(text), delimiter="\t"), 1):
            if not any(cell.strip() for cell in row):
                continue
            if len(row) != 2:
                raise ValueError(tr(f"Vrstica {line} mora imeti dva stolpca."))
            key, raw = (cell.strip() for cell in row)
            if line == 1 and key.casefold() == "parameter" and raw.casefold() in {"vrednost", "value"}:
                continue
            if key not in self.field_specs or key in values:
                raise ValueError(tr(f"Vrstica {line} vsebuje neznano ali ponovljeno oznako »{key}«."))
            values[key] = self.parameter_value(key, raw)
        changes = {key: value for key, value in values.items() if element.inputs.get(key) != value}
        if changes:
            self.history.beginMacro(tr("vnos parametrov iz Excela"))
            for key, value in changes.items():
                self.edit_input(key, value)
            self.history.endMacro()

    def sync_input(self, element, key, edit):
        raw = element.inputs.get(key, "")
        value = str(raw).replace(".", ",") if isinstance(raw, float) else str(raw)
        if isinstance(edit, QComboBox):
            try:
                number = self.field_specs[key].read(element.inputs)
            except FieldInputError:
                number = None
            edit.setCurrentIndex(int(number) - 1 if number is not None else -1)
        elif edit.text() != value:
            edit.setText(value)

    def input_changed(self, element: Element, key: str):
        retire_calculation(element, STALE if element.results or element.status == STALE else NO_RESULT)
        row = next(index for index, item in enumerate(self.task.elements) if item is element)
        self.elements.setItemText(row, self.element_label(element))
        if element is self.current_element():
            self.inspection.clear()
            self.error_field = None
            self.sync_input(element, key, self.fields[key])
            self.mark_invalid_field(None)
            self.render_result(element)
            if self.auto_calc.isChecked():
                self.auto_timer.start()
        self.changed.emit()

    @Slot(bool)
    def toggle_auto_calculation(self, enabled):
        if enabled:
            self.auto_timer.start()
        else:
            self.auto_timer.stop()
            if self.queued_calculation and not self.queued_calculation[1]:
                self.queued_calculation = None

    @Slot()
    def request_calculation(self):
        self.auto_timer.stop()
        self.start_calculation(self.current_element(), True)

    @Slot()
    def request_auto_calculation(self):
        self.start_calculation(self.current_element(), False)

    def start_calculation(self, element, show):
        if element is None:
            return
        if self.active_calculation:
            self.queued_calculation = (element, show)
            return
        snapshot = deepcopy(element)
        worker = CalculationWorker(self.definition, snapshot)
        self.active_calculation = (element, snapshot, element.results, show)
        worker.signals.finished.connect(self.finish_calculation, Qt.QueuedConnection)
        if element is self.current_element():
            self.status.show_value(tr("Izračun poteka …"))
        QThreadPool.globalInstance().start(worker)

    @Slot(object)
    def finish_calculation(self, error):
        element, snapshot, previous_result, show = self.active_calculation
        self.active_calculation = None
        queued = self.queued_calculation
        self.queued_calculation = None
        row = next((index for index, item in enumerate(self.task.elements) if item is element), None)
        if (row is not None and element.results is previous_result and element.inputs == snapshot.inputs
                and element.chosen_reinf == snapshot.chosen_reinf):
            if error:
                retire_calculation(element, INVALID)
            else:
                element.results, element.status, element.calculation = snapshot.results, snapshot.status, snapshot.calculation
            self.elements.setItemText(row, self.element_label(element))
            if element is self.current_element():
                self.error_field = error.key if isinstance(error, FieldInputError) else None
                if show:
                    self.mark_invalid_field(self.fields.get(error.key) if isinstance(error, FieldInputError) else None)
                    if error:
                        self.sections.setCurrentWidget(self.scroll)
                self.render_result(element, str(error) if error else "")
                if show and not error:
                    self.show_results()
            self.changed.emit()
        if queued and any(item is queued[0] for item in self.task.elements):
            self.start_calculation(*queued)

    @Slot()
    def run_calc(self):
        element = self.current_element()
        if element is None:
            return
        self.mark_invalid_field(None)
        self.error_field = None
        try:
            calculate_element(self.definition, element)
        except (ValueError, ArithmeticError, TypeError) as exc:
            retire_calculation(element, INVALID)
            self.elements.setItemText(self.elements.currentIndex(), self.element_label(element))
            self.sections.setCurrentWidget(self.scroll)
            if isinstance(exc, FieldInputError):
                self.error_field = exc.key
                self.mark_invalid_field(self.fields.get(exc.key))
            self.render_result(element, str(exc))
            self.changed.emit()
            return
        self.elements.setItemText(self.elements.currentIndex(), self.element_label(element))
        self.render_result(element)
        self.show_results()
        self.changed.emit()

    def mark_invalid_field(self, control):
        previous = self.invalid_field
        self.invalid_field = control
        for field, invalid in ((previous, False), (control, True)):
            if field is not None:
                field.setProperty("invalidInput", invalid)
                field.style().unpolish(field)
                field.style().polish(field)
        if control is not None:
            self.scroll.ensureWidgetVisible(control)
            control.setFocus(Qt.OtherFocusReason)

    def show_results(self):
        element = visible_element(self.definition, self.current_element())
        if element is not None and element.results:
            self.sections.setCurrentWidget(self.result_page)
            self.result_page.verticalScrollBar().setValue(0)

    def open_governing_context(self):
        if self._result_error:
            self.inspection.show_validation(self.error_field, self._result_error)
            return
        element = visible_element(self.definition, self.current_element())
        if element is not None and (checks := element.results.get("checks")):
            self.inspection.show_check(max(checks, key=lambda row: row["ratio"]), element.results)

    def open_check_context(self, index):
        element = visible_element(self.definition, self.current_element())
        if element is not None and 0 <= index < len(checks := element.results.get("checks", ())):
            self.inspection.show_check(checks[index], element.results)

    def show_result_menu(self, position):
        element = visible_element(self.definition, self.current_element())
        if not element or not element.results:
            return
        menu = QMenu(self.results)
        index = self.results.indexAt(position)
        if index.isValid():
            menu_command(menu, "Pokaži formulo, vnos in skico", lambda: self.open_check_context(index.row()))
        if element.results.get("checks"):
            menu_command(menu, "Pokaži merodajno kontrolo", self.open_governing_context)
        menu_command(menu, "Podrobni računski postopek", self.show_trace)
        menu.addSeparator()
        menu_command(menu, "Kopiraj rezultat", self.copy_result, keys="Ctrl+C")
        menu_command(menu, "Kopiraj računski postopek", self.copy_calculation_trace,
                     enabled=bool(element.results.get("steps")))
        if self.visualization is not None:
            menu_command(menu, "Prikaži skico", self.drawing_workspace.show_drawing)
        if publish := getattr(self, "publish_selection", None):
            menu_command(menu, "Dodaj element v poročilo", lambda: publish(element))
        menu.exec(self.results.viewport().mapToGlobal(position))
        menu.deleteLater()

    def copy_calculation_trace(self):
        element = visible_element(self.definition, self.current_element())
        if element:
            lines = [f"{tr(row['label'])}\t{tr(row['formula'])}\t{display_value(row['value'], row['unit'])}"
                     for row in element.results.get("steps", ())]
            if lines:
                QApplication.clipboard().setText("\n".join(lines))

    @Slot()
    def copy_result(self):
        element = visible_element(self.definition, self.current_element())
        if not element or not element.results:
            return
        text = [f"{tr(self.task.title)} · {element.name}", tr(element.status), tr(element.results.get("details", ""))]
        for row in element.results.get("checks", []):
            value = display_value(row["demand"], row["unit"])
            limit = display_value(row["limit"], row["unit"])
            text.append(f"{tr(row['label'])}: {value} / {limit} ({display_ratio(row['ratio'])})")
        QApplication.clipboard().setText("\n".join(filter(None, text)))
        self.copy_button.setText(tr("Kopirano"))

    @Slot()
    def show_trace(self):
        element = visible_element(self.definition, self.current_element())
        if element is not None and element.results:
            rows = [
                (tr(field.label), tr(field.display_input(element.inputs.get(field.key, ""))))
                for field in self.definition.fields
                if str(element.inputs.get(field.key, "")).strip()
            ]
            show_calculation_trace(
                self, element.name, self.definition.basis, self.definition.sources, rows, element.results,
            )

    def show_previous_result(self):
        if element := self.current_element():
            show_previous_calculation(self, element)

    @Slot()
    def show_interaction(self):
        from PySide6.QtSvgWidgets import QSvgWidget
        from reportlab.graphics.renderSVG import drawToString
        from betoncheck.reporting.interaction_plot import interaction_drawing

        element = visible_element(self.definition, self.current_element())
        interaction = element.results.get("interaction") if element is not None else None
        if not interaction:
            return

        dialog = QDialog(self)
        dialog.setWindowTitle(f"{tr('Interakcijski diagram N–M')} · {element.name}")
        size_dialog(dialog, 780, 550)
        layout = QVBoxLayout(dialog)
        chart = QSvgWidget()
        chart.setMinimumSize(280, 145)
        localize(chart, "Interakcijska ovojnica in vnesena kombinacija N–M", "setAccessibleName")
        chart.load(QByteArray(drawToString(interaction_drawing(interaction, translate=tr)).encode("utf-8")))
        chart.renderer().setAspectRatioMode(Qt.KeepAspectRatio)
        layout.addWidget(chart, 1)
        moment, normal = interaction["load"]
        caption = QLabel(
            f"{tr(element.status)} · N = {display_value(normal, 'kN')} · M = {display_value(moment, 'kNm')}\n"
            + tr(interaction.get("caption", "Ovojnica prikazuje mejni napetosti. Status vključuje tudi kontrolo širine razpoke."))
        )
        caption.setWordWrap(True)
        layout.addWidget(caption)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.button(QDialogButtonBox.Close).setText(tr("Zapri"))
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        dialog.exec()

    def show_span_charts(self):
        if self.visualization is not None:
            self.visualization.show_mode("deflections")
            self.drawing_workspace.show_drawing()

    def show_section_stress(self):
        if self.visualization is not None:
            self.visualization.show_mode("stress")
            self.drawing_workspace.show_drawing()

    def sync_results(self):
        for index, element in enumerate(self.task.elements):
            self.elements.setItemText(index, self.element_label(element))
        self.render_result(self.current_element())

    def retranslate_ui(self):
        for index, element in enumerate(self.task.elements):
            self.elements.setItemText(index, self.element_label(element))
        element = self.current_element()
        self.render_result(element, self._result_error)
        if self.active_calculation and self.active_calculation[0] is element:
            self.status.show_value(tr("Izračun poteka …"))

    def refresh_visualization(self):
        if self.visualization is not None:
            self.visualization.set_element(visible_element(self.definition, self.current_element()))

    def render_result(self, element: Element | None, error: str = ""):
        self._result_error = error
        self.refresh_visualization()
        element = visible_element(self.definition, element)
        result = element.results if element is not None else {}
        checks = result.get("checks", [])
        self.trace_button.setEnabled(bool(checks or result.get("steps")))
        self.copy_button.setEnabled(bool(result))
        self.copy_button.setText(tr("Kopiraj"))
        self.interaction_button.setVisible(bool(result.get("interaction")))
        self.span_charts_button.setVisible(bool(result.get("span_profile")))
        self.stress_chart_button.setVisible(bool(result.get("section_profile")))
        self.trace_button.setToolTip(
            tr("Prikaži vhodne podatke, formule in vmesne vrednosti.")
            if checks or result.get("steps") else tr("Postopek je na voljo po izračunu.")
        )
        status = element.status if element is not None else NO_RESULT
        state = {"USTREZA": "pass", "NE USTREZA": "fail", "IZRAČUNANO": "done"}.get(status, "pending")
        status = tr("Pripravljeno za izračun" if status == NO_RESULT else status)
        if checks:
            worst = max(checks, key=lambda row: row["ratio"])
            utilization = display_ratio(worst["ratio"])
            status += f" · {utilization}"
            self.status.setToolTip(tr("Največja izkoriščenost {ratio}", ratio=utilization))
        else:
            self.status.setToolTip("")
        if error:
            state = "fail"
            status = tr(error)
        self.status.show_value(status if element is not None else tr("Dodajte element za začetek."), linked=bool(checks or error))
        self.status.setProperty("resultState", state)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.details.setText(tr(result.get("details", "")) or tr("Po izračunu se tu prikažejo pogoji in izkoriščenost."))
        self.details.setVisible(True)
        self.results.setRowCount(len(checks))
        rows = []
        for index, row in enumerate(checks):
            values = (
                tr(row["label"]),
                display_value(row["demand"], row["unit"]),
                display_value(row["limit"], row["unit"]),
                display_ratio(row["ratio"]),
                tr("Ustreza") if row["ratio"] <= 1 else tr("Ne ustreza"),
            )
            rows.append(values)
            label = QLabel(values[0])
            label.setTextFormat(Qt.PlainText)
            label.setAttribute(Qt.WA_TransparentForMouseEvents)
            label.setWordWrap(True)
            label.setContentsMargins(8, 3, 8, 3)
            label.setToolTip(values[0])
            self.results.setCellWidget(index, 0, label)
            for column, value in enumerate(values):
                item = QTableWidgetItem(value if column else "")
                item.setData(Qt.AccessibleTextRole, value)
                item.setToolTip(f"{value}\n{tr('Pokaži formulo, vnos in skico')}")
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.results.setItem(index, column, item)
        self.results.setVisible(bool(checks))
        self.result_columns.set_rows(rows)
        self._display_result_rows(self.result_columns.compact)
        self.drawing_workspace.refresh_split()
        self.interaction_button.parentWidget().setVisible(any(not button.isHidden() for button in (
            self.interaction_button, self.span_charts_button, self.stress_chart_button)))

    def _display_result_rows(self, compact):
        names = [self.results.horizontalHeaderItem(i).text() for i in range(1, 5)]
        for index, (title, demand, limit, ratio, status) in enumerate(self.result_columns.rows):
            label = self.results.cellWidget(index, 0)
            if compact:
                demand, limit, ratio = (value.replace(" ", "\u00a0") for value in (demand, limit, ratio))
                label.setText(f"{title}\n{names[0]} {demand}  ·  {names[1]} {limit}\n{ratio}  ·  {status}")
            else:
                label.setText(title)
            self.results.item(index, 0).setData(Qt.AccessibleTextRole, label.text())

    def resize_result_rows(self):
        height = self.results.horizontalHeader().height() + 2 * self.results.frameWidth()
        for index in range(self.results.rowCount()):
            label = self.results.cellWidget(index, 0)
            row_height = max(25, self.results.fontMetrics().height() + 9)
            if label is not None:
                available_width = self.results.columnWidth(0) - 1
                row_height = max(row_height, label.heightForWidth(max(60, available_width)) + 3)
            self.results.setRowHeight(index, row_height)
            height += row_height
        self.results.setFixedHeight(height + 4)



def show_previous_calculation(parent, element):
    snapshot = element.previous_calculation
    result = snapshot.get("results") or {}
    if result:
        calculated_at = (snapshot.get("calculation") or {}).get("calculated_at", "")
        show_calculation_trace(parent, element.name, tr("Zgodovinski rezultat"),
                               tr("Zgodovinski zapis. Za trenutne vhode ponovno izvedite kontrolo."),
                               [(tr("Posodobljeno"), calculated_at)] if calculated_at else [], result)


def show_calculation_trace(parent, element_name: str, basis: str, sources: str, inputs: list, result: dict):
    dialog = QDialog(parent)
    dialog.setWindowTitle(f"{tr('Postopek izračuna')} · {element_name}")
    size_dialog(dialog, 780, 650)
    layout = QVBoxLayout(dialog)
    browser = QTextBrowser()
    browser.setOpenLinks(False)
    browser.anchorClicked.connect(lambda url: browser.scrollToAnchor(url.fragment()))
    layout.addWidget(browser, 1)
    buttons = QDialogButtonBox(QDialogButtonBox.Close)
    buttons.button(QDialogButtonBox.Close).setText(tr("Zapri"))
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)

    body = [
        f"<h2>{escape(element_name)}</h2>",
        f"<p>{escape(tr(basis))}</p>",
        f"<p>{escape(tr(result.get('details', '')))}</p>",
        f"<p><a href='#formule'>{tr('Formule')}</a> · <a href='#vnosi'>{tr('Vhodni podatki')}</a></p>",
        f"<h3><a name='formule'></a>{tr('Formule in vmesne vrednosti')}</h3>",
    ]
    if not result.get("steps"):
        body.append(f"<p>{tr('Za prikaz formul ponovno izračunajte kontrolo.')}</p>")
    for index, entry in enumerate(result.get("steps", []), 1):
        label = f"{index}. {tr(entry['label'])}"
        value = display_value(entry["value"], entry["unit"])
        body.append(f"<p><b>{escape(label)} · {escape(value)}</b><br>{escape(tr(entry['formula']))}</p>")
    body.append(f"<h3><a name='vnosi'></a>{tr('Vhodni podatki')}</h3><table cellpadding='4'>")
    for label, value in inputs:
        body.append(f"<tr><td>{escape(label)}</td><td><b>{escape(str(value))}</b></td></tr>")
    body.append("</table>")
    if sources:
        body.append(f"<h3>{tr('Podlaga in preglednice')}</h3><p>{escape(tr(sources))}</p>")
    browser.setHtml("".join(body))
    dialog.exec()
