"""Compact project information and an editable, ordered list of authors."""

from pathlib import Path

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
    QToolButton, QVBoxLayout, QWidget,
)

from betoncheck.gui.commands import bind_shortcut
from betoncheck.gui.form_layout import configure_form, engineering_row
from betoncheck.gui.ui_language import localize
from betoncheck.gui.workspace_icons import workspace_icon


class AuthorGrip(QToolButton):
    dragged = Signal(QPoint)

    def __init__(self):
        super().__init__()
        self.press_origin = None
        self.setIcon(workspace_icon("grip"))
        self.setAutoRaise(True)
        self.setCursor(Qt.OpenHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        localize(self, "Spremeni vrstni red avtorja", "setAccessibleName")
        localize(self, "Povlecite za premik avtorja ali uporabite Alt + ↑ / ↓.", "setToolTip")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.press_origin = event.globalPosition().toPoint()
            self.setFocus(Qt.MouseFocusReason)
            self.setCursor(Qt.ClosedHandCursor)
            self.grabMouse()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.press_origin is not None:
            point = event.globalPosition().toPoint()
            if (point - self.press_origin).manhattanLength() >= QApplication.startDragDistance():
                self.dragged.emit(point)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.press_origin is not None:
            self.mouseMoveEvent(event)
            self.press_origin = None
            self.releaseMouse()
            self.setCursor(Qt.OpenHandCursor)
            event.accept()
        else:
            super().mouseReleaseEvent(event)


class AuthorRow(QWidget):
    def __init__(self, name):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self.grip = AuthorGrip()
        row.addWidget(self.grip)
        self.edit = QLineEdit(name)
        localize(self.edit, "Ime in priimek", "setAccessibleName")
        localize(self.edit, "Ime in priimek", "setPlaceholderText")
        row.addWidget(self.edit, 1)
        self.remove = QToolButton()
        self.remove.setIcon(workspace_icon("close"))
        self.remove.setAutoRaise(True)
        self.remove.setCursor(Qt.PointingHandCursor)
        localize(self.remove, "Odstrani avtorja", "setAccessibleName")
        localize(self.remove, "Odstrani avtorja", "setToolTip")
        row.addWidget(self.remove)


class ProjectInfoWidget(QWidget):
    name_edited = Signal(str)
    authors_edited = Signal(list)
    move_requested = Signal()
    open_folder_requested = Signal()

    def __init__(self, project, project_dir: Path, parent=None):
        super().__init__(parent)
        self.setObjectName("contentCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)
        title = localize(QLabel(), "Podatki o projektu")
        title.setObjectName("pageTitle")
        layout.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        document = QWidget()
        sections = QVBoxLayout(document)
        sections.setContentsMargins(0, 0, 10, 0)
        sections.setSpacing(12)
        form = QFormLayout()
        configure_form(form)
        form.setContentsMargins(0, 0, 0, 0)
        self.name_edit = QLineEdit(project.name)
        engineering_row(form, "Naziv projekta", self.name_edit, width=350)
        authors = QWidget()
        self.author_layout = QVBoxLayout(authors)
        self.author_layout.setContentsMargins(0, 0, 0, 0)
        self.author_layout.setSpacing(4)
        self.add_author = QToolButton()
        self.add_author.setIcon(workspace_icon("plus"))
        self.add_author.setObjectName("secondaryButton")
        self.add_author.setCursor(Qt.PointingHandCursor)
        localize(self.add_author, "Dodaj avtorja", "setAccessibleName")
        localize(self.add_author, "Dodaj avtorja", "setToolTip")
        self.add_author.clicked.connect(lambda: self._add_author(focus=True))
        self.author_layout.addWidget(self.add_author, alignment=Qt.AlignLeft)
        form.addRow(localize(QLabel(), "Avtor"), authors)
        authors.setMaximumWidth(360)
        path_row = QWidget()
        path_layout = QHBoxLayout(path_row)
        path_layout.setContentsMargins(0, 0, 0, 0)
        self.path_edit = QLineEdit()
        self.path_edit.setReadOnly(True)
        localize(self.path_edit, "Mapa projekta", "setAccessibleName")
        self.path_edit.textChanged.connect(self.path_edit.setToolTip)
        self.set_project_directory(project_dir)
        path_layout.addWidget(self.path_edit, 1)
        self.browse_folder = localize(QPushButton(), "Premakni …")
        self.browse_folder.setObjectName("secondaryButton")
        self.browse_folder.clicked.connect(self.move_requested)
        path_layout.addWidget(self.browse_folder)
        self.open_folder = localize(QPushButton(), "Odpri")
        self.open_folder.clicked.connect(self.open_folder_requested)
        path_layout.addWidget(self.open_folder)
        self.copy_path = localize(QPushButton(), "Kopiraj")
        self.copy_path.clicked.connect(lambda: QApplication.clipboard().setText(self.path_edit.text()))
        path_layout.addWidget(self.copy_path)
        engineering_row(form, "Mapa projekta", path_row, width=590)
        sections.addLayout(form)
        sections.addStretch()
        scroll.setWidget(document)
        layout.addWidget(scroll, 1)
        self.author_rows = []
        for name in project.authors or [""]:
            self._add_author(name)
        self.name_edit.editingFinished.connect(lambda: self.name_edited.emit(self.name_edit.text().strip()))

    def set_project_directory(self, directory: Path):
        self.path_edit.setText(str(directory))
        self.path_edit.setCursorPosition(0)

    def _add_author(self, name="", *, focus=False):
        row = AuthorRow(name)
        self.author_layout.insertWidget(len(self.author_rows), row)
        self.author_rows.append(row)
        row.edit.textEdited.connect(self._emit_metadata)
        row.grip.dragged.connect(lambda point: self._drag_author(row, point))
        bind_shortcut(row.grip, "Alt+Up", lambda: self._move_author(row, self.author_rows.index(row) - 1))
        bind_shortcut(row.grip, "Alt+Down", lambda: self._move_author(row, self.author_rows.index(row) + 1))
        row.remove.clicked.connect(lambda: self._remove_author(row))
        self._sync_tab_order()
        if focus:
            row.edit.setFocus()

    def _remove_author(self, row):
        index = self.author_rows.index(row)
        self.author_rows.remove(row)
        self.author_layout.removeWidget(row)
        row.hide()
        row.deleteLater()
        self._sync_tab_order()
        if self.author_rows:
            self.author_rows[min(index, len(self.author_rows) - 1)].edit.setFocus()
        else:
            self.add_author.setFocus()
        self._emit_metadata()

    def _drag_author(self, row, point):
        target = sum(other.mapToGlobal(other.rect().center()).y() < point.y()
                     for other in self.author_rows if other is not row)
        self._move_author(row, target)

    def _move_author(self, row, target):
        if 0 <= target < len(self.author_rows) and self.author_rows[target] is not row:
            self.author_rows.remove(row)
            self.author_rows.insert(target, row)
            self.author_layout.removeWidget(row)
            self.author_layout.insertWidget(target, row)
            self._sync_tab_order()
            self._emit_metadata()

    def _sync_tab_order(self):
        controls = [self.name_edit, *(control for row in self.author_rows for control in (row.grip, row.edit, row.remove)),
                    self.add_author, self.path_edit, self.browse_folder, self.open_folder, self.copy_path]
        for first, second in zip(controls, controls[1:]):
            QWidget.setTabOrder(first, second)

    def _emit_metadata(self):
        names = [name for row in self.author_rows if (name := row.edit.text().strip())]
        self.authors_edited.emit(names)
