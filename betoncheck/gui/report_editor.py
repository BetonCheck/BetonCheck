"""Project report composition and preview using the PDF exporter."""

from copy import deepcopy
import logging
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from PySide6.QtCore import QBuffer, QIODevice, QObject, QPointF, QRunnable, QSignalBlocker, QThreadPool, Qt, QTimer, Signal, Slot
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QMenu, QPlainTextEdit, QPushButton, QScrollArea, QSpinBox,
    QSplitter, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)
from shiboken6 import isValid

from betoncheck.gui.ui_language import localize, localize_item
from betoncheck.gui.commands import menu_command
from betoncheck.gui.form_layout import configure_form
from betoncheck.gui.table_layout import WrappedTreeLabels
from betoncheck.gui.window_layout import AdaptiveRow, size_dialog
from betoncheck.core.calculation import current_status
from betoncheck.localization import LANGUAGES, language_code, tr
from betoncheck.reporting.pdf_report import build_project_report_pdf
from betoncheck.reporting.report_selection import REPORT_LEVELS, prepare_report, report_level
from betoncheck.gui.styling import UI_METRICS
from betoncheck.tasks.registry import all_tasks


class PreviewSignals(QObject):
    finished = Signal(int, object, object)


class PreviewWorker(QRunnable):
    def __init__(self, revision, report):
        super().__init__()
        self.revision = revision
        self.report = report
        self.signals = PreviewSignals()

    def run(self):
        data = None
        try:
            with TemporaryDirectory(prefix="betoncheck-preview-") as directory:
                path = Path(directory) / "Predogled.pdf"
                build_project_report_pdf(path, self.report, include_sketches=self.report["report_sketches"])
                data = path.read_bytes()
        except Exception:
            logging.getLogger(__name__).exception("Report preview failed")
        try:
            self.signals.finished.emit(self.revision, self.report, data)
        except RuntimeError:
            # Qt can destroy the signal source when exiting during an optional preview.
            if isValid(self.signals):
                raise


class ExportSignals(QObject):
    finished = Signal(object, object)


class ExportWorker(QRunnable):
    def __init__(self, path, report):
        super().__init__()
        self.path = path
        self.report = report
        self.signals = ExportSignals()

    def run(self):
        error = None
        try:
            build_project_report_pdf(self.path, self.report, include_sketches=self.report["report_sketches"],
                                     replace_existing=False)
        except Exception as exc:
            error = exc
        self.signals.finished.emit(self.path, error)


class ChapterTree(QTreeWidget):
    reordered = Signal()

    def dropEvent(self, event):
        target = self.itemAt(event.position().toPoint())
        if target is not None and (target.parent() is not None
                                   or self.dropIndicatorPosition() == QAbstractItemView.OnItem):
            event.ignore()
            return
        super().dropEvent(event)
        if event.isAccepted():
            self.reordered.emit()


class ReportEditor(QWidget):
    changed = Signal()
    export_requested = Signal()
    pane_widths_changed = Signal(int, int)

    def __init__(self, project, project_directory, defaults, *, set_inclusion=None, pane_widths=(235, 190)):
        super().__init__()
        self.project = project
        self.project_directory = project_directory
        self.defaults = defaults
        self.set_inclusion = set_inclusion or self._set_inclusion
        self.pane_widths = pane_widths
        self.compact = None
        self.wide_visibility = [True, True]
        self.rendered_report = None
        self._preview_revision = 0
        self._preview_active = False
        self._preview_queued = False
        self._preview_notice = ""
        self.document = QPdfDocument(self)
        self.buffer = QBuffer(self)
        self.timer = QTimer(self)
        self.timer.setInterval(320)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.render_preview)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        navigation, commands = QWidget(), QWidget()
        bar, command_bar = QHBoxLayout(navigation), QHBoxLayout(commands)
        bar.setContentsMargins(0, 0, 0, 0)
        command_bar.setContentsMargins(0, 0, 0, 0)
        bar.addWidget(localize(QLabel(""), "Stran"))
        self.page = QSpinBox()
        self.page.setMaximumWidth(76)
        localize(self.page, "Številka strani", "setAccessibleName")
        self.page.valueChanged.connect(self.navigate)
        bar.addWidget(self.page)
        self.page_count = QLabel()
        bar.addWidget(self.page_count)
        self.zoom = QComboBox()
        self.zoom_changed_by_user = False
        localize(self.zoom, "Povečava poročila", "setAccessibleName")
        for label, value in (("Širina strani", 0), ("Cela stran", -1), ("100 %", 1.0), ("150 %", 1.5)):
            localize_item(self.zoom, label, value)
        self.zoom.activated.connect(self.select_zoom)
        bar.addWidget(self.zoom)
        bar.addStretch()
        self.pane_buttons = []
        for index, title in enumerate(("Poglavja", "Nastavitve")):
            button = localize(QToolButton(), title)
            button.setCheckable(True)
            button.setChecked(True)
            button.toggled.connect(lambda visible, index=index: self.toggle_pane(index, visible))
            self.pane_buttons.append(button)
            command_bar.addWidget(button)
        self.export = localize(QPushButton(""), "Izvozi PDF")
        self.export.setObjectName("primaryButton")
        self.export.setEnabled(False)
        self.export.clicked.connect(self.export_requested)
        command_bar.addWidget(self.export)
        toolbar = AdaptiveRow(navigation, commands)
        toolbar.box.setStretch(0, 1)
        layout.addWidget(toolbar)

        self.panes = QSplitter(Qt.Horizontal)
        self.panes.setHandleWidth(UI_METRICS["pane_gap"])
        self.panes.setChildrenCollapsible(False)
        layout.addWidget(self.panes, 1)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 8, 0)
        self.tree = ChapterTree()
        WrappedTreeLabels(self.tree)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        localize(self.tree, "Poglavja in elementi", "setHeaderLabel")
        self.tree.setDragDropMode(QAbstractItemView.InternalMove)
        self.tree.setDefaultDropAction(Qt.MoveAction)
        self.tree.reordered.connect(self.store_order)
        self.tree.itemChanged.connect(self.change_inclusion)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.show_chapter_menu)
        self.tree.currentItemChanged.connect(self.sync_chapter_level)
        left_layout.addWidget(self.tree, 1)
        ordering = QHBoxLayout()
        for arrow, label, direction in (("↑", "Premakni gor", -1), ("↓", "Premakni dol", 1)):
            button = QPushButton(arrow)
            localize(button, label, "setAccessibleName")
            localize(button, label, "setToolTip")
            button.clicked.connect(lambda checked=False, delta=direction: self.move_chapter(delta))
            ordering.addWidget(button)
        left_layout.addLayout(ordering)
        self.panes.addWidget(left)

        self.preview = QPdfView()
        localize(self.preview, "Predogled strani A4", "setAccessibleName")
        self.preview.setDocument(self.document)
        self.preview.setPageMode(QPdfView.PageMode.MultiPage)
        self.preview.pageNavigator().currentPageChanged.connect(self.sync_page)
        self.set_zoom(0)
        self.panes.addWidget(self.preview)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(8, 0, 0, 0)
        right_layout.addWidget(localize(QLabel(""), "Obseg poročila"))
        self.level = QComboBox()
        localize(self.level, "Podrobnost poročila", "setAccessibleName")
        self.sketches = localize(QCheckBox(""), "Vključi skice elementov")
        self.interaction_diagrams = localize(QCheckBox(), "Vključi diagrame N–M")
        localize(self.interaction_diagrams, "Diagrami N–M v standardnih in podrobnih poglavjih", "setToolTip")
        right_layout.addWidget(self.level)
        right_layout.addWidget(self.sketches)
        right_layout.addWidget(self.interaction_diagrams)
        language_label = localize(QLabel(""), "Jezik poročila")
        self.language = QComboBox()
        language_label.setBuddy(self.language)
        for key, label in LANGUAGES:
            self.language.addItem(label, key)
        self.language.currentIndexChanged.connect(lambda _: self.store_setting("language", self.language.currentData()))
        right_layout.addWidget(language_label)
        right_layout.addWidget(self.language)
        right_layout.addSpacing(15)
        right_layout.addWidget(localize(QLabel(""), "Izbrano poglavje"))
        self.chapter_level = QComboBox()
        localize(self.chapter_level, "Podrobnost izbranega poglavja", "setAccessibleName")
        localize_item(self.chapter_level, "Po nastavitvi poročila", "")
        right_layout.addWidget(self.chapter_level)
        for key, label in REPORT_LEVELS:
            localize_item(self.level, label, key)
            localize_item(self.chapter_level, label, key)
        self.level.currentIndexChanged.connect(lambda _: self.store_setting("level", self.level.currentData()))
        self.sketches.toggled.connect(lambda checked: self.store_setting("sketches", checked))
        self.interaction_diagrams.toggled.connect(lambda checked: self.store_setting("interaction_diagrams", checked))
        self.chapter_level.currentIndexChanged.connect(self.store_chapter_level)
        self.report_details = localize(QPushButton(), "Logotip in opombe …")
        self.report_details.setObjectName("secondaryButton")
        self.report_details.clicked.connect(self.edit_report_details)
        right_layout.addWidget(self.report_details, alignment=Qt.AlignLeft)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        right_layout.addWidget(self.status)
        right_layout.addStretch()
        settings = QScrollArea()
        settings.setFrameShape(QScrollArea.NoFrame)
        settings.setWidgetResizable(True)
        settings.setWidget(right)
        min_settings = right.minimumSizeHint().width() + settings.verticalScrollBar().sizeHint().width()
        settings.setMinimumWidth(min_settings)
        self.preview.setMinimumWidth(178)
        left.setMinimumWidth(165)
        self.panes.addWidget(settings)
        self.pane_widgets = [left, settings]
        self.panes.setStretchFactor(1, 1)
        self.panes.splitterMoved.connect(self.remember_pane_widths)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = event.size().width() < 720
        if compact != self.compact:
            self.compact = compact
            for index in range(2):
                self.set_pane_visible(index, not compact and self.wide_visibility[index])
            self.size_panes()
        if not self.zoom_changed_by_user:
            value = -1 if event.size().height() < 320 else 0
            index = self.zoom.findData(value)
            if self.zoom.currentIndex() != index:
                self.zoom.setCurrentIndex(index)
                self.set_zoom(value)

    def set_pane_visible(self, index, visible):
        with QSignalBlocker(self.pane_buttons[index]):
            self.pane_buttons[index].setChecked(visible)
        self.pane_widgets[index].setVisible(visible)

    def toggle_pane(self, index, visible):
        if not self.compact:
            self.wide_visibility[index] = visible
        elif visible:
            self.set_pane_visible(1 - index, False)
        self.set_pane_visible(index, visible)
        self.size_panes()

    def size_panes(self):
        left, right = (max(width, pane.minimumWidth()) if button.isChecked() else 0
                       for width, pane, button in zip(self.pane_widths, self.pane_widgets, self.pane_buttons))
        area = self.panes.width()
        self.panes.setSizes([left, max(180, area - left - right), right])

    def remember_pane_widths(self, *_):
        left, _, right = self.panes.sizes()
        self.pane_widths = (left or self.pane_widths[0], right or self.pane_widths[1])
        self.pane_widths_changed.emit(*self.pane_widths)

    @property
    def config(self):
        return self.project.report_configuration

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def retranslate_ui(self):
        tasks = {task.id: task for task in self.project.tasks}
        definitions = all_tasks()
        with QSignalBlocker(self.tree):
            for index in range(self.tree.topLevelItemCount()):
                chapter = self.tree.topLevelItem(index)
                task_id, _ = chapter.data(0, Qt.UserRole)
                task = tasks.get(task_id)
                if task is None:
                    continue
                chapter.setText(0, tr(task.title))
                chapter.setToolTip(0, chapter.text(0))
                elements = {element.id: element for element in task.elements}
                for row in range(chapter.childCount()):
                    child = chapter.child(row)
                    _, element_id = child.data(0, Qt.UserRole)
                    if element := elements.get(element_id):
                        child.setText(0, self.element_title(definitions.get(task.definition_id), element))
                        child.setToolTip(0, child.text(0))
        if self._preview_notice:
            self.status.setText(tr(self._preview_notice))
        elif self.rendered_report is not None:
            self.show_omissions(self.rendered_report)

    def refresh(self):
        standard_sketches, detailed = self.defaults()
        level = report_level(self.config.get("level"), "detailed" if detailed else "standard")
        sketches = self.config.get("sketches", standard_sketches)
        with (QSignalBlocker(self.level), QSignalBlocker(self.sketches), QSignalBlocker(self.language),
              QSignalBlocker(self.interaction_diagrams)):
            self.level.setCurrentIndex(self.level.findData(level))
            self.sketches.setChecked(sketches)
            self.interaction_diagrams.setChecked(self.config.get("interaction_diagrams", True))
            self.language.setCurrentIndex(self.language.findData(language_code(self.config.get("language"))))
        tasks = {task.id: task for task in self.project.tasks}
        definitions = all_tasks()
        order = dict.fromkeys([*self.config.get("order", []), *tasks])
        chapters = self.config.get("chapters", {})
        current = self.tree.currentItem()
        selected = current.data(0, Qt.UserRole) if current else None
        expanded = {item.data(0, Qt.UserRole)[0] for index in range(self.tree.topLevelItemCount())
                    if (item := self.tree.topLevelItem(index)).isExpanded()}
        scroll = self.tree.verticalScrollBar()
        position = scroll.value()
        with QSignalBlocker(self.tree):
            self.tree.clear()
            for task_id in order:
                if task_id not in tasks:
                    continue
                task = tasks[task_id]
                options = chapters.get(task.id, {})
                parent = self.add_item(self.tree, tr(task.title), (task.id, None), task.include_in_report)
                parent.setExpanded(task.id in expanded)
                excluded = options.get("excluded_elements", [])
                for element in task.elements:
                    title = self.element_title(definitions.get(task.definition_id), element)
                    child = self.add_item(parent, title, (task.id, element.id), element.id not in excluded)
                    child.setFlags(child.flags() & ~Qt.ItemIsDragEnabled)
                    if child.data(0, Qt.UserRole) == selected:
                        self.tree.setCurrentItem(child)
                        parent.setExpanded(True)
                if parent.data(0, Qt.UserRole) == selected:
                    self.tree.setCurrentItem(parent)
            if self.tree.currentItem() is None and self.tree.topLevelItemCount():
                self.tree.setCurrentItem(self.tree.topLevelItem(0))
            self.tree.doItemsLayout()
            scroll.setValue(position)
        self.sync_chapter_level()
        self.schedule_preview()

    @staticmethod
    def element_title(definition, element):
        return f"{element.name} · {tr(current_status(definition, element))}"

    @staticmethod
    def add_item(parent, title, ids, checked):
        item = QTreeWidgetItem(parent, [title])
        item.setData(0, Qt.UserRole, ids)
        item.setToolTip(0, title)
        item.setFlags(item.flags() & ~Qt.ItemIsDropEnabled)
        item.setCheckState(0, Qt.Checked if checked else Qt.Unchecked)
        return item

    def chapter_options(self, task_id):
        return self.config.setdefault("chapters", {}).setdefault(task_id, {})

    @staticmethod
    def _set_inclusion(task, checked):
        task.include_in_report = checked

    def change_inclusion(self, item, _column):
        task_id, element_id = item.data(0, Qt.UserRole)
        checked = item.checkState(0) == Qt.Checked
        if element_id is None:
            task = next(item for item in self.project.tasks if item.id == task_id)
            self.set_inclusion(task, checked)
        else:
            options = self.chapter_options(task_id)
            excluded = set(options.get("excluded_elements", []))
            excluded.discard(element_id) if checked else excluded.add(element_id)
            options["excluded_elements"] = sorted(excluded)
        self.apply_configuration()

    def move_chapter(self, direction):
        item = self.tree.currentItem()
        if item is None:
            return
        item = item.parent() or item
        row = self.tree.indexOfTopLevelItem(item)
        if 0 <= row + direction < self.tree.topLevelItemCount():
            self.tree.insertTopLevelItem(row + direction, self.tree.takeTopLevelItem(row))
            self.tree.setCurrentItem(item)
            self.store_order()

    def show_chapter_menu(self, point):
        item = self.tree.itemAt(point)
        if item is None:
            return
        self.tree.setCurrentItem(item)
        task_id, element_id = item.data(0, Qt.UserRole)
        checked = item.checkState(0) == Qt.Checked
        menu = QMenu(self.tree)
        menu_command(menu, "Izključi iz poročila" if checked else "Vključi v poročilo PDF",
                     lambda: item.setCheckState(0, Qt.Unchecked if checked else Qt.Checked))
        if element_id is None:
            row = self.tree.indexOfTopLevelItem(item)
            menu_command(menu, "Premakni gor", lambda: self.move_chapter(-1), enabled=row > 0)
            menu_command(menu, "Premakni dol", lambda: self.move_chapter(1), enabled=row + 1 < self.tree.topLevelItemCount())
            menu.addSeparator()
            levels = localize(menu.addMenu(""), "Stopnja podrobnosti", "setTitle")
            for value, label in (("", "Po nastavitvi poročila"), *REPORT_LEVELS):
                menu_command(levels, label, lambda level=value: self.set_chapter_level(task_id, level))
            options = self.config.get("chapters", {}).get(task_id, {})
            sketches = localize(menu.addMenu(""), "Skice poglavja", "setTitle")
            for value, label in ((None, "Po nastavitvi poročila"), (True, "Vključi skice"), (False, "Izključi skice")):
                action = menu_command(sketches, label, lambda setting=value: self.set_chapter_sketches(task_id, setting))
                action.setCheckable(True)
                action.setChecked(options.get("sketches") is value)
            page_break = options.get("page_break_before", False)
            menu_command(menu, "Odstrani prelom strani" if page_break else "Prelom strani pred poglavjem",
                         lambda: self.set_chapter_page_break(task_id, not page_break))
        menu.exec(self.tree.viewport().mapToGlobal(point))
        menu.deleteLater()

    def set_chapter_level(self, task_id, level):
        self.chapter_options(task_id)["level"] = level
        self.sync_chapter_level()
        self.apply_configuration()

    def set_chapter_page_break(self, task_id, enabled):
        options = self.chapter_options(task_id)
        if enabled:
            options["page_break_before"] = True
        else:
            options.pop("page_break_before", None)
        self.apply_configuration()

    def set_chapter_sketches(self, task_id, enabled):
        options = self.chapter_options(task_id)
        if enabled is None:
            options.pop("sketches", None)
        else:
            options["sketches"] = enabled
        self.apply_configuration()

    def store_order(self):
        self.config["order"] = [self.tree.topLevelItem(row).data(0, Qt.UserRole)[0]
                                for row in range(self.tree.topLevelItemCount())]
        self.apply_configuration()

    def sync_chapter_level(self, *_):
        item = self.tree.currentItem()
        self.chapter_level.setEnabled(item is not None)
        options = self.config.get("chapters", {}).get(item.data(0, Qt.UserRole)[0], {}) if item else {}
        with QSignalBlocker(self.chapter_level):
            level = report_level(options.get("level"), "")
            self.chapter_level.setCurrentIndex(self.chapter_level.findData(level))

    def store_chapter_level(self):
        if item := self.tree.currentItem():
            self.set_chapter_level(item.data(0, Qt.UserRole)[0], self.chapter_level.currentData())

    def store_setting(self, key, value):
        self.config[key] = value
        self.apply_configuration()

    def apply_configuration(self):
        self.changed.emit()
        self.schedule_preview()

    def edit_report_details(self):
        dialog = QDialog(self)
        localize(dialog, "Logotip in opombe", "setWindowTitle")
        size_dialog(dialog, 540, 380)
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        configure_form(form)
        logo_row = QWidget()
        row = QHBoxLayout(logo_row)
        row.setContentsMargins(0, 0, 0, 0)
        logo = QLineEdit(self.project.company_logo_path)
        localize(logo, "Logotip podjetja", "setAccessibleName")
        row.addWidget(logo, 1)
        browse = localize(QPushButton(), "Izberi …")
        row.addWidget(browse)

        def choose_logo():
            path = self.project_directory() / logo.text().strip()
            start = path.parent if logo.text().strip() else path
            picked, _ = QFileDialog.getOpenFileName(
                dialog, tr("Izberi logotip podjetja"), str(start),
                tr("Slike (*.png *.jpg *.jpeg *.bmp *.svg *.webp);;Vse datoteke (*.*)"),
            )
            if picked:
                logo.setText(picked)

        browse.clicked.connect(choose_logo)
        form.addRow(tr("Logotip podjetja"), logo_row)
        notes = QPlainTextEdit(self.project.report_notes)
        localize(notes, "Opombe v PDF-ju", "setAccessibleName")
        form.addRow(tr("Opombe v PDF-ju"), notes)
        existing_text = [block for block in self.project.report_blocks if isinstance(block, str)]
        additional = QPlainTextEdit("\n\n".join(existing_text))
        localize(additional, "Dodatni odstavki", "setAccessibleName")
        localize(additional, "Odstavke ločite s prazno vrstico.", "setPlaceholderText")
        form.addRow(tr("Dodatni odstavki"), additional)
        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        localize(buttons.button(QDialogButtonBox.Ok), "Uporabi")
        localize(buttons.button(QDialogButtonBox.Cancel), "Prekliči")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.Accepted:
            metadata = logo.text().strip(), notes.toPlainText().strip()
            blocks = self.project.report_blocks
            entered = additional.toPlainText().strip()
            if entered != "\n\n".join(existing_text).strip():
                blocks = [block for block in blocks if not isinstance(block, str)]
                blocks.extend(block for block in re.split(r"\n\s*\n", entered) if block)
            if metadata != (self.project.company_logo_path, self.project.report_notes) or blocks != self.project.report_blocks:
                self.project.company_logo_path, self.project.report_notes = metadata
                self.project.report_blocks = blocks
                self.apply_configuration()

    def schedule_preview(self):
        self._preview_revision += 1
        self.timer.start()

    @property
    def preview_pending(self):
        return self.timer.isActive() or self._preview_active

    def closeEvent(self, event):
        self.timer.stop()
        self._preview_revision += 1
        self._preview_queued = False
        super().closeEvent(event)

    def set_zoom(self, scale):
        if scale > 0:
            self.preview.setZoomMode(QPdfView.ZoomMode.Custom)
            self.preview.setZoomFactor(scale)
        else:
            self.preview.setZoomMode(QPdfView.ZoomMode.FitToWidth if scale == 0 else QPdfView.ZoomMode.FitInView)

    def select_zoom(self, _):
        self.zoom_changed_by_user = True
        self.set_zoom(self.zoom.currentData())

    def navigate(self, page):
        if page > 0:
            self.preview.pageNavigator().jump(page - 1, QPointF())

    def sync_page(self, index):
        with QSignalBlocker(self.page):
            self.page.setValue(index + 1)

    def render_preview(self):
        self.timer.stop()
        self._preview_revision += 1
        if self._preview_active:
            self._preview_queued = True
            return
        self._preview_queued = False
        sketches, detailed = self.defaults()
        report = prepare_report(self.project.to_dict(), self.project_directory(), sketches=sketches, detailed=detailed)
        if report == self.rendered_report and self.document.status() == QPdfDocument.Status.Ready:
            self._set_preview_notice("")
            self.export.setEnabled(True)
            self.show_omissions(report)
            return
        self.export.setEnabled(False)
        self._preview_active = True
        self._set_preview_notice("Priprava predogleda PDF …")
        worker = PreviewWorker(self._preview_revision, deepcopy(report))
        worker.signals.finished.connect(self._receive_preview, Qt.QueuedConnection)
        QThreadPool.globalInstance().start(worker)

    @Slot(int, object, object)
    def _receive_preview(self, revision, report, data):
        self._preview_active = False
        if revision != self._preview_revision:
            if self._preview_queued and not self.timer.isActive():
                self.render_preview()
            return
        if data is None:
            self._preview_failed()
            return
        previous_page = self.page.value()
        try:
            self.preview.setDocument(None)
            self.document.close()
            self.buffer.close()
            self.buffer.setData(data)
            self.buffer.open(QIODevice.ReadOnly)
            self.document.load(self.buffer)
            if self.document.status() != QPdfDocument.Status.Ready:
                raise ValueError(f"PDF · {self.document.error().name}")
            self.preview.setDocument(self.document)
            self.rendered_report = report
        except Exception:
            logging.getLogger(__name__).exception("Could not display the report preview")
            self.document.close()
            self.page_count.clear()
            self._preview_failed()
            return
        count = self.document.pageCount()
        self.page.setRange(1, count)
        self.page_count.setText(f"/ {count}")
        self.navigate(min(previous_page, count))
        self.export.setEnabled(True)
        self._set_preview_notice("")
        self.show_omissions(report)

    def _set_preview_notice(self, message):
        self._preview_notice = message
        self.status.setText(tr(message))

    def _preview_failed(self):
        self._set_preview_notice("Predogleda PDF ni mogoče pripraviti. Podrobnosti so v diagnostičnem dnevniku.")

    def show_omissions(self, report):
        omitted = report["omitted_elements"]
        failures = report["omitted_failures"]
        status = tr(f"Izpuščeni elementi: {omitted}") if omitted else ""
        if failures:
            status += tr(f" · od tega neustreznih: {failures}")
        if pending := report.get("omitted_pending", 0):
            status += tr(" · brez veljavnega izračuna: {count}", count=pending)
        self.status.setText(status)
