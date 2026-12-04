from __future__ import annotations

from html import escape

from PySide6.QtCore import QByteArray, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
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

from betoncheck.core.calculation import calculate_element
from betoncheck.core.models import Element, TaskInstance
from betoncheck.gui.drawing_workspace import DrawingWorkspace
from betoncheck.gui.element_visualization import ElementVisualization
from betoncheck.gui.workspace_icons import workspace_icon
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

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        command_bar = QWidget()
        command_bar.setObjectName("calculationCommandBar")
        command_layout = QVBoxLayout(command_bar)
        command_layout.setContentsMargins(10, 7, 10, 7)
        command_layout.setSpacing(5)
        heading = QHBoxLayout()
        self.title_label = QLabel(task.title)
        self.title_label.setObjectName("pageTitle")
        self.title_label.setTextFormat(Qt.PlainText)
        self.title_label.setWordWrap(True)
        heading.addWidget(self.title_label, 1)
        self.run_button = QPushButton("Izračunaj")
        self.run_button.setObjectName("primaryButton")
        self.run_button.clicked.connect(self.run_calc)
        self.run_button.setToolTip("Izračunaj kontrolo (Ctrl+Enter)")
        heading.addWidget(self.run_button, 0, Qt.AlignVCenter)
        command_layout.addLayout(heading)
        for key in ("Ctrl+Return", "Ctrl+Enter"):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setContext(Qt.WidgetWithChildrenShortcut)
            shortcut.activated.connect(self.run_calc)

        controls = QHBoxLayout()
        controls.setSpacing(6)
        element_title = QLabel("Element")
        controls.addWidget(element_title)
        self.elements = QComboBox()
        self.elements.setAccessibleName("Izbrani element")
        self.elements.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.elements.setMinimumContentsLength(12)
        controls.addWidget(self.elements, 1)
        element_title.setBuddy(self.elements)

        add = QPushButton("Nov")
        add.setIcon(workspace_icon("add"))
        add.setToolTip("Nov element")
        add.clicked.connect(self.add_element)
        controls.addWidget(add)
        options = QPushButton("Možnosti")
        options.setToolTip("Možnosti izbranega elementa")
        menu = QMenu(options)
        self.duplicate = menu.addAction("Podvoji vhodne podatke", self.duplicate_element)
        if definition.examples:
            examples = menu.addMenu("Referenčni primeri")
            for name, inputs in definition.examples:
                examples.addAction(name, lambda checked=False, label=name, data=inputs: self.add_example(label, data))
        self.remove = menu.addAction("Odstrani element …", self.remove_element)
        options.setMenu(menu)
        controls.addWidget(options)

        self.status = QLabel()
        self.status.setObjectName("calculationStatus")
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        self.status.setMaximumWidth(360)
        controls.addWidget(self.status, 1)
        command_layout.addLayout(controls)
        layout.addWidget(command_bar)

        self.report_checkbox = QCheckBox("Vključi v poročilo PDF")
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
        self.sections.addTab(self.scroll, "Vhodni podatki")

        self.form_section = QWidget()
        forms_layout = QVBoxLayout(self.form_section)
        forms_layout.setContentsMargins(0, 0, 0, 0)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(5)
        self.name = QLineEdit()
        self.name.setMaxLength(100)
        self.name.textEdited.connect(self.rename_element)
        form.addRow("Oznaka elementa", self.name)
        forms_layout.addLayout(form)
        self.fields: dict[str, QLineEdit | QComboBox] = {}
        self.invalid_field = None
        grouped: dict[str, list] = {}
        for field in definition.fields:
            group = next((title for title, keys in FIELD_GROUPS if field.key in keys), "Računske nastavitve in meje")
            grouped.setdefault(group, []).append(field)
        order = [title for title, _ in FIELD_GROUPS] + ["Računske nastavitve in meje"]
        for title in order:
            if title not in grouped:
                continue
            group_heading = QLabel(title)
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
        self.sections.addTab(self.result_page, "Rezultat")
        actions = QHBoxLayout()
        self.trace_button = QPushButton("Postopek")
        self.trace_button.clicked.connect(self.show_trace)
        actions.addWidget(self.trace_button)
        self.interaction_button = QPushButton("Diagram N–M")
        self.interaction_button.clicked.connect(self.show_interaction)
        actions.addWidget(self.interaction_button)
        self.span_charts_button = QPushButton("Diagrami razpona")
        self.span_charts_button.clicked.connect(self.show_span_charts)
        actions.addWidget(self.span_charts_button)
        self.copy_button = QPushButton("Kopiraj")
        self.copy_button.setToolTip("Kopiraj povzetek in rezultate kontrole")
        self.copy_button.clicked.connect(self.copy_result)
        actions.addWidget(self.copy_button)
        actions.addStretch()
        result_layout.addLayout(actions)

        self.details = QLabel()
        self.details.setTextFormat(Qt.PlainText)
        self.details.setWordWrap(True)
        result_layout.addWidget(self.details)
        self.results = QTableWidget(0, 5)
        self.results.setObjectName("calculationResults")
        self.results.setHorizontalHeaderLabels(["Kontrola", "Zahteva", "Meja", "Izk.", "Status"])
        self.results.horizontalHeaderItem(3).setToolTip("Izkoriščenost")
        self.results.setWordWrap(True)
        self.results.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.results.setSelectionMode(QAbstractItemView.NoSelection)
        self.results.setAlternatingRowColors(True)
        self.results.verticalHeader().hide()
        self.results.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.results.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.result_layout_timer = QTimer(self)
        self.result_layout_timer.setSingleShot(True)
        self.result_layout_timer.timeout.connect(self.resize_result_rows)
        self.results.horizontalHeader().sectionResized.connect(lambda *_: self.result_layout_timer.start(0))
        result_layout.addWidget(self.results)
        result_layout.addStretch()

        self.visualization = (
            ElementVisualization(definition)
            if ElementVisualization.supports(definition.meta.id) else None
        )

        basis_page = QWidget()
        basis_layout = QVBoxLayout(basis_page)
        basis_layout.setContentsMargins(14, 12, 14, 12)
        for text in (definition.basis, definition.meta.description, definition.sources, CHECK_SCOPE):
            if text:
                label = QLabel(text)
                label.setTextFormat(Qt.PlainText)
                label.setWordWrap(True)
                label.setTextInteractionFlags(Qt.TextSelectableByMouse)
                basis_layout.addWidget(label)
        basis_layout.addStretch()
        basis_layout.addWidget(self.report_checkbox)
        basis_scroll = QScrollArea()
        basis_scroll.setWidgetResizable(True)
        basis_scroll.setWidget(basis_page)
        self.sections.addTab(basis_scroll, "Podlaga")
        self.drawing_workspace = DrawingWorkspace(self.sections, self.visualization, self)
        layout.addWidget(self.drawing_workspace, 1)

        for element in task.elements:
            self.elements.addItem(self.element_label(element))
        self.elements.currentIndexChanged.connect(self.load_element)
        self.load_element(self.elements.currentIndex())

    def add_field(self, form: QFormLayout, field):
        if field.choices:
            edit = QComboBox()
            edit.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            edit.setMinimumContentsLength(10)
            edit.setPlaceholderText("Izberite možnost")
            edit.addItems(field.choices)
            edit.activated.connect(self.invalidate_result)
        else:
            edit = QLineEdit()
            edit.setMaxLength(32)
            edit.setAlignment(Qt.AlignRight)
            if field.optional or field.default is None:
                edit.setPlaceholderText("Neobvezno")
            edit.setToolTip(f"Dovoljeni razpon {field.minimum:g}–{field.maximum:g} {field.unit}".rstrip())
            edit.textEdited.connect(self.invalidate_result)
            edit.returnPressed.connect(self.run_calc)
        edit.setObjectName(field.key)
        self.fields[field.key] = edit
        text = f"{field.label} [{field.unit}]" if field.unit else field.label
        label = QLabel(text)
        label.setTextFormat(Qt.PlainText)
        label.setWordWrap(True)
        label.setFixedWidth(196)
        label.setBuddy(edit)
        form.addRow(label, edit)

    @staticmethod
    def element_label(element: Element) -> str:
        return f"{element.name} · {element.status}"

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
            self, "Odstrani element", f"Odstranim element {element.name} iz te kontrole?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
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
        element = self.current_element()
        self.form_section.setEnabled(element is not None)
        self.run_button.setEnabled(element is not None)
        self.remove.setEnabled(element is not None)
        self.duplicate.setEnabled(element is not None)
        self.mark_invalid_field(None)
        if element is not None:
            self.name.setText(element.name)
            for key, edit in self.fields.items():
                value = str(element.inputs.get(key, "")).replace(".", ",")
                if isinstance(edit, QComboBox):
                    try:
                        index = int(float(value.replace(",", "."))) - 1
                    except (ValueError, OverflowError):
                        index = -1
                    edit.setCurrentIndex(index if 0 <= index < edit.count() else -1)
                else:
                    edit.setText(value)
        self.render_result(element)
        if (not element or not element.results) and self.sections.currentWidget() is self.result_page:
            self.sections.setCurrentWidget(self.scroll)
        self.scroll.verticalScrollBar().setValue(0)

    @Slot(str)
    @Slot(int)
    def invalidate_result(self, _value):
        element = self.current_element()
        if element is None:
            return
        element.inputs = {
            key: (edit.currentIndex() + 1 if edit.currentIndex() >= 0 else "")
            if isinstance(edit, QComboBox) else edit.text()
            for key, edit in self.fields.items()
        }
        element.results = {}
        element.status = NO_RESULT
        self.elements.setItemText(self.elements.currentIndex(), self.element_label(element))
        self.mark_invalid_field(None)
        self.render_result(element)
        self.changed.emit()

    @Slot()
    def run_calc(self):
        element = self.current_element()
        if element is None:
            return
        self.mark_invalid_field(None)
        try:
            calculate_element(self.definition, element)
        except ValueError as exc:
            element.results = {}
            element.status = NO_RESULT
            self.elements.setItemText(self.elements.currentIndex(), self.element_label(element))
            self.sections.setCurrentWidget(self.scroll)
            if isinstance(exc, FieldInputError):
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
        element = self.current_element()
        if element is not None and element.results:
            self.sections.setCurrentWidget(self.result_page)
            self.result_page.verticalScrollBar().setValue(0)

    @Slot()
    def copy_result(self):
        element = self.current_element()
        if not element or not element.results:
            return
        text = [f"{self.task.title} · {element.name}", element.status, element.results.get("details", "")]
        for row in element.results.get("checks", []):
            value = display_value(row["demand"], row["unit"])
            limit = display_value(row["limit"], row["unit"])
            text.append(f"{row['label']}: {value} / {limit} ({display_ratio(row['ratio'])})")
        QApplication.clipboard().setText("\n".join(filter(None, text)))
        self.copy_button.setText("Kopirano")

    @Slot()
    def show_trace(self):
        element = self.current_element()
        if element is not None:
            rows = [
                (field.label, field.display_input(element.inputs.get(field.key, "")))
                for field in self.definition.fields
                if str(element.inputs.get(field.key, "")).strip()
            ]
            show_calculation_trace(
                self, element.name, self.definition.basis, self.definition.sources, rows, element.results,
            )

    @Slot()
    def show_interaction(self):
        from PySide6.QtSvgWidgets import QSvgWidget
        from reportlab.graphics.renderSVG import drawToString
        from betoncheck.reporting.interaction_plot import interaction_drawing

        element = self.current_element()
        interaction = element.results.get("interaction") if element is not None else None
        if not interaction:
            return

        dialog = QDialog(self)
        dialog.setWindowTitle(f"Interakcijski diagram N–M · {element.name}")
        dialog.resize(780, 550)
        layout = QVBoxLayout(dialog)
        chart = QSvgWidget()
        chart.setMinimumSize(440, 280)
        chart.setAccessibleName("Interakcijska ovojnica in vnesena kombinacija N–M")
        chart.load(QByteArray(drawToString(interaction_drawing(interaction)).encode("utf-8")))
        chart.renderer().setAspectRatioMode(Qt.KeepAspectRatio)
        layout.addWidget(chart, 1)
        moment, normal = interaction["load"]
        caption = QLabel(
            f"{element.status} · N = {display_value(normal, 'kN')} · M = {display_value(moment, 'kNm')}\n"
            + interaction.get("caption", "Ovojnica prikazuje mejni napetosti. Status vključuje tudi kontrolo širine razpoke.")
        )
        caption.setWordWrap(True)
        layout.addWidget(caption)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.button(QDialogButtonBox.Close).setText("Zapri")
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        dialog.exec()

    def show_span_charts(self):
        if self.visualization is not None:
            self.visualization.show_mode("deflections")
            self.drawing_workspace.show_drawing()

    def sync_results(self):
        for index, element in enumerate(self.task.elements):
            self.elements.setItemText(index, self.element_label(element))
        self.render_result(self.current_element())

    def refresh_visualization(self):
        if self.visualization is not None:
            self.visualization.set_element(self.current_element())

    def render_result(self, element: Element | None, error: str = ""):
        self.refresh_visualization()
        result = element.results if element is not None else {}
        checks = result.get("checks", [])
        self.trace_button.setEnabled(bool(checks or result.get("steps")))
        self.copy_button.setEnabled(bool(result))
        self.copy_button.setText("Kopiraj")
        self.interaction_button.setVisible(bool(result.get("interaction")))
        self.span_charts_button.setVisible(bool(result.get("span_profile")))
        self.trace_button.setToolTip(
            "Prikaži vhodne podatke, formule in vmesne vrednosti."
            if checks or result.get("steps") else "Postopek je na voljo po izračunu."
        )
        status = self.definition.summarize_status(result)
        state = {"USTREZA": "pass", "NE USTREZA": "fail", "IZRAČUNANO": "done"}.get(status, "pending")
        if state == "pending":
            status = "Pripravljeno za izračun"
        if checks:
            worst = max(checks, key=lambda row: row["ratio"])
            status += f" · Največja izkoriščenost {display_ratio(worst['ratio'])}"
        if error:
            state = "fail"
            status = error
        self.status.setText(status if element is not None else "Dodajte element za začetek.")
        self.status.setProperty("resultState", state)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.details.setText(result.get("details", "") or "Po izračunu se tu prikažejo pogoji in izkoriščenost.")
        self.details.setVisible(True)
        self.results.setRowCount(len(checks))
        for index, row in enumerate(checks):
            values = (
                row["label"],
                display_value(row["demand"], row["unit"]),
                display_value(row["limit"], row["unit"]),
                display_ratio(row["ratio"]),
                "Ustreza" if row["ratio"] <= 1 else "Ne ustreza",
            )
            label = QLabel(values[0])
            label.setTextFormat(Qt.PlainText)
            label.setWordWrap(True)
            label.setContentsMargins(8, 3, 8, 3)
            label.setToolTip(values[0])
            self.results.setCellWidget(index, 0, label)
            for column, value in enumerate(values[1:], 1):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.results.setItem(index, column, item)
        self.results.setVisible(bool(checks))
        self.result_layout_timer.start(0)

    def resize_result_rows(self):
        self.results.resizeRowsToContents()
        height = self.results.horizontalHeader().height() + 2 * self.results.frameWidth()
        for index in range(self.results.rowCount()):
            label = self.results.cellWidget(index, 0)
            row_height = self.results.rowHeight(index)
            if label is not None:
                available_width = self.results.columnWidth(0) - 1
                row_height = max(row_height, label.heightForWidth(available_width) + 2)
            self.results.setRowHeight(index, row_height)
            height += row_height
        self.results.setFixedHeight(height + 4)



def show_calculation_trace(parent, element_name: str, basis: str, sources: str, inputs: list, result: dict):
    dialog = QDialog(parent)
    dialog.setWindowTitle(f"Postopek izračuna · {element_name}")
    dialog.resize(780, 650)
    layout = QVBoxLayout(dialog)
    browser = QTextBrowser()
    browser.setOpenLinks(False)
    browser.anchorClicked.connect(lambda url: browser.scrollToAnchor(url.fragment()))
    layout.addWidget(browser, 1)
    buttons = QDialogButtonBox(QDialogButtonBox.Close)
    buttons.button(QDialogButtonBox.Close).setText("Zapri")
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)

    body = [
        f"<h2>{escape(element_name)}</h2>",
        f"<p>{escape(basis)}</p>",
        f"<p>{escape(result.get('details', ''))}</p>",
        "<p><a href='#formule'>Formule</a> · <a href='#vnosi'>Vhodni podatki</a></p>",
        "<h3><a name='formule'></a>Formule in vmesne vrednosti</h3>",
    ]
    if not result.get("steps"):
        body.append("<p>Za prikaz formul ponovno izračunajte kontrolo.</p>")
    for index, entry in enumerate(result.get("steps", []), 1):
        label = f"{index}. {entry['label']}"
        value = display_value(entry["value"], entry["unit"])
        body.append(f"<p><b>{escape(label)} · {escape(value)}</b><br>{escape(entry['formula'])}</p>")
    body.append("<h3><a name='vnosi'></a>Vhodni podatki</h3><table cellpadding='4'>")
    for label, value in inputs:
        body.append(f"<tr><td>{escape(label)}</td><td><b>{escape(str(value))}</b></td></tr>")
    body.append("</table>")
    if sources:
        body.append(f"<h3>Podlaga in preglednice</h3><p>{escape(sources)}</p>")
    browser.setHtml("".join(body))
    dialog.exec()
