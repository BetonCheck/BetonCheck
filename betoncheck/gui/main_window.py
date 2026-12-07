from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
import json
from pathlib import Path
import re
import shutil
from typing import Optional
from uuid import uuid4

from PySide6.QtCore import QEvent, QEasingCurve, QPropertyAnimation, QPoint, QPointF, QRect, QSize, Qt, Signal, QTimer
from PySide6.QtGui import QAction, QActionGroup, QCursor, QGuiApplication, QIcon, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenuBar,
    QMessageBox,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QTabBar,
    QTabWidget,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from betoncheck.core.models import (
    Element, Project, ProjectSaveConflict, TaskInstance, load_project_snapshot, project_file_revision, save_project,
    write_json_atomically,
)
from betoncheck.gui.batch_calculation import BatchCalculationDialog
from betoncheck.gui.concrete_check_widget import ConcreteCheckWidget
from betoncheck.gui.diagnostics_dialog import DiagnosticsDialog
from betoncheck.gui.export_file import choose_export_path, export_label
from betoncheck.gui.results_overview import ResultsOverview, search_text
from betoncheck.gui.shear_slab_widget import ShearSlabWidget
from betoncheck.gui.styling import THEME_STYLES, UI_METRICS
from betoncheck.gui.workspace_icons import brand_icon, workspace_icon
from betoncheck.reporting.pdf_report import build_project_report_pdf
from betoncheck.reporting.report_selection import prepare_report
from betoncheck.tasks.concrete_checks import ConcreteCheck
from betoncheck.tasks.registry import all_tasks
from betoncheck.versioning import APP_VERSION
from betoncheck.core.update_storage import appdata_dir


class TitleBarControlButton(QToolButton):
    def __init__(self, kind: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._kind = kind
        self._restore_mode = False
        self.setText("")
        self.setAutoRaise(False)
        self.setCursor(Qt.ArrowCursor)
        self.setFocusPolicy(Qt.NoFocus)

    def set_restore_mode(self, restore_mode: bool):
        if self._restore_mode == restore_mode:
            return
        self._restore_mode = restore_mode
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, False)
        p.setRenderHint(QPainter.TextAntialiasing, False)
        pen = QPen(self.palette().buttonText().color())
        pen.setWidth(1)
        pen.setCosmetic(True)
        p.setPen(pen)

        r = self.rect().adjusted(0, 0, -1, -1)
        cx = r.center().x()
        cy = r.center().y()
        size = max(8, min(r.width(), r.height()) // 3)
        half = size // 2

        if self._kind == "min":
            y = cy + 3
            p.drawLine(cx - half, y, cx + half, y)
            return

        if self._kind == "max":
            if self._restore_mode:
                x1 = cx - half + 1
                y1 = cy - half + 2
                p.drawRect(x1, y1, size - 2, size - 2)
                p.drawLine(x1 + 3, y1 - 2, x1 + size, y1 - 2)
                p.drawLine(x1 + size, y1 - 2, x1 + size, y1 + size - 5)
            else:
                p.drawRect(cx - half, cy - half, size, size)
            return

        if self._kind == "close":
            close_pen = QPen(pen)
            close_pen.setWidthF(1.3)
            close_pen.setCosmetic(True)
            close_pen.setCapStyle(Qt.RoundCap)
            close_pen.setJoinStyle(Qt.RoundJoin)
            p.setRenderHint(QPainter.Antialiasing, True)
            p.setPen(close_pen)
            arm = float(half) - 0.5
            p.drawLine(QPointF(cx - arm, cy - arm), QPointF(cx + arm, cy + arm))
            p.drawLine(QPointF(cx - arm, cy + arm), QPointF(cx + arm, cy - arm))


class CustomTitleBar(QWidget):
    def __init__(self, window: QMainWindow, title: str):
        super().__init__(window)
        self._window = window
        self.setObjectName("customTitleBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(30)
        self._drag_offset: Optional[QPoint] = None
        self._last_windowed_size = QSize(1260, 760)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 0, 0, 0)
        layout.setSpacing(6)

        self._icon_label = QLabel(self)
        self._icon_label.setObjectName("customTitleIcon")
        self._icon_label.setFixedSize(16, 16)
        layout.addWidget(self._icon_label, 0, Qt.AlignVCenter)

        self._title_label = QLabel(title, self)
        self._title_label.setObjectName("customTitleLabel")
        layout.addWidget(self._title_label, 1)

        self._right_host = QWidget(self)
        self._right_host.setObjectName("customTitleRightHost")
        self._right_layout = QHBoxLayout(self._right_host)
        self._right_layout.setContentsMargins(0, 0, 0, 0)
        self._right_layout.setSpacing(0)

        self._min_btn = TitleBarControlButton("min", self)
        self._min_btn.setObjectName("titleBarControl")
        self._min_btn.setFixedSize(46, 30)
        self._min_btn.clicked.connect(self._window.showMinimized)
        self._right_layout.addWidget(self._min_btn)

        self._max_btn = TitleBarControlButton("max", self)
        self._max_btn.setObjectName("titleBarControl")
        self._max_btn.setFixedSize(46, 30)
        self._max_btn.clicked.connect(self._toggle_max_restore)
        self._right_layout.addWidget(self._max_btn)

        self._close_btn = TitleBarControlButton("close", self)
        self._close_btn.setObjectName("titleBarClose")
        self._close_btn.setFixedSize(46, 30)
        self._close_btn.clicked.connect(self._window.close)
        self._right_layout.addWidget(self._close_btn)

        layout.addWidget(self._right_host, 0)

        self._window.installEventFilter(self)
        self._sync_title()
        self._sync_icon()
        self._sync_max_button()

    def add_right_widget(self, widget: QWidget):
        self._right_layout.insertWidget(0, widget)

    def eventFilter(self, obj, event):
        if obj is self._window:
            if event.type() == QEvent.WindowTitleChange:
                self._sync_title()
            elif event.type() == QEvent.WindowIconChange:
                self._sync_icon()
            elif event.type() == QEvent.WindowStateChange:
                self._sync_max_button()
            elif event.type() == QEvent.Resize:
                if not self._window.isMaximized() and not self._window.isMinimized():
                    self._last_windowed_size = self._window.size()
        return super().eventFilter(obj, event)

    def _sync_title(self):
        self._title_label.setText(self._window.windowTitle())

    def _sync_icon(self):
        icon = self._window.windowIcon()
        if icon.isNull():
            self._icon_label.clear()
            return
        self._icon_label.setPixmap(icon.pixmap(16, 16))

    def _sync_max_button(self):
        self._max_btn.set_restore_mode(self._window.isMaximized())

    def _toggle_max_restore(self):
        if self._window.isMaximized():
            self._window.showNormal()
            if self._last_windowed_size.isValid():
                self._window.resize(self._last_windowed_size)
        else:
            if not self._window.isMinimized():
                self._last_windowed_size = self._window.size()
            self._window.showMaximized()
        self._sync_max_button()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._toggle_max_restore()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            clicked = self.childAt(event.pos())
            if isinstance(clicked, QToolButton):
                super().mousePressEvent(event)
                return
            if self._window.isMaximized():
                global_pos = event.globalPosition().toPoint()
                rel_x = event.position().x() / max(1, self.width())
                y_in_bar = max(0, min(int(event.position().y()), self.height() - 1))

                self._window.showNormal()
                if self._last_windowed_size.isValid():
                    self._window.resize(self._last_windowed_size)

                w = self._window.frameGeometry().width()
                new_x = global_pos.x() - int(w * rel_x)
                new_y = global_pos.y() - y_in_bar
                self._window.move(new_x, new_y)
                self._drag_offset = QPoint(int(w * rel_x), y_in_bar)
                event.accept()
                return
            wh = self._window.windowHandle()
            if wh is not None and hasattr(wh, "startSystemMove"):
                wh.startSystemMove()
                event.accept()
                return
            self._drag_offset = event.globalPosition().toPoint() - self._window.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and (event.buttons() & Qt.LeftButton):
            self._window.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        super().mouseReleaseEvent(event)


@dataclass
class ProjectUi:
    tree: QTreeWidget
    task_tabs: QTabWidget
    title: QLabel
    save_state: QLabel


@dataclass
class WorkspaceProject:
    project_dir: Path
    project: Project
    ui: ProjectUi
    task_tab_by_id: dict[str, int] = field(default_factory=dict)
    fixed_tab_by_id: dict[str, int] = field(default_factory=dict)
    saved_data: dict = field(default_factory=dict)
    disk_revision: str | None = None

    @property
    def dirty(self) -> bool:
        return self.project.to_dict() != self.saved_data


class ProjectInfoWidget(QWidget):
    save_requested = Signal(str, dict)
    metadata_edited = Signal(dict)

    def __init__(self, project: Project, project_dir: Path, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("contentCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        title = QLabel("Podatki o projektu")
        title.setObjectName("pageTitle")
        layout.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        document = QWidget()
        form = QFormLayout(document)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setContentsMargins(0, 0, 10, 0)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(9)

        self.name_edit = QLineEdit(project.name)
        self.reference_edit = QLineEdit(project.reference)
        self.revision_edit = QLineEdit(project.revision)
        self.client_edit = QLineEdit(project.client)
        self.author_edit = QLineEdit(project.author)
        self.logo_edit = QLineEdit(project.company_logo_path)
        self.path_edit = QLineEdit(str(project_dir))
        for label, edit in (
            ("Naziv", self.name_edit), ("Oznaka projekta", self.reference_edit), ("Revizija", self.revision_edit),
            ("Naročnik", self.client_edit), ("Pripravil", self.author_edit),
        ):
            form.addRow(label, edit)

        self.reference_edit.setMaxLength(120)
        self.reference_edit.setPlaceholderText("npr. AB-2026-014")
        self.revision_edit.setMaxLength(60)
        self.revision_edit.setPlaceholderText("npr. R01")
        form.addRow("Logotip podjetja", self._browse_row(self.logo_edit, self._browse_logo_path))

        self.notes_edit = QPlainTextEdit(project.report_notes)
        self.notes_edit.setPlaceholderText("npr. Obseg računa ali spremembe v tej reviziji")
        self.notes_edit.setMinimumHeight(78)
        self.notes_edit.setMaximumHeight(120)
        form.addRow("Opombe v PDF-ju", self.notes_edit)
        form.addRow("Mapa projekta", self._browse_row(self.path_edit, self._browse_project_path))

        self.metadata_edits = {
            "name": self.name_edit, "reference": self.reference_edit, "revision": self.revision_edit,
            "client": self.client_edit, "author": self.author_edit, "company_logo_path": self.logo_edit,
        }
        for edit in self.metadata_edits.values():
            edit.textEdited.connect(self._emit_metadata)
        self.notes_edit.textChanged.connect(self._emit_metadata)
        scroll.setWidget(document)
        layout.addWidget(scroll, 1)

        hint = QLabel("Podatki se vključijo v PDF. Spremembo mape potrdite z gumbom Uporabi.")
        hint.setObjectName("mutedLabel")
        hint.setWordWrap(True)
        actions = QHBoxLayout()
        actions.addWidget(hint, 1)
        self.save_btn = QPushButton("Uporabi")
        self.save_btn.setObjectName("primaryButton")
        self.save_btn.clicked.connect(self._emit_save)
        actions.addWidget(self.save_btn)
        layout.addLayout(actions)

    def _browse_row(self, edit: QLineEdit, browse) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        button = QPushButton("Izberi …")
        button.setObjectName("secondaryButton")
        button.clicked.connect(browse)
        layout.addWidget(edit, 1)
        layout.addWidget(button)
        return row

    def _browse_project_path(self):
        base = self.path_edit.text().strip() or str(Path.home())
        current = Path(base)
        selected = QFileDialog.getExistingDirectory(self, "Izberi novo nadrejeno mapo", str(current.parent))
        if selected:
            self.path_edit.setText(str(Path(selected) / current.name))

    def _browse_logo_path(self):
        base = str(Path(self.logo_edit.text().strip()).parent) if self.logo_edit.text().strip() else str(Path.home())
        selected, _ = QFileDialog.getOpenFileName(
            self, "Izberi logotip podjetja", base,
            "Slike (*.png *.jpg *.jpeg *.bmp *.svg *.webp);;Vse datoteke (*.*)",
        )
        if selected:
            self.logo_edit.setText(selected)
            self._emit_metadata()

    def metadata(self) -> dict[str, str]:
        return {key: edit.text().strip() for key, edit in self.metadata_edits.items()} | {
            "report_notes": self.notes_edit.toPlainText().strip(),
        }

    def _emit_metadata(self):
        self.metadata_edited.emit(self.metadata())

    def _emit_save(self):
        self.save_requested.emit(self.path_edit.text().strip(), self.metadata())


class DetachableTabBar(QTabBar):
    detach_requested = Signal(int, QPoint, QPoint)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._drag_start_pos = None
        self._drag_index = -1

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            if self.count() <= 1:
                self._drag_start_pos = None
                self._drag_index = -1
                super().mousePressEvent(event)
                return
            self._drag_start_pos = event.pos()
            self._drag_index = self.tabAt(event.pos())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton and self._drag_index >= 0 and self._drag_start_pos is not None:
            moved = (event.pos() - self._drag_start_pos).manhattanLength()
            outside_vertical = event.pos().y() < -24 or event.pos().y() > self.height() + 24
            if moved >= 14 and outside_vertical:
                idx = self._drag_index
                tab_rect = self.tabRect(idx)
                grab_offset = event.pos() - tab_rect.topLeft()
                global_pos = event.globalPosition().toPoint()
                self._drag_index = -1
                self._drag_start_pos = None
                self.detach_requested.emit(idx, global_pos, grab_offset)
                return
            # Keep tab drag constrained to existing bar width.
            # This blocks drifting into empty left/right space.
            if event.pos().x() < 0 or event.pos().x() > self.width():
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_start_pos = None
        self._drag_index = -1
        super().mouseReleaseEvent(event)


class DetachedWorkspaceWindow(QMainWindow):
    dock_requested = Signal(QWidget, str)
    close_requested = Signal(QWidget, str)

    def __init__(self, content: QWidget, title: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowFlag(Qt.FramelessWindowHint, True)
        self.setWindowFlag(Qt.Window, True)
        self._tab_title = title
        self._dock_in_progress = False
        self.confirm_close = None
        self.setWindowTitle(f"BetonCheck - {title}")
        self.resize(1220, 760)
        self._content = content

        self._title_bar = CustomTitleBar(self, self.windowTitle())
        self.setMenuWidget(self._title_bar)

        host = QWidget()
        host_layout = QVBoxLayout(host)
        host_layout.setContentsMargins(8, 8, 8, 8)
        host_layout.setSpacing(6)
        host_layout.addWidget(self._content, 1)
        self.setCentralWidget(host)

        self._dock_btn = QToolButton(self._title_bar)
        self._dock_btn.setObjectName("dockBackButton")
        self._dock_btn.setAutoRaise(True)
        self._dock_btn.setFixedSize(22, 22)
        self._dock_btn.setToolTip("Vrni v glavno okno")
        self._dock_btn.clicked.connect(self.request_dock)
        self._title_bar.add_right_widget(self._dock_btn)
        parent_theme = getattr(parent, "current_theme", "light")
        self.apply_theme_icons(parent_theme)

    def apply_theme_icons(self, theme: str):
        assets_dir = Path(__file__).resolve().parent / "assets"
        icon_name = "dock_back_light.svg" if theme == "dark" else "dock_back.svg"
        self._dock_btn.setIcon(QIcon(str(assets_dir / icon_name)))

    def _take_content(self) -> Optional[QWidget]:
        if self._content is None:
            return None
        c = self._content
        self._content = None
        c.setParent(None)
        return c

    def request_dock(self):
        content = self._take_content()
        if content is None:
            return
        self._dock_in_progress = True
        self.dock_requested.emit(content, self._tab_title)
        self.close()

    def closeEvent(self, event):
        if not self._dock_in_progress and self.confirm_close is not None and not self.confirm_close():
            event.ignore()
            return
        content = self._take_content()
        if content is not None:
            if self._dock_in_progress:
                self.dock_requested.emit(content, self._tab_title)
            else:
                self.close_requested.emit(content, self._tab_title)
        event.accept()

    def moveEvent(self, event):
        super().moveEvent(event)
        parent = self.parent()
        if parent is None or not hasattr(parent, "is_point_over_workspace_tabbar"):
            return
        if self._dock_in_progress:
            return
        if parent.is_point_over_workspace_tabbar(QCursor.pos()):
            self.request_dock()

class NewProjectDialog(QDialog):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle("Nov projekt")
        self.resize(560, 170)

        root = QVBoxLayout(self)
        form = QFormLayout()

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("npr. Poslovna stavba")
        form.addRow("Naziv projekta", self.name_edit)

        path_row = QHBoxLayout()
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("Izberi ali vnesi nadrejeno mapo")
        browse_btn = QPushButton("Izberi …")
        browse_btn.clicked.connect(self.browse_path)
        path_row.addWidget(self.path_edit, 1)
        path_row.addWidget(browse_btn, 0)
        form.addRow("Nadrejena mapa", path_row)

        root.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Ustvari projekt")
        buttons.button(QDialogButtonBox.Cancel).setText("Prekliči")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def browse_path(self):
        d = QFileDialog.getExistingDirectory(self, "Izberi nadrejeno mapo")
        if d:
            self.path_edit.setText(d)

    def get_values(self) -> tuple[str, str]:
        return self.name_edit.text().strip(), self.path_edit.text().strip()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowFlag(Qt.FramelessWindowHint, True)
        self.setWindowFlag(Qt.Window, True)
        self.setWindowTitle("BetonCheck")
        self.setWindowIcon(brand_icon())
        self._maximize_on_first_show = True
        self._startup_monitor_applied = False
        self.startup_monitor_id = "primary"
        self._monitor_action_group: Optional[QActionGroup] = None
        self.default_project_root: Optional[Path] = None
        self.current_theme = "light"
        self.include_report_sketches = True
        self.detailed_pdf_report = False
        self.recent_projects: list[Path] = []
        self._closing_application = False
        self._load_ui_settings()

        self.title_bar = CustomTitleBar(self, self.windowTitle())
        self.app_menu_bar = QMenuBar(self)
        self.app_menu_bar.setObjectName("appMenuBar")
        self._top_menu_container = QWidget(self)
        self._top_menu_container.setObjectName("topMenuContainer")
        top_layout = QVBoxLayout(self._top_menu_container)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(0)
        top_layout.addWidget(self.title_bar)
        top_layout.addWidget(self.app_menu_bar)
        self.setMenuWidget(self._top_menu_container)

        self.workspace_projects: dict[QWidget, WorkspaceProject] = {}
        self.workspace_tabs = QTabWidget()
        self.workspace_tabs.setObjectName("workspaceTabs")
        workspace_bar = DetachableTabBar(self.workspace_tabs)
        workspace_bar.detach_requested.connect(self.on_workspace_tab_detach_requested)
        self.workspace_tabs.setTabBar(workspace_bar)
        self.workspace_tabs.setTabsClosable(True)
        self.workspace_tabs.tabBar().setExpanding(False)
        self.workspace_tabs.tabBar().setElideMode(Qt.ElideRight)
        self.workspace_tabs.setMovable(True)
        self.workspace_tabs.tabCloseRequested.connect(self.on_workspace_tab_close)
        self.workspace_tabs.tabBarDoubleClicked.connect(self.on_workspace_tab_double_click)
        self.new_project_pane_btn = QPushButton("+")
        self.new_project_pane_btn.setObjectName("panePlusButton")
        self.new_project_pane_btn.setCursor(Qt.PointingHandCursor)
        self.new_project_pane_btn.setToolTip("Nov projekt")
        self.new_project_pane_btn.setFixedSize(28, 28)
        self.new_project_pane_btn.clicked.connect(self.on_new_project_plus_clicked)
        self.dock_all_btn = QToolButton(self.app_menu_bar)
        self.dock_all_btn.setObjectName("dockAllButton")
        self.dock_all_btn.setAutoRaise(True)
        self.dock_all_btn.setIcon(QIcon(str(Path(__file__).resolve().parent / "assets" / "dock_all.svg")))
        self.dock_all_btn.setFixedSize(22, 22)
        self.dock_all_btn.setToolTip("Vrni vse projekte v glavno okno")
        self.dock_all_btn.setCursor(Qt.PointingHandCursor)
        self.dock_all_btn.setVisible(False)
        self.dock_all_btn.clicked.connect(self.dock_all_tabs)
        self.app_menu_bar.setCornerWidget(self.dock_all_btn, Qt.TopRightCorner)
        self._tab_rename_editor: Optional[QLineEdit] = None
        self._tab_rename_index: int = -1
        self._tab_rename_old_name: str = ""
        self.new_project_pane_btn.setParent(self.workspace_tabs)
        self.workspace_tabs.tabBar().installEventFilter(self)
        self.workspace_tabs.tabBar().tabMoved.connect(lambda *_: self._position_tabbar_buttons())
        self.setCentralWidget(self.workspace_tabs)

        self.start_tab = self._build_start_tab()
        self.workspace_tabs.addTab(self.start_tab, "Začetek")
        self.refresh_recent_list()

        self.detached_workspace_tabs: dict[QWidget, DetachedWorkspaceWindow] = {}

        self._make_actions()
        self._apply_modern_theme()
        self._position_tabbar_buttons()
        QTimer.singleShot(0, self._position_tabbar_buttons)
        self._update_dock_all_visibility()
        self._update_workspace_tab_mobility()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._startup_monitor_applied:
            self._startup_monitor_applied = True
            self._apply_startup_monitor()
        if self._maximize_on_first_show:
            self._maximize_on_first_show = False
            QTimer.singleShot(0, self.showMaximized)
        self._position_tabbar_buttons()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._position_tabbar_buttons()

    def _apply_modern_theme(self):
        assets_dir = Path(__file__).resolve().parent / "assets"
        close_icon_name = "close_tab_light.svg" if self.current_theme == "dark" else "close_tab.svg"
        close_icon_path = (assets_dir / close_icon_name).as_posix()
        dock_all_name = "dock_all_light.svg" if self.current_theme == "dark" else "dock_all.svg"
        self.dock_all_btn.setIcon(QIcon(str(assets_dir / dock_all_name)))
        for detached in self.detached_workspace_tabs.values():
            detached.apply_theme_icons(self.current_theme)
        app = QApplication.instance()
        if app is None:
            return
        if app.style().objectName().lower() != "fusion":
            app.setStyle("Fusion")
        app.setProperty("betonTheme", self.current_theme)
        style = self._build_theme_stylesheet(self.current_theme)
        app.setStyleSheet(style.replace("__CLOSE_ICON__", close_icon_path))

    def _build_theme_stylesheet(self, theme: str) -> str:
        return THEME_STYLES.get(theme, THEME_STYLES["light"])

    def set_theme(self, theme: str):
        if theme not in ("light", "dark"):
            return
        if self.current_theme == theme:
            return
        self.current_theme = theme
        self._apply_modern_theme()
        self._save_ui_settings()
        if hasattr(self, "theme_light_action") and hasattr(self, "theme_dark_action"):
            self.theme_light_action.setChecked(theme == "light")
            self.theme_dark_action.setChecked(theme == "dark")

    def on_new_project_plus_clicked(self):
        base = self.new_project_pane_btn.geometry()
        shrink_w = max(2, int(base.width() * 0.08))
        shrink_h = max(2, int(base.height() * 0.08))
        small = QRect(
            base.x() + shrink_w // 2,
            base.y() + shrink_h // 2,
            base.width() - shrink_w,
            base.height() - shrink_h,
        )
        self._plus_anim = QPropertyAnimation(self.new_project_pane_btn, b"geometry", self)
        self._plus_anim.setDuration(120)
        self._plus_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._plus_anim.setKeyValueAt(0.0, base)
        self._plus_anim.setKeyValueAt(0.45, small)
        self._plus_anim.setKeyValueAt(1.0, base)
        self._plus_anim.finished.connect(self.new_project)
        self._plus_anim.start()

    def eventFilter(self, obj, event):
        if obj is self._tab_rename_editor and event.type() == QEvent.KeyPress and event.key() == Qt.Key_Escape:
            self._cancel_workspace_tab_rename()
            return True
        if obj is self.workspace_tabs.tabBar() and event.type() in (
            QEvent.Resize,
            QEvent.Show,
            QEvent.LayoutRequest,
        ):
            self._position_tabbar_buttons()
        return super().eventFilter(obj, event)

    def _begin_workspace_tab_inline_rename(self, index: int):
        if index < 0:
            return
        widget = self.workspace_tabs.widget(index)
        if widget is None or widget is self.start_tab:
            return
        ws = self._workspace_for_tab(widget)
        if not ws:
            return

        self._end_workspace_tab_rename_editor()

        bar = self.workspace_tabs.tabBar()
        rect = bar.tabRect(index).adjusted(6, 2, -22, -2)
        editor = QLineEdit(ws.project.name, bar)
        editor.setObjectName("inlineTabRename")
        editor.setGeometry(rect)
        editor.selectAll()
        editor.installEventFilter(self)
        editor.editingFinished.connect(self._commit_workspace_tab_rename)
        editor.show()
        editor.setFocus(Qt.MouseFocusReason)

        self._tab_rename_editor = editor
        self._tab_rename_index = index
        self._tab_rename_old_name = ws.project.name

    def _end_workspace_tab_rename_editor(self):
        if self._tab_rename_editor is not None:
            self._tab_rename_editor.removeEventFilter(self)
            self._tab_rename_editor.deleteLater()
        self._tab_rename_editor = None
        self._tab_rename_index = -1
        self._tab_rename_old_name = ""

    def _cancel_workspace_tab_rename(self):
        self._end_workspace_tab_rename_editor()

    def _commit_workspace_tab_rename(self):
        editor = self._tab_rename_editor
        idx = self._tab_rename_index
        old_name = self._tab_rename_old_name
        if editor is None or idx < 0:
            self._end_workspace_tab_rename_editor()
            return

        new_name = (editor.text() or "").strip()
        self._end_workspace_tab_rename_editor()

        if not new_name:
            return

        widget = self.workspace_tabs.widget(idx)
        ws = self._workspace_for_tab(widget)
        if not ws:
            return
        if new_name == old_name:
            return

        ws.project.name = new_name
        profile = self._project_profile(ws)
        if profile is not None:
            profile.name_edit.setText(new_name)
        self._refresh_workspace_status(ws)

    def _position_tabbar_buttons(self):
        bar = self.workspace_tabs.tabBar()
        if bar is None:
            return

        last_tab_index = self.workspace_tabs.count() - 1
        if last_tab_index >= 0:
            last_rect = bar.tabRect(last_tab_index)
            x = bar.x() + last_rect.right() + 6
        else:
            x = bar.x() + 8
        max_x = max(bar.x() + 8, self.workspace_tabs.width() - (self.new_project_pane_btn.width() + 8))
        x = min(x, max_x)

        y = bar.y() + max(0, (bar.height() - self.new_project_pane_btn.height()) // 2)
        self.new_project_pane_btn.move(x, y)
        self.new_project_pane_btn.raise_()

    def _update_dock_all_visibility(self):
        self.dock_all_btn.setVisible(bool(self.detached_workspace_tabs))

    def _update_workspace_tab_mobility(self):
        movable_count = self.workspace_tabs.count()
        self.workspace_tabs.setMovable(movable_count > 1)

    def _update_task_tab_mobility(self, ws: Optional[WorkspaceProject]):
        if not ws:
            return
        # Keep drag disabled until there is more than one visible tab.
        ws.ui.task_tabs.setMovable(ws.ui.task_tabs.count() > 1)

    def _workspace_for_tab(self, tab_widget: QWidget | None) -> Optional[WorkspaceProject]:
        if tab_widget is None:
            return None
        return self.workspace_projects.get(tab_widget)

    def _current_workspace(self) -> Optional[WorkspaceProject]:
        idx = self.workspace_tabs.currentIndex()
        if idx < 0:
            return None
        return self._workspace_for_tab(self.workspace_tabs.widget(idx))

    def _workspace_for_tree(self, tree: QTreeWidget) -> Optional[WorkspaceProject]:
        for ws in self.workspace_projects.values():
            if ws.ui.tree is tree:
                return ws
        return None

    def _workspace_for_task_tabs(self, task_tabs: QTabWidget) -> Optional[WorkspaceProject]:
        for ws in self.workspace_projects.values():
            if ws.ui.task_tabs is task_tabs:
                return ws
        return None

    def is_point_over_workspace_tabbar(self, global_pos: QPoint) -> bool:
        bar = self.workspace_tabs.tabBar()
        if bar is None or not bar.isVisible():
            return False
        top_left = bar.mapToGlobal(QPoint(0, 0))
        rect = QRect(top_left, bar.size()).adjusted(-8, -8, 8, 12)
        return rect.contains(global_pos)

    def _make_actions(self):
        menubar = self.app_menu_bar

        filem = menubar.addMenu("Datoteka")

        a_new = QAction("Nov projekt", self)
        a_new.setShortcut(QKeySequence.New)
        a_new.triggered.connect(self.new_project)
        filem.addAction(a_new)

        a_open = QAction("Odpri projekt …", self)
        a_open.setShortcut(QKeySequence.Open)
        a_open.triggered.connect(self.open_project)
        filem.addAction(a_open)

        a_open_example = QAction("Projektne predloge", self)
        a_open_example.triggered.connect(self.open_example)
        filem.addAction(a_open_example)

        a_save = QAction("Shrani", self)
        a_save.setShortcut(QKeySequence.Save)
        a_save.triggered.connect(self.save)
        filem.addAction(a_save)

        a_save_as = QAction("Shrani kot …", self)
        a_save_as.setShortcut(QKeySequence.SaveAs)
        a_save_as.triggered.connect(self.save_as)
        filem.addAction(a_save_as)

        filem.addSeparator()

        a_exit = QAction("Zapri program", self)
        a_exit.triggered.connect(self.close)
        filem.addAction(a_exit)

        settingsm = menubar.addMenu("Nastavitve")
        self._build_settings_menu(settingsm)

        aboutm = menubar.addMenu("O programu")

        a_about_program = QAction("Program", self)
        a_about_program.triggered.connect(self.show_program_info)
        aboutm.addAction(a_about_program)

        a_version = QAction("Različica programa", self)
        a_version.triggered.connect(self.show_version_info)
        aboutm.addAction(a_version)

    def _build_settings_menu(self, menu: QMenu):
        display_menu = menu.addMenu("Prikaz")
        theme_menu = display_menu.addMenu("Tema")
        self.theme_light_action = QAction("Svetla", self)
        self.theme_light_action.setCheckable(True)
        self.theme_light_action.setChecked(self.current_theme == "light")
        self.theme_light_action.triggered.connect(lambda checked: self.set_theme("light") if checked else None)
        self.theme_dark_action = QAction("Temna", self)
        self.theme_dark_action.setCheckable(True)
        self.theme_dark_action.setChecked(self.current_theme == "dark")
        self.theme_dark_action.triggered.connect(lambda checked: self.set_theme("dark") if checked else None)
        display_group = QActionGroup(self)
        display_group.setExclusive(True)
        display_group.addAction(self.theme_light_action)
        display_group.addAction(self.theme_dark_action)
        theme_menu.addAction(self.theme_light_action)
        theme_menu.addAction(self.theme_dark_action)

        monitor_menu = display_menu.addMenu("Monitor")
        monitor_menu.aboutToShow.connect(self._rebuild_monitor_menu)
        self._monitor_menu = monitor_menu
        self._rebuild_monitor_menu()

        self.show_start_tab_action = QAction("Prikaži začetni zavihek", self)
        self.show_start_tab_action.setCheckable(True)
        self.show_start_tab_action.setChecked(True)
        self.show_start_tab_action.toggled.connect(self.toggle_start_tab)
        display_menu.addAction(self.show_start_tab_action)

        project_path_action = QAction("Privzeta mapa projektov …", self)
        project_path_action.triggered.connect(self.set_default_project_root)
        menu.addAction(project_path_action)

        report_menu = menu.addMenu("Poročilo PDF")
        self.include_sketches_action = QAction("Vključi skice elementov", self)
        self.include_sketches_action.setCheckable(True)
        self.include_sketches_action.setChecked(self.include_report_sketches)
        self.include_sketches_action.toggled.connect(self.set_report_sketches)
        report_menu.addAction(self.include_sketches_action)
        detailed_action = QAction("Podrobni računski postopek", self)
        detailed_action.setCheckable(True)
        detailed_action.setChecked(self.detailed_pdf_report)
        detailed_action.setToolTip("Vključi vse vmesne vrednosti in enačbe v PDF")
        detailed_action.toggled.connect(self.set_detailed_pdf_report)
        report_menu.addAction(detailed_action)

    def set_detailed_pdf_report(self, enabled: bool):
        self.detailed_pdf_report = enabled
        self._save_ui_settings()

    def set_report_sketches(self, enabled: bool):
        self.include_report_sketches = enabled
        self._save_ui_settings()

    def set_default_project_root(self):
        d = QFileDialog.getExistingDirectory(self, "Izberi privzeto mapo projektov")
        if not d:
            return
        self.default_project_root = Path(d).expanduser().resolve()
        self._save_ui_settings()
        QMessageBox.information(
            self,
            "BetonCheck",
            f"Privzeta mapa projektov\n{self.default_project_root}\n\nProgram bo v njej samodejno ustvaril mape novih projektov.",
        )

    def _ui_settings_file(self) -> Path:
        return appdata_dir() / "ui_settings.json"

    def _load_ui_settings(self):
        p = self._ui_settings_file()
        if not p.exists():
            return
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return
        if not isinstance(data, dict):
            return
        if data.get("theme") in ("light", "dark"):
            self.current_theme = data["theme"]
        if isinstance(data.get("include_report_sketches"), bool):
            self.include_report_sketches = data["include_report_sketches"]
        if isinstance(data.get("detailed_pdf_report"), bool):
            self.detailed_pdf_report = data["detailed_pdf_report"]
        recent = data.get("recent_projects")
        if isinstance(recent, list):
            self.recent_projects = [Path(path) for path in recent if isinstance(path, str) and path][:10]
        monitor_id = data.get("startup_monitor")
        if isinstance(monitor_id, str) and monitor_id.strip():
            self.startup_monitor_id = monitor_id
        project_root = data.get("default_project_root")
        if isinstance(project_root, str) and project_root.strip():
            try:
                self.default_project_root = Path(project_root).expanduser().resolve()
            except Exception:
                self.default_project_root = None

    def _save_ui_settings(self):
        data = {
            "startup_monitor": self.startup_monitor_id,
            "default_project_root": str(self.default_project_root) if self.default_project_root is not None else None,
            "theme": self.current_theme,
            "include_report_sketches": self.include_report_sketches,
            "detailed_pdf_report": self.detailed_pdf_report,
            "recent_projects": [str(path) for path in self.recent_projects],
        }
        try:
            write_json_atomically(self._ui_settings_file(), data)
        except OSError:
            self.statusBar().showMessage("Nastavitev ni bilo mogoče shraniti.", 4000)

    def _monitor_id_for_screen(self, screen) -> str:
        g = screen.geometry()
        return f"{screen.name()}|{g.x()},{g.y()},{g.width()},{g.height()}"

    def _label_for_screen(self, index: int, screen) -> str:
        g = screen.geometry()
        return f"Monitor {index + 1}: {screen.name()} ({g.width()}x{g.height()})"

    def _rebuild_monitor_menu(self):
        if not hasattr(self, "_monitor_menu"):
            return
        menu = self._monitor_menu
        try:
            menu.clear()
        except RuntimeError:
            return

        group = QActionGroup(self)
        group.setExclusive(True)
        self._monitor_action_group = group

        try:
            primary_action = QAction("Glavni zaslon", self)
            primary_action.setCheckable(True)
            primary_action.setChecked(self.startup_monitor_id == "primary")
            primary_action.triggered.connect(lambda checked: self._set_startup_monitor("primary") if checked else None)
            group.addAction(primary_action)
            menu.addAction(primary_action)
            menu.addSeparator()
        except RuntimeError:
            return

        screens = QGuiApplication.screens()
        for i, screen in enumerate(screens):
            monitor_id = self._monitor_id_for_screen(screen)
            action = QAction(self._label_for_screen(i, screen), self)
            action.setCheckable(True)
            action.setChecked(self.startup_monitor_id == monitor_id)
            action.triggered.connect(
                lambda checked, m_id=monitor_id: self._set_startup_monitor(m_id) if checked else None
            )
            group.addAction(action)
            try:
                menu.addAction(action)
            except RuntimeError:
                return

        if not any(a.isChecked() for a in group.actions()):
            primary_action.setChecked(True)

    def _set_startup_monitor(self, monitor_id: str):
        if self.startup_monitor_id == monitor_id:
            return
        self.startup_monitor_id = monitor_id
        self._save_ui_settings()

    def _resolve_startup_screen(self):
        screens = QGuiApplication.screens()
        if not screens:
            return None
        if self.startup_monitor_id == "primary":
            return QGuiApplication.primaryScreen() or screens[0]
        for screen in screens:
            if self._monitor_id_for_screen(screen) == self.startup_monitor_id:
                return screen
        return QGuiApplication.primaryScreen() or screens[0]

    def _apply_startup_monitor(self):
        target_screen = self._resolve_startup_screen()
        if target_screen is None:
            return
        wh = self.windowHandle()
        if wh is not None and wh.screen() is not target_screen:
            wh.setScreen(target_screen)

        geo = target_screen.availableGeometry()
        w = min(1260, geo.width())
        h = min(760, geo.height())
        x = geo.x() + max(0, (geo.width() - w) // 2)
        y = geo.y() + max(0, (geo.height() - h) // 2)
        self.setGeometry(x, y, w, h)

    def _next_auto_project_name(self, root: Path) -> str:
        used: set[int] = set()
        rx = re.compile(r"^(\d+)_project$")
        if root.exists():
            for child in root.iterdir():
                if not child.is_dir():
                    continue
                m = rx.match(child.name)
                if m:
                    used.add(int(m.group(1)))
        n = 1
        while n in used:
            n += 1
        return f"{n}_project"

    @staticmethod
    def _workspace_command(name, icon_name, callback=None, tooltip=None) -> QToolButton:
        button = QToolButton()
        button.setObjectName("workspaceCommand")
        button.setText(name)
        button.setIcon(workspace_icon(icon_name))
        button.setIconSize(QSize(23, 23))
        button.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        button.setMinimumSize(66, 49)
        button.setToolTip(tooltip or name)
        if callback is not None:
            button.clicked.connect(callback)
        return button

    @staticmethod
    def _command_group(label: str, *buttons: QToolButton) -> QWidget:
        group = QWidget()
        group.setObjectName("commandGroup")
        layout = QVBoxLayout(group)
        layout.setContentsMargins(5, 0, 6, 3)
        layout.setSpacing(0)
        commands = QHBoxLayout()
        commands.setSpacing(1)
        for button in buttons:
            commands.addWidget(button)
        caption = QLabel(label)
        caption.setObjectName("commandGroupName")
        caption.setAlignment(Qt.AlignCenter)
        layout.addLayout(commands)
        layout.addWidget(caption)
        return group

    def _build_start_tab(self) -> QWidget:
        page = QWidget()
        root = QVBoxLayout(page)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(16)

        header = QHBoxLayout()
        heading = QLabel("Začetek")
        heading.setObjectName("startTitle")
        header.addWidget(heading, 1)
        for text, icon_name, callback in (
            ("Nov projekt", "add", self.new_project), ("Odpri projekt", "open", self.open_project),
        ):
            button = QPushButton(text)
            button.setIcon(workspace_icon(icon_name))
            button.setObjectName("primaryButton" if icon_name == "add" else "secondaryButton")
            button.clicked.connect(callback)
            header.addWidget(button)
        root.addLayout(header)

        panels = QHBoxLayout()
        panels.setSpacing(14)
        recent_panel = QWidget()
        recent_panel.setObjectName("landingPanel")
        recent_panel.setFixedWidth(UI_METRICS["side_panel_content_width"])
        recent_layout = QVBoxLayout(recent_panel)
        recent_layout.setContentsMargins(12, 12, 12, 12)
        recent_title = QLabel("Nedavni projekti")
        recent_title.setObjectName("sectionTitle")
        recent_layout.addWidget(recent_title)
        self.recent_list = QListWidget()
        self.recent_list.setObjectName("recentList")
        self.recent_list.setAlternatingRowColors(True)
        self.recent_list.itemActivated.connect(self.open_recent_project)
        recent_layout.addWidget(self.recent_list, 1)
        self.recent_empty = QLabel("Odprti projekti se prikažejo tukaj.")
        self.recent_empty.setObjectName("mutedLabel")
        self.recent_empty.setWordWrap(True)
        recent_layout.addWidget(self.recent_empty)
        recent_layout.addStretch(0)
        panels.addWidget(recent_panel)

        templates = QWidget()
        templates.setObjectName("landingPanel")
        templates.setMaximumWidth(880)
        layout = QVBoxLayout(templates)
        layout.setContentsMargins(14, 12, 14, 14)
        title = QLabel("Projektne predloge")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)
        grid = QGridLayout()
        grid.setSpacing(9)
        examples = (
            ("AB nosilec", "beam", ("ec0_combinations", "uls_reinforcement", "uls_shear_detail", "sls_rect", "sls_deflection")),
            ("AB steber", "column", ("ec2_column_second_order", "ec2_rect_uls", "ec2_anchorage")),
            ("Plošča in preboj", "slab", ("rc_slab_flexure", "ec2_strip_shear", "ec2_punching_links", "ec2_strip_steel_min")),
            ("Detajliranje", "detail", ("ec2_cover", "ec2_anchorage", "ec2_wall_detail", "ec2_local_bearing")),
        )
        definitions = all_tasks()
        for index, (name, icon_name, task_ids) in enumerate(examples):
            button = QToolButton()
            button.setObjectName("templateTile")
            button.setText(name)
            button.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            button.setIcon(workspace_icon(icon_name))
            button.setIconSize(QSize(39, 39))
            button.setMinimumSize(125, 92)
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            button.setToolTip("\\n".join(definitions[key].meta.name for key in task_ids))
            button.clicked.connect(lambda _checked, ids=task_ids: self.new_project_with_tasks(ids))
            grid.addWidget(button, index // 2, index % 2)
        layout.addLayout(grid)
        layout.addStretch(1)
        panels.addWidget(templates, 1, Qt.AlignTop)
        panels.addStretch()
        root.addLayout(panels, 1)
        return page

    def _create_project_tab(self) -> tuple[QWidget, ProjectUi]:
        page = QWidget()
        root = QVBoxLayout(page)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        ribbon = QWidget()
        ribbon.setObjectName("commandStrip")
        ribbon_layout = QHBoxLayout(ribbon)
        ribbon_layout.setContentsMargins(7, 3, 5, 0)
        ribbon_layout.setSpacing(0)
        save = self._workspace_command("Shrani", "save",
                                       lambda: self._save_workspace(self._workspace_for_tab(page)), "Shrani projekt (Ctrl+S)")
        add = self._workspace_command("Dodaj kontrolo", "add",
                                      lambda: self._add_workspace_task(self._workspace_for_tab(page)))
        results = self._workspace_command("Pregled kontrol", "grid",
                                          lambda: self.open_fixed_page("results_overview", self._workspace_for_tab(page)))
        navigation = self._workspace_command("Kazalo", "navigator", tooltip="Prikaži ali skrij kazalo projekta")
        navigation.setCheckable(True)
        navigation.setChecked(True)
        export = self._workspace_command("Izvozi PDF", "paper",
                                         lambda: self.export_workspace_report(self._workspace_for_tab(page)))
        report_editor = self._workspace_command("Uredi poročilo", "detail",
                                                lambda: self.open_fixed_page("report_editor", self._workspace_for_tab(page)))
        ribbon_layout.addWidget(self._command_group("Projekt", save))
        ribbon_layout.addWidget(self._command_group("Kontrole", add, results))
        ribbon_layout.addWidget(self._command_group("Prikaz", navigation))
        ribbon_layout.addWidget(self._command_group("Poročilo", report_editor, export))
        ribbon_layout.addStretch()
        root.addWidget(ribbon)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(UI_METRICS["pane_gap"])
        root.addWidget(splitter, 1)

        left = QWidget()
        left.setObjectName("leftPanel")
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)
        nav_header = QWidget()
        nav_header.setObjectName("navigationCaption")
        nav_layout = QHBoxLayout(nav_header)
        nav_layout.setContentsMargins(10, 5, 8, 5)
        nav_title = QLabel("Kazalo projekta")
        nav_title.setObjectName("sectionTitle")
        nav_layout.addWidget(nav_title, 1)
        close_nav = QToolButton()
        close_nav.setObjectName("navigatorClose")
        close_nav.setText("×")
        close_nav.setFixedSize(24, 23)
        close_nav.setAccessibleName("Skrij kazalo projekta")
        close_nav.setToolTip("Skrij kazalo projekta")
        close_nav.setAutoRaise(True)
        close_nav.clicked.connect(lambda: navigation.setChecked(False))
        nav_layout.addWidget(close_nav)
        left_layout.addWidget(nav_header)

        tree = QTreeWidget()
        tree.setObjectName("projectTree")
        tree.setHeaderLabels(["Projekt"])
        tree.setHeaderHidden(True)
        tree.setIndentation(14)
        tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        tree.setContextMenuPolicy(Qt.CustomContextMenu)
        tree.itemSelectionChanged.connect(self.on_tree_select)
        left_layout.addWidget(tree, 1)

        control_options = QPushButton("Možnosti kontrole")
        control_options.setObjectName("secondaryButton")
        control_options.setEnabled(False)
        left_layout.addWidget(control_options)
        tree.itemSelectionChanged.connect(
            lambda: control_options.setEnabled(self._control_for_tree_item(page, tree.currentItem()) is not None)
        )
        tree.customContextMenuRequested.connect(
            lambda position: self._show_control_menu(page, tree.itemAt(position), tree.viewport().mapToGlobal(position))
        )
        control_options.clicked.connect(
            lambda: self._show_control_menu(
                page, tree.currentItem(), control_options.mapToGlobal(control_options.rect().bottomLeft())
            )
        )
        rename_shortcut = QShortcut(QKeySequence(Qt.Key_F2), tree)
        rename_shortcut.setContext(Qt.WidgetShortcut)
        rename_shortcut.activated.connect(lambda: self._rename_selected_control(page, tree.currentItem()))

        left.setMinimumWidth(158)
        splitter.addWidget(left)
        navigation.toggled.connect(left.setVisible)

        task_tabs = QTabWidget()
        task_tabs.setObjectName("taskTabs")
        task_tabs.setTabPosition(QTabWidget.South)
        task_tabs.setTabsClosable(True)
        task_tabs.setMovable(True)
        task_tabs.tabBar().setExpanding(False)
        task_tabs.tabBar().setElideMode(Qt.ElideNone)
        task_tabs.tabBar().setUsesScrollButtons(True)
        task_tabs.tabCloseRequested.connect(self.on_task_tab_close)
        task_tabs.currentChanged.connect(self.on_task_tab_changed)
        task_tabs.tabBar().tabMoved.connect(self.on_task_tab_moved)
        splitter.addWidget(task_tabs)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([218, 930])

        status = QWidget()
        status.setObjectName("workspaceStatus")
        status_layout = QHBoxLayout(status)
        status_layout.setContentsMargins(10, 3, 10, 3)
        title = QLabel()
        title.setObjectName("workspaceStatusProject")
        title.setTextFormat(Qt.PlainText)
        title.setMinimumWidth(0)
        saved = QLabel()
        saved.setObjectName("workspaceSaveState")
        status_layout.addWidget(title, 1)
        status_layout.addWidget(saved)
        root.addWidget(status)
        return page, ProjectUi(tree=tree, task_tabs=task_tabs, title=title, save_state=saved)

    def show_program_info(self):
        QMessageBox.information(
            self,
            "About BetonCheck",
            "BetonCheck\nAuthor: BetonCheck team\nLicense: MIT",
        )

    def show_version_info(self):
        QMessageBox.information(self, "Version", f"Trenutna različica: {APP_VERSION}")

    def show_diagnostics(self):
        dlg = DiagnosticsDialog(self)
        dlg.exec()

    def toggle_start_tab(self, enabled: bool):
        if enabled:
            if self.workspace_tabs.indexOf(self.start_tab) == -1:
                self.workspace_tabs.insertTab(0, self.start_tab, "Začetek")
        else:
            idx = self.workspace_tabs.indexOf(self.start_tab)
            if idx >= 0:
                self.workspace_tabs.removeTab(idx)
        self._position_tabbar_buttons()
        self._update_workspace_tab_mobility()

    def on_workspace_tab_close(self, index: int):
        widget = self.workspace_tabs.widget(index)
        if widget is self.start_tab:
            self.show_start_tab_action.setChecked(False)
            return
        ws = self._workspace_for_tab(widget)
        if ws is not None and not self._confirm_close(ws):
            return
        self.workspace_projects.pop(widget, None)
        self.workspace_tabs.removeTab(index)
        if ws is not None:
            widget.deleteLater()
        self._position_tabbar_buttons()
        self._update_workspace_tab_mobility()

    def closeEvent(self, event):
        for ws in list(self.workspace_projects.values()):
            if not self._confirm_close(ws):
                event.ignore()
                return
        self._closing_application = True
        event.accept()

    def on_workspace_tab_detach_requested(self, index: int, global_pos: QPoint, grab_offset: QPoint):
        if self.workspace_tabs.count() <= 1:
            return
        if index < 0:
            return
        widget = self.workspace_tabs.widget(index)
        if widget is None or widget is self.start_tab:
            return
        self._detach_workspace_tab(index, global_pos=global_pos, grab_offset=grab_offset, continue_move=True)

    def on_workspace_tab_double_click(self, index: int):
        self._begin_workspace_tab_inline_rename(index)

    def _detach_workspace_tab(
        self,
        index: int,
        global_pos: Optional[QPoint] = None,
        grab_offset: Optional[QPoint] = None,
        continue_move: bool = False,
    ):
        widget = self.workspace_tabs.widget(index)
        if widget is None or widget is self.start_tab:
            return

        title = self.workspace_tabs.tabText(index)
        self.workspace_tabs.removeTab(index)

        detached = DetachedWorkspaceWindow(widget, title, self)
        ws = self._workspace_for_tab(widget)
        detached.confirm_close = lambda: self._closing_application or self._confirm_close(ws, detached)
        shortcut = QShortcut(QKeySequence.Save, detached)
        shortcut.activated.connect(lambda: self._save_workspace(ws))
        copy_shortcut = QShortcut(QKeySequence.SaveAs, detached)
        copy_shortcut.activated.connect(lambda: self._save_workspace_as(ws, detached))
        detached.dock_requested.connect(self.reattach_workspace_tab)
        detached.close_requested.connect(self.close_detached_workspace_tab)
        if global_pos is not None:
            offset = grab_offset if grab_offset is not None else QPoint(24, 12)
            detached.move(global_pos - offset)
        detached.show()
        if continue_move:
            wh = detached.windowHandle()
            if wh is not None and hasattr(wh, "startSystemMove"):
                wh.startSystemMove()
        self.detached_workspace_tabs[widget] = detached
        self._position_tabbar_buttons()
        self._update_dock_all_visibility()
        self._update_workspace_tab_mobility()

    def reattach_workspace_tab(self, widget: QWidget, title: str):
        detached = self.detached_workspace_tabs.pop(widget, None)
        if detached is not None:
            detached.deleteLater()

        idx = self.workspace_tabs.addTab(widget, title)
        self.workspace_tabs.setCurrentIndex(idx)
        self._position_tabbar_buttons()
        self._update_dock_all_visibility()
        self._update_workspace_tab_mobility()

    def close_detached_workspace_tab(self, widget: QWidget, _title: str):
        detached = self.detached_workspace_tabs.pop(widget, None)
        if detached is not None:
            detached.deleteLater()

        self.workspace_projects.pop(widget, None)
        widget.deleteLater()
        self._position_tabbar_buttons()
        self._update_dock_all_visibility()
        self._update_workspace_tab_mobility()

    def dock_all_tabs(self):
        entries = list(self.detached_workspace_tabs.items())
        for widget, window in entries:
            idx = self.workspace_tabs.addTab(widget, window._tab_title)
            self.workspace_tabs.setCurrentIndex(idx)
            window.deleteLater()
            self.detached_workspace_tabs.pop(widget, None)
        self._position_tabbar_buttons()
        self._update_dock_all_visibility()
        self._update_workspace_tab_mobility()

    def _find_open_project_tab_by_dir(self, project_dir: Path) -> Optional[QWidget]:
        norm = project_dir.resolve()
        for tab, ws in self.workspace_projects.items():
            if ws.project_dir.resolve() == norm:
                return tab
        return None

    def open_project_in_workspace(self, project_dir: Path, project: Project, disk_revision: str | None = None):
        existing_tab = self._find_open_project_tab_by_dir(project_dir)
        if existing_tab is not None:
            idx = self.workspace_tabs.indexOf(existing_tab)
            if idx >= 0:
                self.workspace_tabs.setCurrentIndex(idx)
            return

        tab, ui = self._create_project_tab()
        ws = WorkspaceProject(project_dir=project_dir, project=project, ui=ui, disk_revision=disk_revision)
        ws.saved_data = deepcopy(project.to_dict())
        self.workspace_projects[tab] = ws
        idx = self.workspace_tabs.addTab(tab, project.name)
        self._refresh_workspace_status(ws)
        self.workspace_tabs.setCurrentIndex(idx)

        self.refresh_tree(ws)
        self.open_fixed_page("project_info", ws)
        self._position_tabbar_buttons()
        self._update_workspace_tab_mobility()
        self._update_task_tab_mobility(ws)

    def new_project(self):
        self.new_project_with_tasks(())

    def new_project_with_tasks(self, task_ids):
        if self.default_project_root is not None:
            root = self.default_project_root
            try:
                root.mkdir(parents=True, exist_ok=True)
            except Exception as ex:
                QMessageBox.critical(self, "BetonCheck", f"Privzete mape projektov ni mogoče ustvariti ali odpreti.\n{root}\n\n{ex}")
                return

            project_name = self._next_auto_project_name(root)
            self.create_project_workspace(root / project_name, project_name, task_ids)
            return

        dlg = NewProjectDialog(self)
        if dlg.exec() != QDialog.Accepted:
            return

        project_name, base_path = dlg.get_values()
        if not project_name:
            QMessageBox.warning(self, "BetonCheck", "Vnesi naziv projekta.")
            return
        if not base_path:
            QMessageBox.warning(self, "BetonCheck", "Vnesi ali izberi nadrejeno mapo.")
            return

        if project_name in {".", ".."} or any(char in project_name for char in '<>:"/\\|?*'):
            QMessageBox.warning(self, "Nov projekt", "Naziv vsebuje znak, ki ga ni mogoče uporabiti v imenu mape.")
            return

        root_path = Path(base_path).expanduser()
        project_dir = root_path / project_name

        if project_dir.exists() and (project_dir / "project.json").exists():
            overwrite = QMessageBox.question(
                self,
                "Projekt že obstaja",
                f"Na tej lokaciji že obstaja projekt.\n{project_dir}\n\nOdpreš obstoječi projekt?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if overwrite == QMessageBox.Yes:
                self._open_project_path(project_dir)
            return

        self.create_project_workspace(project_dir, project_name, task_ids)

    def create_project_workspace(self, project_dir: Path, project_name: str, task_ids):
        project = Project(name=project_name)
        definitions = all_tasks()
        for key in task_ids:
            definition = definitions[key]
            project.tasks.append(TaskInstance(
                definition_id=key, title=definition.meta.name,
                elements=[Element(inputs=definition.default_element_inputs(),
                                  chosen_reinf=definition.default_chosen_reinf())],
            ))
        try:
            revision = save_project(project_dir, project, expected_revision=None)
        except OSError as exc:
            QMessageBox.critical(self, "BetonCheck", f"Projekta ni mogoče shraniti.\n{exc}")
            return
        self._push_recent_project(project_dir)
        self.open_project_in_workspace(project_dir, project, revision)

    def open_project(self):
        d = QFileDialog.getExistingDirectory(self, "Odpri mapo projekta")
        if not d:
            return
        self._open_project_path(Path(d))

    def open_example(self):
        idx = self.workspace_tabs.indexOf(self.start_tab)
        if idx < 0:
            self.show_start_tab_action.setChecked(True)
            idx = self.workspace_tabs.indexOf(self.start_tab)
        if idx >= 0:
            self.workspace_tabs.setCurrentIndex(idx)

    def _open_project_path(self, project_path: Path):
        try:
            project, revision = load_project_snapshot(project_path)
        except Exception as ex:
            QMessageBox.critical(self, "Error", f"Projekta ni mogoče odpreti. {ex}")
            return

        self._push_recent_project(project_path)
        self.open_project_in_workspace(project_path, project, revision)

    def _push_recent_project(self, p: Path):
        p = p.resolve()
        self.recent_projects = [x for x in self.recent_projects if x != p]
        self.recent_projects.insert(0, p)
        self.recent_projects = self.recent_projects[:10]
        self.refresh_recent_list()
        self._save_ui_settings()

    def refresh_recent_list(self):
        self.recent_list.clear()
        self.recent_empty.setVisible(not self.recent_projects)
        self.recent_list.setVisible(bool(self.recent_projects))
        for p in self.recent_projects:
            item = QListWidgetItem(p.name or str(p))
            item.setData(Qt.UserRole, str(p))
            item.setToolTip(str(p))
            self.recent_list.addItem(item)
        self.recent_list.setCurrentRow(0)

    def open_recent_project(self, item: QListWidgetItem):
        raw = item.data(Qt.UserRole)
        if not raw:
            return
        p = Path(raw)
        if not (p / "project.json").is_file():
            QMessageBox.warning(self, "BetonCheck", f"Projekt trenutno ni dosegljiv.\n{p}")
            return
        self._open_project_path(p)

    def _project_profile(self, ws: WorkspaceProject):
        index = ws.fixed_tab_by_id.get("project_info", -1)
        widget = ws.ui.task_tabs.widget(index)
        return widget if isinstance(widget, ProjectInfoWidget) else None

    def _refresh_workspace_status(self, ws: WorkspaceProject):
        name = ws.project.name
        dirty = ws.dirty
        ws.ui.title.setText(name)
        ws.ui.save_state.setText("Neshranjene spremembe" if dirty else "Shranjeno")
        ws.ui.save_state.setProperty("dirty", dirty)
        ws.ui.save_state.style().unpolish(ws.ui.save_state)
        ws.ui.save_state.style().polish(ws.ui.save_state)
        for tab, workspace in self.workspace_projects.items():
            if workspace is ws:
                title = f"{name} •" if dirty else name
                index = self.workspace_tabs.indexOf(tab)
                if index >= 0:
                    self.workspace_tabs.setTabText(index, title)
                    self.workspace_tabs.setTabToolTip(index, str(ws.project_dir))
                detached = self.detached_workspace_tabs.get(tab)
                if detached is not None:
                    detached._tab_title = title
                    detached.setWindowTitle(title)
                break

    def _save_workspace(self, ws: WorkspaceProject | None) -> bool:
        if ws is None:
            return False
        try:
            if ws.dirty or ws.disk_revision is None:
                ws.disk_revision = save_project(ws.project_dir, ws.project, expected_revision=ws.disk_revision)
            elif project_file_revision(ws.project_dir) != ws.disk_revision:
                raise ProjectSaveConflict(
                    "Datoteka projekta se je po odprtju spremenila. "
                    "Zaprite projekt in ga ponovno odprite ali shranite kopijo v drugo mapo."
                )
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Shranjevanje ni uspelo", f"Projekta ni bilo mogoče shraniti.\n{exc}")
            return False
        ws.saved_data = deepcopy(ws.project.to_dict())
        self._refresh_workspace_status(ws)
        return True

    def _confirm_close(self, ws: WorkspaceProject | None, parent=None) -> bool:
        if ws is None or not ws.dirty:
            return True
        dialog = QMessageBox(parent or self)
        dialog.setIcon(QMessageBox.Warning)
        dialog.setWindowTitle("Neshranjene spremembe")
        dialog.setTextFormat(Qt.PlainText)
        dialog.setText(f'Shranim spremembe v projektu »{ws.project.name}«?')
        save_button = dialog.addButton("Shrani", QMessageBox.AcceptRole)
        discard_button = dialog.addButton("Zavrzi spremembe", QMessageBox.DestructiveRole)
        cancel_button = dialog.addButton("Prekliči", QMessageBox.RejectRole)
        dialog.setDefaultButton(save_button)
        dialog.setEscapeButton(cancel_button)
        dialog.exec()
        action = dialog.clickedButton()
        return action is discard_button or (action is save_button and self._save_workspace(ws))

    def save(self):
        self._save_workspace(self._current_workspace())

    def save_as(self):
        self._save_workspace_as(self._current_workspace())

    def _save_workspace_as(self, ws: WorkspaceProject | None, parent=None):
        parent = parent or self
        if not ws:
            QMessageBox.information(parent, "BetonCheck", "Najprej odpri projekt.")
            return

        directory = QFileDialog.getExistingDirectory(parent, "Izberi mapo za kopijo projekta")
        if not directory:
            return
        destination = Path(directory).resolve()
        if destination == ws.project_dir.resolve():
            self._save_workspace(ws)
            return
        if (destination / "project.json").exists():
            QMessageBox.warning(parent, "BetonCheck", "V izbrani mapi že obstaja projekt. Izberi drugo mapo.")
            return

        copied = deepcopy(ws.project)
        copied.id = uuid4().hex
        copied.name = destination.name
        if copied.company_logo_path and not Path(copied.company_logo_path).is_absolute():
            copied.company_logo_path = str(ws.project_dir / copied.company_logo_path)
        try:
            revision = save_project(destination, copied, expected_revision=None)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(parent, "Shranjevanje ni uspelo", str(exc))
            return
        # Keep the existing project and its editors bound to their original model.
        self._push_recent_project(destination)
        self.open_project_in_workspace(destination, copied, revision)

    def add_task(self):
        self._add_workspace_task(self._current_workspace())

    def _add_workspace_task(self, ws):
        if not ws:
            QMessageBox.information(self, "BetonCheck", "Najprej odpri ali ustvari projekt.")
            return

        task_def = self._choose_task()
        if task_def is None:
            return

        name = task_def.meta.name
        t = TaskInstance(definition_id=task_def.meta.id, title=self._unique_control_title(ws, name))

        e = Element(name="Element 1")
        e.inputs = task_def.default_element_inputs()
        e.chosen_reinf = task_def.default_chosen_reinf()
        t.elements.append(e)

        ws.project.tasks.append(t)
        self._refresh_workspace_status(ws)
        self.refresh_tree(ws)
        self.open_task(t.id, ws)

    @staticmethod
    def _unique_control_title(ws: WorkspaceProject, title: str) -> str:
        titles = {task.title for task in ws.project.tasks}
        candidate = title
        number = 2
        while candidate in titles:
            candidate = f"{title} ({number})"
            number += 1
        return candidate

    def _control_for_tree_item(self, page: QWidget, item: QTreeWidgetItem | None):
        ws = self._workspace_for_tab(page)
        if ws is None or item is None:
            return None
        kind, task_id = item.data(0, Qt.UserRole) or (None, None)
        return next((task for task in ws.project.tasks if task.id == task_id), None) if kind == "task" else None

    def _show_control_menu(self, page: QWidget, item: QTreeWidgetItem | None, position: QPoint):
        task = self._control_for_tree_item(page, item)
        if task is None:
            return
        ws = self._workspace_for_tab(page)
        menu = QMenu(page)
        menu.addAction("Preimenuj …", lambda: self._rename_control(ws, task))
        menu.addAction("Kopiraj vhodne podatke", lambda: self._duplicate_control(ws, task))
        include = menu.addAction("Vključi v poročilo PDF")
        include.setCheckable(True)
        include.setChecked(task.include_in_report)
        include.toggled.connect(lambda checked: self._set_control_inclusion(ws, task, checked))
        menu.addSeparator()
        menu.addAction("Odstrani kontrolo …", lambda: self._remove_control(ws, task))
        menu.exec(position)
        menu.deleteLater()

    def _rename_selected_control(self, page: QWidget, item: QTreeWidgetItem | None):
        if (task := self._control_for_tree_item(page, item)) is not None:
            self._rename_control(self._workspace_for_tab(page), task)

    def _rename_control(self, ws: WorkspaceProject, task: TaskInstance):
        title, accepted = QInputDialog.getText(ws.ui.tree, "Preimenuj kontrolo", "Naziv kontrole", text=task.title)
        title = title.strip()
        if not accepted or not title or task.title == title:
            return
        task.title = self._unique_control_title(ws, title)
        self._rebuild_task_tab_index(ws)
        index = ws.task_tab_by_id.get(task.id)
        if index is not None:
            editor = ws.ui.task_tabs.widget(index)
            ws.ui.task_tabs.setTabText(index, task.title)
            ws.ui.task_tabs.setTabToolTip(index, task.title)
            if isinstance(editor, (ConcreteCheckWidget, ShearSlabWidget)):
                editor.title_label.setText(task.title)
        self.refresh_tree(ws)
        self._refresh_workspace_status(ws)

    def _duplicate_control(self, ws: WorkspaceProject, source: TaskInstance):
        task = TaskInstance(
            definition_id=source.definition_id,
            title=self._unique_control_title(ws, f"{source.title} · kopija"),
            include_in_report=source.include_in_report,
            elements=[
                Element(name=element.name, inputs=deepcopy(element.inputs), chosen_reinf=deepcopy(element.chosen_reinf))
                for element in source.elements
            ],
        )
        index = ws.project.tasks.index(source)
        ws.project.tasks.insert(index + 1, task)
        self.refresh_tree(ws)
        self.open_task(task.id, ws)
        self._refresh_workspace_status(ws)

    def _set_control_inclusion(self, ws: WorkspaceProject, task: TaskInstance, checked: bool):
        task.include_in_report = checked
        self._rebuild_task_tab_index(ws)
        index = ws.task_tab_by_id.get(task.id)
        if index is not None:
            editor = ws.ui.task_tabs.widget(index)
            if isinstance(editor, (ConcreteCheckWidget, ShearSlabWidget)):
                editor.report_checkbox.setChecked(checked)
        self._refresh_workspace_status(ws)

    def _remove_control(self, ws: WorkspaceProject, task: TaskInstance):
        dialog = QMessageBox(ws.ui.tree)
        dialog.setIcon(QMessageBox.Warning)
        dialog.setWindowTitle("Odstrani kontrolo")
        dialog.setTextFormat(Qt.PlainText)
        dialog.setText(f'Odstranim kontrolo »{task.title}« in vse njene elemente?')
        remove = dialog.addButton("Odstrani", QMessageBox.DestructiveRole)
        cancel = dialog.addButton("Prekliči", QMessageBox.RejectRole)
        dialog.setDefaultButton(cancel)
        dialog.setEscapeButton(cancel)
        dialog.exec()
        if dialog.clickedButton() is not remove:
            return

        self._rebuild_task_tab_index(ws)
        index = ws.task_tab_by_id.get(task.id)
        ws.project.tasks.remove(task)
        if index is not None:
            editor = ws.ui.task_tabs.widget(index)
            ws.ui.task_tabs.removeTab(index)
            editor.deleteLater()
        self._rebuild_task_tab_index(ws)
        self.refresh_tree(ws)
        self._update_task_tab_mobility(ws)
        self._refresh_workspace_status(ws)

    def _choose_task(self):
        definitions = all_tasks()
        dialog = QDialog(self)
        dialog.setWindowTitle("Dodaj kontrolo")
        dialog.resize(690, 555)
        layout = QVBoxLayout(dialog)
        filters = QHBoxLayout()
        search = QLineEdit()
        search.setPlaceholderText("Poišči po vrsti kontrole, npr. strig ali poves")
        search.setAccessibleName("Iskanje kontrol")
        filters.addWidget(search, 1)
        category = QComboBox()
        category.setAccessibleName("Skupina kontrol")
        category.addItems(["Vse kontrole", "MSN", "MSU", "Detajliranje", "Vplivi"])
        filters.addWidget(category)
        layout.addLayout(filters)
        choices = QListWidget()
        choices.setAccessibleName("Vrste kontrol")
        layout.addWidget(choices, 1)
        description = QLabel()
        description.setTextFormat(Qt.PlainText)
        description.setWordWrap(True)
        description.setMinimumHeight(64)
        layout.addWidget(description)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        add = buttons.button(QDialogButtonBox.Ok)
        add.setText("Dodaj kontrolo")
        buttons.button(QDialogButtonBox.Cancel).setText("Prekliči")
        layout.addWidget(buttons)

        def update_description(current):
            add.setEnabled(current is not None)
            definition = definitions[current.data(Qt.UserRole)] if current is not None else None
            description.setText(definition.meta.description if definition else "Ni zadetkov.")

        def group(definition):
            name = definition.meta.name
            if name.startswith("Detajliranje"):
                return "Detajliranje"
            if definition.meta.id == "ec0_combinations":
                return "Vplivi"
            if name.startswith("MSU"):
                return "MSU"
            return "MSN"

        def populate(*_):
            current = choices.currentItem()
            previous_id = current.data(Qt.UserRole) if current is not None else None
            choices.clear()
            words = search_text(search.text()).split()
            previous_row = 0
            for definition in definitions.values():
                current_group = group(definition)
                if category.currentIndex() and current_group != category.currentText():
                    continue
                meta = definition.meta
                terms = search_text(f"{meta.name} {meta.description} {current_group}")
                if all(word in terms for word in words):
                    item = QListWidgetItem(meta.name)
                    item.setData(Qt.UserRole, meta.id)
                    if meta.id == previous_id:
                        previous_row = choices.count()
                    choices.addItem(item)
            choices.setCurrentRow(previous_row)
            update_description(choices.currentItem())

        search.textChanged.connect(populate)
        category.currentIndexChanged.connect(populate)
        choices.currentItemChanged.connect(update_description)
        choices.itemActivated.connect(lambda _item: dialog.accept())
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        populate()
        search.setFocus()
        if dialog.exec() == QDialog.Accepted and choices.currentItem() is not None:
            return definitions[choices.currentItem().data(Qt.UserRole)]
        return None

    @staticmethod
    def _mark_navigation_group(item: QTreeWidgetItem):
        font = item.font(0)
        font.setBold(True)
        item.setFont(0, font)

    def refresh_tree(self, ws: WorkspaceProject):
        tree = ws.ui.tree
        prev_kind = None
        prev_obj_id = None
        prev_current = tree.currentItem()
        if prev_current is not None:
            prev_kind, prev_obj_id = prev_current.data(0, Qt.UserRole) or (None, None)
        tree.clear()
        tree.setHeaderLabel(ws.project.name)

        system = QTreeWidgetItem(["Projekt"])
        system.setData(0, Qt.UserRole, ("group", "system"))
        system.setIcon(0, workspace_icon("navigator"))
        self._mark_navigation_group(system)
        tree.addTopLevelItem(system)

        for title, item_id in (("Podatki o projektu", "project_info"), ("Urejevalnik poročila", "report_editor")):
            child = QTreeWidgetItem([title])
            child.setData(0, Qt.UserRole, ("fixed", item_id))
            child.setIcon(0, workspace_icon("paper"))
            system.addChild(child)

        checks = QTreeWidgetItem(["Kontrole"])
        checks.setData(0, Qt.UserRole, ("group", "checks"))
        checks.setIcon(0, workspace_icon("detail"))
        self._mark_navigation_group(checks)
        tree.addTopLevelItem(checks)

        for ti in ws.project.tasks:
            t_item = QTreeWidgetItem([ti.title])
            t_item.setData(0, Qt.UserRole, ("task", ti.id))
            t_item.setToolTip(0, ti.title)
            t_item.setIcon(0, workspace_icon("grid"))
            checks.addChild(t_item)

        results = QTreeWidgetItem(["Rezultati"])
        results.setData(0, Qt.UserRole, ("group", "results"))
        results.setIcon(0, workspace_icon("chart"))
        self._mark_navigation_group(results)
        tree.addTopLevelItem(results)
        overview = QTreeWidgetItem(["Pregled kontrol"])
        overview.setData(0, Qt.UserRole, ("fixed", "results_overview"))
        overview.setIcon(0, workspace_icon("grid"))
        results.addChild(overview)

        tree.expandAll()
        selected = None
        if prev_kind is not None:
            root = tree.invisibleRootItem()
            for i in range(root.childCount()):
                group = root.child(i)
                group_kind, group_obj_id = group.data(0, Qt.UserRole) or (None, None)
                if group_kind == prev_kind and group_obj_id == prev_obj_id:
                    selected = group
                    break
                for j in range(group.childCount()):
                    child = group.child(j)
                    kind, obj_id = child.data(0, Qt.UserRole) or (None, None)
                    if kind == prev_kind and obj_id == prev_obj_id:
                        selected = child
                        break
                if selected is not None:
                    break
        tree.setCurrentItem(selected or system.child(0))

    def on_tree_select(self):
        tree = self.sender()
        if not isinstance(tree, QTreeWidget):
            return
        ws = self._workspace_for_tree(tree)
        if not ws:
            return

        items = ws.ui.tree.selectedItems()
        if not items:
            return

        kind, obj_id = items[0].data(0, Qt.UserRole) or (None, None)
        if kind == "task":
            self.open_task(obj_id, ws)
        elif kind == "fixed":
            self.open_fixed_page(obj_id, ws)

    def open_fixed_page(self, fixed_id: str, ws: WorkspaceProject | None):
        if ws is None:
            return
        self._rebuild_task_tab_index(ws)
        existing_tab_index = ws.fixed_tab_by_id.get(fixed_id)
        if existing_tab_index is not None and existing_tab_index < ws.ui.task_tabs.count():
            ws.ui.task_tabs.setCurrentIndex(existing_tab_index)
            return

        if fixed_id == "project_info":
            w = ProjectInfoWidget(ws.project, ws.project_dir)
            w.save_requested.connect(lambda path, metadata: self._apply_project_info(ws, path, metadata))
            w.metadata_edited.connect(lambda metadata: self._update_metadata(ws, metadata))
            tab_title = "Podatki o projektu"
        elif fixed_id == "results_overview":
            w = ResultsOverview(ws.project)
            w.open_element.connect(lambda task_id, element_id: self.open_result(task_id, element_id, ws))
            w.export_requested.connect(lambda: self.export_workspace_report(ws))
            w.calculate_requested.connect(lambda element_ids: self._calculate_pending(ws, w, element_ids))
            tab_title = "Pregled kontrol"
        elif fixed_id == "report_editor":
            from betoncheck.gui.report_editor import ReportEditor

            w = ReportEditor(ws.project, lambda: ws.project_dir,
                             lambda: (self.include_report_sketches, self.detailed_pdf_report),
                             set_inclusion=lambda task, checked: self._set_control_inclusion(ws, task, checked))
            w.changed.connect(lambda: self._refresh_workspace_status(ws))
            w.export_requested.connect(lambda: self.export_workspace_report(ws))
            tab_title = "Urejevalnik poročila"
        else:
            w = QWidget()
            lay = QVBoxLayout(w)
            lay.addWidget(QLabel(f"Page '{fixed_id}' is not implemented yet."))
            tab_title = fixed_id.replace("_", " ").title()

        idx = ws.ui.task_tabs.addTab(w, tab_title)
        ws.ui.task_tabs.widget(idx).setProperty("fixed_id", fixed_id)
        ws.fixed_tab_by_id[fixed_id] = idx
        ws.ui.task_tabs.setCurrentIndex(idx)
        self._update_task_tab_mobility(ws)

    def _calculate_pending(self, ws: WorkspaceProject, overview: ResultsOverview, selected: list[tuple[str, str]]):
        selected_ids = set(selected)
        pending = [
            (task, element) for task in ws.project.tasks for element in task.elements
            if (task.id, element.id) in selected_ids and not element.results
        ]
        if not pending:
            return

        dialog = BatchCalculationDialog(pending, overview)
        dialog.start()
        self._rebuild_task_tab_index(ws)
        for task_id in dialog.completed_task_ids:
            index = ws.task_tab_by_id.get(task_id)
            if index is not None:
                editor = ws.ui.task_tabs.widget(index)
                if isinstance(editor, (ConcreteCheckWidget, ShearSlabWidget)):
                    editor.sync_results()
        self._refresh_workspace_status(ws)
        overview.refresh()

        completed = dialog.processed - len(dialog.errors)
        remaining = len(pending) - dialog.processed
        summary = f"Izračunanih: {completed}\nZ napako: {len(dialog.errors)}\nPreostalih: {remaining}"
        result = QMessageBox(overview)
        result.setWindowTitle("Rezultat skupinskega izračuna")
        result.setIcon(QMessageBox.Warning if dialog.errors else QMessageBox.Information)
        result.setTextFormat(Qt.PlainText)
        result.setText(summary)
        if dialog.errors:
            result.setDetailedText("\n\n".join(dialog.errors))
        result.exec()
        result.deleteLater()
        dialog.deleteLater()

    def open_result(self, task_id: str, element_id: str, ws: WorkspaceProject):
        self.open_task(task_id, ws)
        widget = ws.ui.task_tabs.currentWidget()
        if isinstance(widget, (ConcreteCheckWidget, ShearSlabWidget)):
            for index, element in enumerate(widget.task.elements):
                if element.id == element_id:
                    widget.elements.setCurrentIndex(index)
                    widget.show_results()
                    break

    def open_task(self, task_instance_id: str, ws: WorkspaceProject):
        self._rebuild_task_tab_index(ws)
        ti = next((t for t in ws.project.tasks if t.id == task_instance_id), None)
        if not ti:
            return

        existing_tab_index = ws.task_tab_by_id.get(task_instance_id)
        if existing_tab_index is not None and existing_tab_index < ws.ui.task_tabs.count():
            ws.ui.task_tabs.setCurrentIndex(existing_tab_index)
            return

        definition = all_tasks().get(ti.definition_id)
        if ti.definition_id == "shear_slab":
            w = ShearSlabWidget(ti)
        elif isinstance(definition, ConcreteCheck):
            w = ConcreteCheckWidget(ti, definition)
        else:
            w = QWidget()
            lay = QVBoxLayout(w)
            lay.addWidget(QLabel(f"Task '{ti.definition_id}' is not implemented yet."))

        if isinstance(w, (ConcreteCheckWidget, ShearSlabWidget)):
            w.changed.connect(lambda: self._refresh_workspace_status(ws))
        idx = ws.ui.task_tabs.addTab(w, ti.title)
        ws.ui.task_tabs.setTabToolTip(idx, ti.title)
        ws.ui.task_tabs.widget(idx).setProperty("task_id", task_instance_id)
        ws.task_tab_by_id[task_instance_id] = idx
        ws.ui.task_tabs.setCurrentIndex(idx)
        self._update_task_tab_mobility(ws)

    def on_task_tab_close(self, index: int):
        task_tabs = self.sender()
        if not isinstance(task_tabs, QTabWidget):
            return
        ws = self._workspace_for_task_tabs(task_tabs)
        if not ws:
            return

        widget = ws.ui.task_tabs.widget(index)
        ws.ui.task_tabs.removeTab(index)
        if widget:
            widget.deleteLater()

        self._rebuild_task_tab_index(ws)
        self._update_task_tab_mobility(ws)

    def on_task_tab_moved(self, _from: int, _to: int):
        task_tabs = self.sender()
        if not isinstance(task_tabs, QTabBar):
            return
        parent_tabs = task_tabs.parent()
        if not isinstance(parent_tabs, QTabWidget):
            return
        ws = self._workspace_for_task_tabs(parent_tabs)
        if ws:
            self._rebuild_task_tab_index(ws)

    def _rebuild_task_tab_index(self, ws: WorkspaceProject):
        remapped: dict[str, int] = {}
        remapped_fixed: dict[str, int] = {}
        for i in range(ws.ui.task_tabs.count()):
            widget = ws.ui.task_tabs.widget(i)
            task_id = widget.property("task_id") if widget is not None else None
            if isinstance(task_id, str) and task_id:
                remapped[task_id] = i
            fixed_id = widget.property("fixed_id") if widget is not None else None
            if isinstance(fixed_id, str) and fixed_id:
                remapped_fixed[fixed_id] = i
        ws.task_tab_by_id = remapped
        ws.fixed_tab_by_id = remapped_fixed

    def on_task_tab_changed(self, index: int):
        task_tabs = self.sender()
        if not isinstance(task_tabs, QTabWidget):
            return
        ws = self._workspace_for_task_tabs(task_tabs)
        if index < 0 or not ws:
            return
        current_widget = ws.ui.task_tabs.widget(index)
        if current_widget is not None:
            fixed_id = current_widget.property("fixed_id")
            if isinstance(fixed_id, str) and fixed_id:
                root = ws.ui.tree.invisibleRootItem()
                for i in range(root.childCount()):
                    group = root.child(i)
                    for j in range(group.childCount()):
                        child = group.child(j)
                        kind, obj_id = child.data(0, Qt.UserRole) or (None, None)
                        if kind == "fixed" and obj_id == fixed_id:
                            ws.ui.tree.setCurrentItem(child)
                            return

        task_id = current_widget.property("task_id") if current_widget is not None else None
        if not task_id:
            return

        root = ws.ui.tree.invisibleRootItem()
        for i in range(root.childCount()):
            group = root.child(i)
            for j in range(group.childCount()):
                child = group.child(j)
                kind, obj_id = child.data(0, Qt.UserRole) or (None, None)
                if kind == "task" and obj_id == task_id:
                    ws.ui.tree.setCurrentItem(child)
                    return

    def _update_metadata(self, ws: WorkspaceProject, metadata: dict[str, str]):
        project = ws.project
        if metadata["name"]:
            project.name = metadata["name"]
        project.author = metadata["author"]
        project.company_logo_path = metadata["company_logo_path"]
        project.reference = metadata["reference"]
        project.revision = metadata["revision"]
        project.client = metadata["client"]
        project.report_notes = metadata["report_notes"]
        self._refresh_workspace_status(ws)

    def _apply_project_info(self, ws: WorkspaceProject, path_raw: str, metadata: dict[str, str]):
        if not metadata["name"]:
            QMessageBox.warning(self, "Podatki o projektu", "Vnesi naziv projekta.")
            return
        if not path_raw:
            QMessageBox.warning(self, "Podatki o projektu", "Izberi mapo projekta.")
            return

        old_dir = ws.project_dir
        new_dir = Path(path_raw).expanduser()
        try:
            old_resolved = old_dir.resolve()
            new_resolved = new_dir.resolve(strict=False)
        except Exception as ex:
            QMessageBox.critical(self, "Podatki o projektu", f"Pot do mape ni veljavna.\n\n{ex}")
            return

        if old_resolved != new_resolved:
            if new_dir.exists() or new_resolved.is_relative_to(old_resolved):
                QMessageBox.warning(
                    self,
                    "Podatki o projektu",
                    f"Ciljna mapa že obstaja ali je znotraj trenutne mape.\n{new_dir}\n\nIzberi pot do nove mape.",
                )
                return
            logo = metadata["company_logo_path"]
            if logo and Path(logo).is_absolute():
                try:
                    relative_logo = Path(logo).resolve().relative_to(old_resolved)
                except (OSError, ValueError):
                    pass
                else:
                    metadata = metadata | {"company_logo_path": str(relative_logo)}
            self._update_metadata(ws, metadata)
            if not self._save_workspace(ws):
                return
            try:
                new_resolved.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(old_resolved), str(new_resolved))
            except Exception as ex:
                QMessageBox.critical(
                    self,
                    "Podatki o projektu",
                    f"Mape projekta ni mogoče premakniti.\n{old_dir}\n→ {new_dir}\n\n{ex}",
                )
                return
            ws.project_dir = new_resolved
            if (profile := self._project_profile(ws)) is not None:
                profile.path_edit.setText(str(new_resolved))
                profile.logo_edit.setText(ws.project.company_logo_path)
            self.recent_projects = [
                new_resolved if p.resolve() == old_resolved else p for p in self.recent_projects
            ]
            self._push_recent_project(new_resolved)

        self._update_metadata(ws, metadata)
        self._save_workspace(ws)

    def export_report(self):
        ws = self._current_workspace()
        if not ws:
            QMessageBox.information(self, "BetonCheck", "Najprej odpri projekt.")
            return

        self.export_workspace_report(ws)

    def export_workspace_report(self, ws: WorkspaceProject | None):
        if ws is None:
            return
        report_parts = ["Porocilo-BetonCheck", export_label(ws.project.reference), export_label(ws.project.revision, 40)]
        filename = "-".join(filter(None, report_parts)) + ".pdf"
        out = choose_export_path(ws.ui.tree, "Shrani PDF-poročilo", str(ws.project_dir / filename),
                                 ".pdf", "PDF (*.pdf)")
        if out is None:
            return

        if not self._save_workspace(ws):
            return
        try:
            report_project = prepare_report(ws.project.to_dict(), ws.project_dir,
                                            sketches=self.include_report_sketches, detailed=self.detailed_pdf_report)
            build_project_report_pdf(out, report_project, include_sketches=report_project["report_sketches"])
            QMessageBox.information(self, "BetonCheck", "PDF-poročilo je shranjeno.")
        except PermissionError:
            QMessageBox.critical(
                self, "Izvoz PDF-ja",
                "PDF-ja ni mogoče zapisati. Zaprite datoteko, če je odprta, ali izberite drugo ime oziroma mapo.",
            )
        except Exception as ex:
            QMessageBox.critical(self, "Izvoz PDF-ja", f"Izvoz PDF-ja ni uspel.\n{ex}")



