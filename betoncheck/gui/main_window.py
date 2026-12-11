from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
import json
from hashlib import sha256
from pathlib import Path
import re
from typing import Optional
from uuid import uuid4

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QSize, QThreadPool, Qt, Signal, Slot, QTimer, QUrl
from PySide6.QtGui import QAction, QActionGroup, QCursor, QDesktopServices, QGuiApplication, QIcon, QKeySequence, QPainter, QPen, QShortcut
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
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QTabBar,
    QTabWidget,
    QToolBar,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from betoncheck.gui.ui_language import install_language, localize, localize_row, localize_tab, refresh_localized
from betoncheck.localization import LANGUAGES, language_code, tr
from betoncheck.core.models import (
    BACKUP_DIRECTORY, PROJECT_EXTENSION, Element, Project, ProjectSaveConflict, TaskInstance,
    load_project_snapshot, project_file_revision, project_path, recover_project_snapshot, save_project,
    project_document_name, valid_project_name, write_json_atomically,
)
from betoncheck.core.project_files import copy_project_workspace, move_project_workspace
from betoncheck.gui.batch_calculation import BatchCalculationDialog
from betoncheck.gui.commands import bind_shortcut, menu_command
from betoncheck.gui.concrete_check_widget import ConcreteCheckWidget
from betoncheck.gui.drawing_workspace import DEFAULT_INSPECTOR_SHARE
from betoncheck.gui.diagnostics_dialog import DiagnosticsDialog
from betoncheck.gui.export_file import available_export_path, choose_export_path, export_label
from betoncheck.gui.form_layout import configure_form
from betoncheck.gui.project_info import ProjectInfoWidget
from betoncheck.gui.results_overview import ResultsOverview, search_text
from betoncheck.gui.shear_slab_widget import ShearSlabWidget
from betoncheck.gui.table_layout import WrappedTreeLabels
from betoncheck.gui.styling import UI_METRICS, apply_application_style
from betoncheck.gui.window_layout import (
    AdaptiveRow, FrameResize, ProjectPage, TabActionSpace, WorkspaceTabs, fit_window, saved_bounds, size_dialog,
)
from betoncheck.gui.workspace_icons import brand_icon, task_icon, workspace_icon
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
    move_started = Signal()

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
        localize(self._min_btn, "Pomanjšaj", "setAccessibleName")
        self._min_btn.clicked.connect(self._window.showMinimized)
        self._right_layout.addWidget(self._min_btn)

        self._max_btn = TitleBarControlButton("max", self)
        self._max_btn.setObjectName("titleBarControl")
        self._max_btn.setFixedSize(46, 30)
        localize(self._max_btn, lambda: tr("Obnovi velikost" if window.isMaximized() else "Povečaj okno"),
                 "setAccessibleName")
        self._max_btn.clicked.connect(self._toggle_max_restore)
        self._right_layout.addWidget(self._max_btn)

        self._close_btn = TitleBarControlButton("close", self)
        self._close_btn.setObjectName("titleBarClose")
        self._close_btn.setFixedSize(46, 30)
        localize(self._close_btn, "Zapri", "setAccessibleName")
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
            self.move_started.emit()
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
    last_pdf: Path | None = None
    save_timer: QTimer | None = None
    save_error: str = ""

    @property
    def dirty(self) -> bool:
        return self.project.to_dict() != self.saved_data


class DetachableTabBar(QTabBar):
    detach_requested = Signal(int, QPoint, QPoint)
    layout_changed = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._drag_start_pos = None
        self._drag_index = -1

    def tabLayoutChange(self):
        super().tabLayoutChange()
        self.layout_changed.emit()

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
        self._dock_on_move = False
        self.confirm_close = None
        self.setWindowTitle(f"BetonCheck - {title}")
        size_dialog(self, 1220, 760)
        self._content = content

        self._title_bar = CustomTitleBar(self, self.windowTitle())
        self._title_bar.move_started.connect(self._arm_docking)
        self.setMenuWidget(self._title_bar)

        host = QWidget()
        host_layout = QVBoxLayout(host)
        host_layout.setContentsMargins(8, 8, 8, 8)
        host_layout.setSpacing(6)
        host_layout.addWidget(self._content, 1)
        self.setCentralWidget(host)
        self.frame_resize = FrameResize(self)
        self.frame_resize.started.connect(self._disarm_docking)

        self._dock_btn = QToolButton(self._title_bar)
        self._dock_btn.setObjectName("dockBackButton")
        self._dock_btn.setAutoRaise(True)
        self._dock_btn.setFixedSize(22, 22)
        localize(self._dock_btn, "Vrni v glavno okno", "setToolTip")
        self._dock_btn.clicked.connect(self.request_dock)
        self._title_bar.add_right_widget(self._dock_btn)
        assets_dir = Path(__file__).resolve().parent / "assets"
        self._dock_btn.setIcon(QIcon(str(assets_dir / "dock_back.svg")))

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
        if self._dock_in_progress or not self._dock_on_move:
            return
        if parent.is_point_over_workspace_tabbar(QCursor.pos()):
            self.request_dock()

    def _arm_docking(self):
        self._dock_on_move = True

    def _disarm_docking(self):
        self._dock_on_move = False

class NewProjectDialog(QDialog):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        localize(self, "Nov projekt", "setWindowTitle")
        size_dialog(self, 560, 170)

        root = QVBoxLayout(self)
        form = QFormLayout()
        configure_form(form)

        self.name_edit = QLineEdit()
        self.name_edit.setMaximumWidth(330)
        localize(self.name_edit, "npr. Poslovna stavba", "setPlaceholderText")
        localize_row(form, "Naziv projekta", self.name_edit)

        path_row = QHBoxLayout()
        self.path_edit = QLineEdit()
        localize(self.path_edit, "Izberi ali vnesi nadrejeno mapo", "setPlaceholderText")
        browse_btn = localize(QPushButton(""), "Izberi …")
        browse_btn.clicked.connect(self.browse_path)
        path_row.addWidget(self.path_edit, 1)
        path_row.addWidget(browse_btn, 0)
        localize_row(form, "Nadrejena mapa", path_row)

        root.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText(tr("Ustvari projekt"))
        buttons.button(QDialogButtonBox.Cancel).setText(tr("Prekliči"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def browse_path(self):
        d = QFileDialog.getExistingDirectory(self, tr("Izberi nadrejeno mapo"))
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
        self.setAcceptDrops(True)
        self._maximize_on_first_show = True
        self._startup_monitor_applied = False
        self.startup_monitor_id = "primary"
        self.window_layout: dict = {}
        self.navigator_width = 218
        self.inspector_width = 0
        self.inspector_share = DEFAULT_INSPECTOR_SHARE
        self.table_widths = {}
        self.report_pane_widths = (235, 190)
        self.navigator_visible = True
        self._startup_monitor_changed = False
        self._monitor_action_group: Optional[QActionGroup] = None
        self.default_project_root: Optional[Path] = None
        self.include_report_sketches = True
        self.detailed_pdf_report = False
        self.recent_projects: list[Path] = []
        self.last_session: list[dict] = []
        self.last_active_project = ""
        self._copied_control: TaskInstance | None = None
        self.ui_language = "sl"
        self._closing_application = False
        self._report_exports: dict[Path, WorkspaceProject] = {}
        self._load_ui_settings()
        install_language(self.ui_language)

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
        self.workspace_tabs = WorkspaceTabs()
        self.workspace_tabs.setObjectName("workspaceTabs")
        workspace_bar = DetachableTabBar(self.workspace_tabs)
        workspace_bar.detach_requested.connect(self.on_workspace_tab_detach_requested)
        self.workspace_tabs.setTabBar(workspace_bar)
        self.workspace_tabs.setTabsClosable(True)
        self.workspace_tabs.tabBar().setExpanding(False)
        self.workspace_tabs.tabBar().setElideMode(Qt.ElideRight)
        self.workspace_tabs.setMovable(True)
        self.workspace_tabs.tabCloseRequested.connect(self.on_workspace_tab_close)
        workspace_bar.setContextMenuPolicy(Qt.CustomContextMenu)
        workspace_bar.customContextMenuRequested.connect(self._show_workspace_tab_context)
        bind_shortcut(workspace_bar, "F2", lambda: self._begin_workspace_tab_inline_rename(workspace_bar.currentIndex()))
        self.workspace_tabs.tabBarDoubleClicked.connect(self.on_workspace_tab_double_click)
        self.new_project_pane_btn = QToolButton(self.workspace_tabs)
        self.new_project_pane_btn.setObjectName("panePlusButton")
        self.new_project_pane_btn.setCursor(Qt.PointingHandCursor)
        self.new_project_pane_btn.setIcon(workspace_icon("plus"))
        self.new_project_pane_btn.setIconSize(QSize(20, 20))
        localize(self.new_project_pane_btn, "Levi klik odpre nov projekt. Desni klik odpre meni projektov.", "setToolTip")
        localize(self.new_project_pane_btn, "Nov ali obstoječi projekt", "setAccessibleName")
        self.project_tab_menu = QMenu(self.new_project_pane_btn)
        self.project_tab_menu.setObjectName("projectTabMenu")
        new_project_action = localize(self.project_tab_menu.addAction(workspace_icon("add"), ""), "Nov projekt")
        new_project_action.triggered.connect(self._new_project_from_tab_bar)
        open_project_action = localize(self.project_tab_menu.addAction(workspace_icon("open"), ""), "Odpri obstoječi projekt")
        open_project_action.triggered.connect(self.open_project)
        self.new_project_pane_btn.clicked.connect(self._new_project_from_tab_bar)
        self.new_project_pane_btn.setContextMenuPolicy(Qt.CustomContextMenu)
        self.new_project_pane_btn.customContextMenuRequested.connect(self._show_project_tab_menu)
        self._plus_space = TabActionSpace(self.workspace_tabs)
        self.workspace_tabs.setCornerWidget(self._plus_space, Qt.TopRightCorner)
        self.dock_all_btn = QToolButton(self.app_menu_bar)
        self.dock_all_btn.setObjectName("dockAllButton")
        self.dock_all_btn.setAutoRaise(True)
        self.dock_all_btn.setIcon(QIcon(str(Path(__file__).resolve().parent / "assets" / "dock_all.svg")))
        self.dock_all_btn.setFixedSize(22, 22)
        localize(self.dock_all_btn, "Vrni vse projekte v glavno okno", "setToolTip")
        self.dock_all_btn.setCursor(Qt.PointingHandCursor)
        self.dock_all_btn.setVisible(False)
        self.dock_all_btn.clicked.connect(self.dock_all_tabs)
        self.app_menu_bar.setCornerWidget(self.dock_all_btn, Qt.TopRightCorner)
        self._tab_rename_editor: Optional[QLineEdit] = None
        self._tab_rename_index: int = -1
        self._tab_rename_old_name: str = ""
        self.workspace_tabs.tabBar().installEventFilter(self)
        self.workspace_tabs.tabBar().tabMoved.connect(lambda *_: self._position_tabbar_buttons())
        workspace_bar.layout_changed.connect(self._position_tabbar_buttons, Qt.QueuedConnection)
        self.setCentralWidget(self.workspace_tabs)
        self.frame_resize = FrameResize(self)

        self.start_tab = self._build_start_tab()
        localize_tab(self.workspace_tabs, self.start_tab, "Začetek", workspace_icon("home"))
        self.refresh_recent_list()

        self.detached_workspace_tabs: dict[QWidget, DetachedWorkspaceWindow] = {}

        self._make_actions()
        apply_application_style(QApplication.instance())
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
        self._rename_project(ws, new_name)

    def _position_tabbar_buttons(self):
        bar = self.workspace_tabs.tabBar()
        last_tab_index = self.workspace_tabs.count() - 1
        size = max(32, bar.tabRect(last_tab_index).height())
        if self.new_project_pane_btn.width() != size:
            self.new_project_pane_btn.setFixedSize(size, size)
            self._plus_space.setFixedSize(size + 2, size)
        if last_tab_index >= 0:
            last_rect = bar.tabRect(last_tab_index)
            x = bar.x() + last_rect.right() + 1
            if any(button.isVisible() for button in bar.findChildren(QToolButton, options=Qt.FindDirectChildrenOnly)):
                x = bar.geometry().right() + 1
        else:
            x = bar.x()
        x = min(x, self.workspace_tabs.width() - size)

        y = bar.y() + (bar.height() - size) // 2 if last_tab_index >= 0 else self._plus_space.y()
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

        filem = localize(menubar.addMenu(""), "Datoteka", "setTitle")

        a_new = localize(QAction("", self), "Nov projekt")
        a_new.setShortcut(QKeySequence.New)
        a_new.triggered.connect(self.new_project)
        filem.addAction(a_new)

        a_open = localize(QAction("", self), "Odpri projekt …")
        a_open.setShortcut(QKeySequence.Open)
        a_open.triggered.connect(self.open_project)
        filem.addAction(a_open)
        menu_command(filem, "Odpri projektno datoteko …", self.open_project_document)

        a_open_example = localize(QAction("", self), "Projektne predloge")
        a_open_example.triggered.connect(self.open_example)
        filem.addAction(a_open_example)
        restore_session = menu_command(filem, "Obnovi zadnjo delovno sejo", self.restore_last_session)
        filem.aboutToShow.connect(lambda: restore_session.setEnabled(bool(self.last_session)))

        a_save = localize(QAction("", self), "Shrani")
        a_save.setShortcut(QKeySequence.Save)
        a_save.triggered.connect(self.save)
        filem.addAction(a_save)

        a_save_as = localize(QAction("", self), "Shrani kot …")
        a_save_as.setShortcut(QKeySequence.SaveAs)
        a_save_as.triggered.connect(self.save_as)
        filem.addAction(a_save_as)

        close_tab = localize(QAction("", self), "Zapri zavihek")
        close_tab.setShortcut(QKeySequence("Ctrl+W"))
        close_tab.triggered.connect(self._close_current_tab)
        filem.addAction(close_tab)
        for keys, direction in (("Ctrl+Tab", 1), ("Ctrl+Shift+Tab", -1)):
            bind_shortcut(self, keys, lambda step=direction: self._cycle_project_tabs(step), context=Qt.WindowShortcut)
        find = localize(QAction("", self), "Poišči v projektu")
        find.setShortcut(QKeySequence.Find)
        find.triggered.connect(lambda: self._find_workspace_element(self._current_workspace()))
        filem.addAction(find)
        report_menu = localize(filem.addMenu(""), "Poročilo PDF", "setTitle")
        report_export = localize(QAction("", self), "Izvozi PDF")
        report_export.setShortcut(QKeySequence("Ctrl+Shift+P"))
        report_export.triggered.connect(lambda: self.export_workspace_report(self._current_workspace()))
        self.addAction(report_export)
        report_menu.addAction(report_export)
        self.workspace_tabs.currentChanged.connect(lambda _: report_export.setEnabled(self._current_workspace() is not None))
        report_export.setEnabled(self._current_workspace() is not None)
        last_pdf = menu_command(report_menu, "Odpri zadnje poročilo", lambda: self._open_last_pdf(self._current_workspace()))
        folder = menu_command(report_menu, "Odpri mapo zadnjega poročila", lambda: self._open_last_pdf(self._current_workspace(), folder=True))
        report_menu.aboutToShow.connect(lambda: self._update_report_menu(report_export, last_pdf, folder))

        filem.addSeparator()

        a_exit = localize(QAction("", self), "Zapri program")
        a_exit.triggered.connect(self.close)
        filem.addAction(a_exit)

        settingsm = localize(menubar.addMenu(""), "Nastavitve", "setTitle")
        self._build_settings_menu(settingsm)

        aboutm = localize(menubar.addMenu(""), "O programu", "setTitle")

        a_about_program = localize(QAction("", self), "Program")
        a_about_program.triggered.connect(self.show_program_info)
        aboutm.addAction(a_about_program)

        a_version = localize(QAction("", self), "Različica programa")
        a_version.triggered.connect(self.show_version_info)
        aboutm.addAction(a_version)
        self.license_action = localize(QAction("", self), "Licenca")
        aboutm.addAction(self.license_action)

    def _build_settings_menu(self, menu: QMenu):
        language_menu = localize(menu.addMenu(""), "Jezik", "setTitle")
        language_actions = QActionGroup(language_menu)
        language_actions.setExclusive(True)
        self.language_actions = {}
        for code, label in LANGUAGES:
            action = language_menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(self.ui_language == code)
            language_actions.addAction(action)
            self.language_actions[code] = action
            action.triggered.connect(lambda checked, code=code: self.set_interface_language(code) if checked else None)
        display_menu = localize(menu.addMenu(""), "Prikaz", "setTitle")

        monitor_menu = localize(display_menu.addMenu(""), "Monitor", "setTitle")
        monitor_menu.aboutToShow.connect(self._rebuild_monitor_menu)
        self._monitor_menu = monitor_menu
        self._rebuild_monitor_menu()

        self.show_start_tab_action = localize(QAction("", self), "Prikaži začetni zavihek")
        self.show_start_tab_action.setCheckable(True)
        self.show_start_tab_action.setChecked(True)
        self.show_start_tab_action.toggled.connect(self.toggle_start_tab)
        display_menu.addAction(self.show_start_tab_action)

        project_path_action = localize(QAction("", self), "Privzeta mapa projektov …")
        project_path_action.triggered.connect(self.set_default_project_root)
        menu.addAction(project_path_action)

        report_menu = localize(menu.addMenu(""), "Poročilo PDF", "setTitle")
        self.include_sketches_action = localize(QAction("", self), "Vključi skice elementov")
        self.include_sketches_action.setCheckable(True)
        self.include_sketches_action.setChecked(self.include_report_sketches)
        self.include_sketches_action.toggled.connect(self.set_report_sketches)
        report_menu.addAction(self.include_sketches_action)
        detailed_action = localize(QAction("", self), "Podrobni računski postopek")
        detailed_action.setCheckable(True)
        detailed_action.setChecked(self.detailed_pdf_report)
        localize(detailed_action, "Vključi vse vmesne vrednosti in enačbe v PDF", "setToolTip")
        detailed_action.toggled.connect(self.set_detailed_pdf_report)
        report_menu.addAction(detailed_action)

    def set_interface_language(self, language: str):
        language = language_code(language)
        if self.ui_language == language:
            return
        self.ui_language = language
        self.language_actions[language].setChecked(True)
        install_language(language)
        refresh_localized(self)
        for workspace in self.workspace_projects.values():
            self.retranslate_workspace(workspace)
        self._position_tabbar_buttons()
        self._save_ui_settings()

    def retranslate_workspace(self, workspace):
        labels = {"system": "Projekt", "checks": "Kontrole", "results": "Rezultati",
                  "project_info": "Podatki o projektu", "report_editor": "Urejevalnik poročila",
                  "results_overview": "Pregled kontrol"}
        titles = {task.id: task.title for task in workspace.project.tasks}
        root = workspace.ui.tree.invisibleRootItem()
        for index in range(root.childCount()):
            group = root.child(index)
            for item in (group, *(group.child(row) for row in range(group.childCount()))):
                kind, identifier = item.data(0, Qt.UserRole)
                if title := (titles if kind == "task" else labels).get(identifier):
                    item.setText(0, tr(title))
                    item.setToolTip(0, tr(title))
        self._refresh_workspace_status(workspace)

    def set_detailed_pdf_report(self, enabled: bool):
        self.detailed_pdf_report = enabled
        self._save_ui_settings()

    def set_report_sketches(self, enabled: bool):
        self.include_report_sketches = enabled
        self._save_ui_settings()

    def set_default_project_root(self):
        d = QFileDialog.getExistingDirectory(self, tr("Izberi privzeto mapo projektov"))
        if not d:
            return
        self.default_project_root = Path(d).expanduser().resolve()
        self._save_ui_settings()
        QMessageBox.information(
            self,
            "BetonCheck",
            tr(f"Privzeta mapa projektov\n{self.default_project_root}\n\nProgram bo v njej samodejno ustvaril mape novih projektov."),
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
        self.ui_language = language_code(data.get("language"))
        if isinstance(data.get("include_report_sketches"), bool):
            self.include_report_sketches = data["include_report_sketches"]
        if isinstance(data.get("detailed_pdf_report"), bool):
            self.detailed_pdf_report = data["detailed_pdf_report"]
        recent = data.get("recent_projects")
        if isinstance(recent, list):
            self.recent_projects = [Path(path) for path in recent if isinstance(path, str) and path][:10]
        if isinstance(session := data.get("last_session"), list):
            self.last_session = [record for record in session if isinstance(record, dict) and isinstance(record.get("path"), str)]
        if isinstance(active := data.get("last_active_project"), str):
            self.last_active_project = active
        monitor_id = data.get("startup_monitor")
        if isinstance(monitor_id, str) and monitor_id.strip():
            self.startup_monitor_id = monitor_id
        window_layout = data.get("window_layout")
        if isinstance(window_layout, dict):
            self.window_layout = window_layout
        navigator_width = data.get("navigator_width")
        if type(navigator_width) is int and 140 <= navigator_width <= 1600:
            self.navigator_width = navigator_width
        inspector_width = data.get("inspector_width")
        if type(inspector_width) is int and 250 <= inspector_width <= 1600:
            self.inspector_width = inspector_width
        if type(share := data.get("inspector_share")) in (int, float) and 0.1 <= share <= 0.95:
            self.inspector_share = float(share)
        if isinstance(width_settings := data.get("table_widths"), dict):
            self.table_widths = width_settings
        widths = data.get("report_pane_widths")
        if isinstance(widths, list) and len(widths) == 2 and all(type(width) is int and 100 <= width <= 1600 for width in widths):
            self.report_pane_widths = tuple(widths)
        if isinstance(data.get("navigator_visible"), bool):
            self.navigator_visible = data["navigator_visible"]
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
            "include_report_sketches": self.include_report_sketches,
            "detailed_pdf_report": self.detailed_pdf_report,
            "recent_projects": [str(path) for path in self.recent_projects],
            "last_session": self.last_session,
            "last_active_project": self.last_active_project,
            "language": self.ui_language,
            "window_layout": self.window_layout,
            "navigator_width": self.navigator_width,
            "inspector_width": self.inspector_width,
            "inspector_share": self.inspector_share,
            "table_widths": self.table_widths,
            "report_pane_widths": list(self.report_pane_widths),
            "navigator_visible": self.navigator_visible,
        }
        try:
            write_json_atomically(self._ui_settings_file(), data)
        except OSError:
            self.statusBar().showMessage(tr("Nastavitev ni bilo mogoče shraniti."), 4000)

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
            primary_action = localize(QAction("", self), "Glavni zaslon")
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
        self._startup_monitor_changed = True
        self.window_layout.pop("bounds", None)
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
        screen_name = self.startup_monitor_id.partition("|")[0]
        named = [screen for screen in screens if screen.name() == screen_name]
        if len(named) == 1:
            return named[0]
        return QGuiApplication.primaryScreen() or screens[0]

    def _apply_startup_monitor(self):
        target_screen = self._resolve_startup_screen()
        if target_screen is None:
            return
        screens = QGuiApplication.screens()
        preferred = target_screen.availableGeometry()
        saved = saved_bounds(self.window_layout.get("bounds"))
        bounds = fit_window(saved, [screen.availableGeometry() for screen in screens], preferred)
        actual = next((screen for screen in screens if screen.availableGeometry().contains(bounds.center())), target_screen)
        wh = self.windowHandle()
        if wh is not None and wh.screen() is not actual:
            wh.setScreen(actual)
        self.setGeometry(bounds)
        maximize = self.window_layout.get("maximized")
        if isinstance(maximize, bool):
            self._maximize_on_first_show = maximize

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
    def _workspace_command(toolbar, name, icon_name, callback=None, tooltip=None) -> QAction:
        action = localize(toolbar.addAction(workspace_icon(icon_name), ""), name)
        localize(action, tooltip or name, "setToolTip")
        if callback is not None:
            action.triggered.connect(callback)
        toolbar.widgetForAction(action).setObjectName("workspaceCommand")
        return action

    def _build_start_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = QWidget()
        scroll.setWidget(page)
        root = QVBoxLayout(page)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(16)

        header = QHBoxLayout()
        heading = localize(QLabel(""), "Začetek")
        heading.setObjectName("startTitle")
        header.addWidget(heading, 1)
        for text, icon_name, callback in (
            ("Nov projekt", "add", self.new_project), ("Odpri projekt", "open", self.open_project),
        ):
            button = localize(QPushButton(), text)
            button.setIcon(workspace_icon(icon_name))
            button.setObjectName("primaryButton" if icon_name == "add" else "secondaryButton")
            button.clicked.connect(callback)
            header.addWidget(button)
        root.addLayout(header)

        recent_panel = QWidget()
        recent_panel.setObjectName("landingPanel")
        recent_panel.setMaximumWidth(UI_METRICS["side_panel_content_width"])
        recent_layout = QVBoxLayout(recent_panel)
        recent_layout.setContentsMargins(12, 12, 12, 12)
        recent_title = localize(QLabel(""), "Nedavni projekti")
        recent_title.setObjectName("sectionTitle")
        recent_layout.addWidget(recent_title)
        self.recent_list = QListWidget()
        self.recent_list.setObjectName("recentList")
        self.recent_list.setAlternatingRowColors(True)
        self.recent_list.itemActivated.connect(self.open_recent_project)
        recent_layout.addWidget(self.recent_list, 1)
        self.recent_empty = localize(QLabel(""), "Odprti projekti se prikažejo tukaj.")
        self.recent_empty.setObjectName("mutedLabel")
        self.recent_empty.setWordWrap(True)
        recent_layout.addWidget(self.recent_empty)
        recent_layout.addStretch(0)

        templates = QWidget()
        templates.setObjectName("landingPanel")
        templates.setMaximumWidth(880)
        layout = QVBoxLayout(templates)
        layout.setContentsMargins(14, 12, 14, 14)
        title = localize(QLabel(""), "Projektne predloge")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)
        grid = QGridLayout()
        grid.setSpacing(9)
        examples = (
            ("AB nosilec", "beam", ("ec0_combinations", "uls_reinforcement", "uls_shear_detail", "sls_rect", "sls_deflection")),
            ("AB steber", "column", ("ec2_column_second_order", "ec2_rect_uls", "ec2_anchorage")),
            ("Plošča in preboj", "punch", ("rc_slab_flexure", "ec2_strip_shear", "ec2_punching_links", "ec2_strip_steel_min")),
            ("Detajliranje", "rebar", ("ec2_cover", "ec2_anchorage", "ec2_wall_detail", "ec2_local_bearing")),
        )
        definitions = all_tasks()
        for index, (name, icon_name, task_ids) in enumerate(examples):
            button = QToolButton()
            button.setObjectName("templateTile")
            localize(button, name)
            button.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            button.setIcon(workspace_icon(icon_name))
            button.setIconSize(QSize(39, 39))
            button.setMinimumSize(125, 92)
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            localize(button, lambda ids=task_ids: "\n".join(tr(definitions[key].meta.name) for key in ids), "setToolTip")
            button.clicked.connect(lambda _checked, ids=task_ids: self.new_project_with_tasks(ids))
            grid.addWidget(button, index // 2, index % 2)
        layout.addLayout(grid)
        layout.addStretch(1)
        panels = AdaptiveRow(templates, recent_panel)
        panels.box.setSpacing(14)
        panels.box.setStretch(0, 1)
        panels.box.setAlignment(templates, Qt.AlignTop)
        panels.box.setAlignment(recent_panel, Qt.AlignTop)
        root.addWidget(panels, 1)
        return scroll

    def _create_project_tab(self) -> tuple[QWidget, ProjectUi]:
        page = ProjectPage()
        root = QVBoxLayout(page)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        ribbon = QToolBar()
        ribbon.setObjectName("commandStrip")
        ribbon.setIconSize(QSize(18, 18))
        ribbon.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        navigation = self._workspace_command(ribbon, "Kazalo", "navigator", tooltip="Prikaži ali skrij kazalo projekta")
        navigation.setCheckable(True)
        navigation.setChecked(self.navigator_visible)
        self._workspace_command(ribbon, "Shrani", "save", lambda: self._save_workspace(self._workspace_for_tab(page)),
                                "Shrani projekt (Ctrl+S)")
        ribbon.addSeparator()
        self._workspace_command(ribbon, "Dodaj kontrolo", "add", lambda: self._add_workspace_task(self._workspace_for_tab(page)))
        self._workspace_command(ribbon, "Pregled kontrol", "chart",
                                lambda: self.open_fixed_page("results_overview", self._workspace_for_tab(page)))
        ribbon.addSeparator()
        self._workspace_command(ribbon, "Uredi poročilo", "detail",
                                lambda: self.open_fixed_page("report_editor", self._workspace_for_tab(page)))
        self._workspace_command(ribbon, "Izvozi PDF", "paper", lambda: self.export_workspace_report(self._workspace_for_tab(page)))
        overflow = ribbon.findChild(QToolButton, "qt_toolbar_ext_button")
        if overflow is not None:
            localize(overflow, "Več ukazov", "setToolTip")
            localize(overflow, "Več ukazov", "setAccessibleName")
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
        nav_title = localize(QLabel(""), "Kazalo projekta")
        nav_title.setObjectName("sectionTitle")
        nav_layout.addWidget(nav_title, 1)
        close_nav = QToolButton()
        close_nav.setObjectName("navigatorClose")
        close_nav.setText("×")
        close_nav.setFixedSize(24, 23)
        localize(close_nav, "Skrij kazalo projekta", "setAccessibleName")
        localize(close_nav, "Skrij kazalo projekta", "setToolTip")
        close_nav.setAutoRaise(True)
        close_nav.clicked.connect(lambda: navigation.setChecked(False))
        nav_layout.addWidget(close_nav)
        left_layout.addWidget(nav_header)

        tree = QTreeWidget()
        tree.setObjectName("projectTree")
        tree.setHeaderLabels([tr("Projekt")])
        tree.setHeaderHidden(True)
        tree.header().setStretchLastSection(True)
        tree.setIndentation(14)
        WrappedTreeLabels(tree)
        tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        tree.setContextMenuPolicy(Qt.CustomContextMenu)
        tree.itemSelectionChanged.connect(self.on_tree_select)
        left_layout.addWidget(tree, 1)

        control_options = localize(QPushButton(""), "Možnosti kontrole")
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
        bind_shortcut(tree, "F2", lambda: self._rename_selected_control(page, tree.currentItem()))
        bind_shortcut(tree, "Delete", lambda: self._act_on_selected_control(page, self._remove_control))
        bind_shortcut(tree, "Ctrl+C", lambda: self._act_on_selected_control(page, self._copy_control))
        bind_shortcut(tree, "Ctrl+V", lambda: self._paste_control(self._workspace_for_tab(page)))

        left.setMinimumWidth(158)
        splitter.addWidget(left)
        navigation.toggled.connect(left.setVisible)
        left.setVisible(self.navigator_visible)

        def remember_visibility(visible):
            if not page.compact:
                self.navigator_visible = visible

        navigation.toggled.connect(remember_visibility)
        page.compact_changed.connect(lambda compact: navigation.setChecked(not compact and self.navigator_visible))

        task_tabs = WorkspaceTabs()
        task_tabs.setObjectName("taskTabs")
        task_tabs.setTabPosition(QTabWidget.South)
        task_tabs.setTabsClosable(True)
        task_tabs.setMovable(True)
        task_tabs.tabBar().setExpanding(False)
        task_tabs.tabBar().setElideMode(Qt.ElideRight)
        task_tabs.tabBar().setUsesScrollButtons(True)
        task_tabs.tabCloseRequested.connect(self.on_task_tab_close)
        task_tabs.currentChanged.connect(self.on_task_tab_changed)
        task_tabs.tabBar().tabMoved.connect(self.on_task_tab_moved)
        splitter.addWidget(task_tabs)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([self.navigator_width, 930])
        splitter.splitterMoved.connect(lambda position, _: setattr(self, "navigator_width", position))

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
        page.short_changed.connect(lambda short: status.setVisible(not short))
        return page, ProjectUi(tree=tree, task_tabs=task_tabs, title=title, save_state=saved)

    def show_program_info(self):
        QMessageBox.information(
            self,
            tr("O programu BetonCheck"),
            tr("BetonCheck\nAvtor: ekipa BetonCheck\nLicenca: MIT"),
        )

    def show_version_info(self):
        QMessageBox.information(self, tr("Različica programa"), tr("Trenutna različica: {version}", version=APP_VERSION))

    def show_diagnostics(self):
        dlg = DiagnosticsDialog(self)
        dlg.exec()

    def toggle_start_tab(self, enabled: bool):
        if enabled:
            if self.workspace_tabs.indexOf(self.start_tab) == -1:
                localize_tab(self.workspace_tabs, self.start_tab, "Začetek", workspace_icon("home"), position=0)
        else:
            idx = self.workspace_tabs.indexOf(self.start_tab)
            if idx >= 0:
                self.workspace_tabs.removeTab(idx)
        self._position_tabbar_buttons()
        self._update_workspace_tab_mobility()

    def on_workspace_tab_close(self, index: int):
        if not 0 <= index < self.workspace_tabs.count():
            return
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

    def _close_current_tab(self):
        if not self._close_focused_task_tab(self._current_workspace()):
            self.on_workspace_tab_close(self.workspace_tabs.currentIndex())

    def _close_focused_task_tab(self, ws):
        focus = QApplication.focusWidget()
        if ws and focus and (focus is ws.ui.task_tabs or ws.ui.task_tabs.isAncestorOf(focus)):
            if ws.ui.task_tabs.currentIndex() >= 0:
                self._close_task_tab(ws, ws.ui.task_tabs.currentIndex())
                return True
        return False

    def _cycle_project_tabs(self, direction):
        tabs = self.workspace_tabs
        if tabs.count() > 1:
            tabs.setCurrentIndex((tabs.currentIndex() + direction) % tabs.count())

    def _find_workspace_element(self, ws):
        if ws:
            self.open_fixed_page("results_overview", ws)
            overview = ws.ui.task_tabs.currentWidget()
            if isinstance(overview, ResultsOverview):
                overview.search.setFocus()
                overview.search.selectAll()

    def _workspace_tab_context(self, tab):
        ws = self._workspace_for_tab(tab)
        menu = QMenu(self.workspace_tabs)
        menu.setObjectName("projectTabMenu")
        menu_command(menu, "Nov projekt", self._new_project_from_tab_bar, icon=workspace_icon("add"), keys="Ctrl+N")
        menu_command(menu, "Odpri projekt …", self.open_project, icon=workspace_icon("open"), keys="Ctrl+O")
        if ws is not None:
            menu.addSeparator()
            menu_command(menu, "Zapri", lambda: self.on_workspace_tab_close(self.workspace_tabs.indexOf(tab)))
            menu.addSeparator()
            menu_command(menu, "Shrani", lambda: self._save_workspace(ws), icon=workspace_icon("save"), keys="Ctrl+S")
            menu_command(menu, "Shrani kot …", lambda: self._save_workspace_as(ws), keys="Ctrl+Shift+S")
            menu.addSeparator()
            menu_command(menu, "Odpri mapo projekta", lambda: self._open_local_path(ws.project_dir))
            menu_command(menu, "Premakni mapo projekta …", lambda: self._choose_project_destination(ws))
            if ws.project.auto_named_folder and ws.project.name != ws.project_dir.name:
                menu_command(menu, "Uskladi ime mape z nazivom projekta", lambda: self._move_project_directory(
                    ws, ws.project_dir.parent / ws.project.name, keep_generated_name=True))
            menu_command(menu, "Kopiraj celotno pot projektne datoteke", lambda: self._copy_project_path(ws))
            menu_command(menu, "Dodaj priloge …", lambda: self._add_project_attachments(ws))
            if (ws.project_dir / "Priloge").is_dir():
                menu_command(menu, "Odpri priloge", lambda: self._open_local_path(ws.project_dir / "Priloge"))
        return menu

    def _show_workspace_tab_context(self, position):
        bar = self.workspace_tabs.tabBar()
        tab = self.workspace_tabs.widget(bar.tabAt(position))
        if tab is not None:
            menu = self._workspace_tab_context(tab)
            menu.exec(bar.mapToGlobal(position))
            menu.deleteLater()

    def _open_local_path(self, path):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.statusBar().showMessage(tr("Poti ni mogoče odpreti."), 5000)

    def _copy_project_path(self, ws):
        try:
            document = project_path(ws.project_dir.resolve())
        except (OSError, ValueError) as error:
            self.statusBar().showMessage(tr(str(error)), 6000)
            return
        QApplication.clipboard().setText(str(document))
        self.statusBar().showMessage(tr("Pot projekta je kopirana."), 4000)

    def _add_project_attachments(self, ws):
        selected, _ = QFileDialog.getOpenFileNames(self._report_export_window(ws), tr("Dodaj priloge …"), str(ws.project_dir))
        if selected:
            ws.project.attachments.extend(path for path in selected if path not in ws.project.attachments)
            self._refresh_workspace_status(ws)

    def _update_report_menu(self, export, last_pdf, folder):
        ws = self._current_workspace()
        path = ws.last_pdf if ws else None
        export.setEnabled(ws is not None)
        last_pdf.setEnabled(bool(path and path.is_file()))
        folder.setEnabled(bool(path and path.parent.is_dir()))

    def _open_last_pdf(self, ws, *, folder=False):
        if ws and ws.last_pdf:
            self._open_local_path(ws.last_pdf.parent if folder else ws.last_pdf)

    def closeEvent(self, event):
        if self._report_exports:
            self.statusBar().showMessage(tr("Počakajte, da se izvoz PDF-ja zaključi."), 6000)
            event.ignore()
            return
        for ws in list(self.workspace_projects.values()):
            if not self._confirm_close(ws):
                event.ignore()
                return
        self._closing_application = True
        self._remember_session()
        bounds = self.normalGeometry() if self.isMaximized() or self.isMinimized() else self.geometry()
        if bounds.isValid() and not self._startup_monitor_changed:
            self.window_layout["bounds"] = list(bounds.getRect())
        self.window_layout["maximized"] = bool(self.windowState() & Qt.WindowMaximized)
        self._save_ui_settings()
        event.accept()

    @staticmethod
    def _dropped_project_paths(event):
        paths = []
        for url in event.mimeData().urls():
            if not url.isLocalFile():
                continue
            path = Path(url.toLocalFile())
            try:
                document = project_path(path)
            except (OSError, ValueError):
                continue
            if document.is_file() and document.parent.name != BACKUP_DIRECTORY and document not in paths:
                paths.append(document)
        return paths

    def dragEnterEvent(self, event):
        if self._dropped_project_paths(event):
            event.setDropAction(Qt.CopyAction)
            event.accept()
        else:
            super().dragEnterEvent(event)

    def dropEvent(self, event):
        paths = self._dropped_project_paths(event)
        if paths:
            for path in paths:
                self._open_project_path(path)
            event.setDropAction(Qt.CopyAction)
            event.accept()
        else:
            super().dropEvent(event)

    @staticmethod
    def _session_tab_key(page):
        if page is not None:
            return page.property("task_id") or page.property("fixed_id")
        return None

    def _remember_session(self):
        pages = [self.workspace_tabs.widget(index) for index in range(self.workspace_tabs.count())]
        pages.extend(self.detached_workspace_tabs)
        session = []
        for page in pages:
            ws = self._workspace_for_tab(page)
            if ws is None:
                continue
            tabs = ws.ui.task_tabs
            session.append({
                "path": str(ws.project_dir),
                "tabs": [self._session_tab_key(tabs.widget(index)) for index in range(tabs.count())],
                "active": self._session_tab_key(tabs.currentWidget()),
            })
        if session:
            self.last_session = session
            active = self._current_workspace()
            self.last_active_project = str(active.project_dir) if active else ""

    def restore_last_session(self):
        skipped = 0
        fixed_pages = {"project_info", "results_overview", "report_editor"}
        for record in self.last_session:
            path = Path(record["path"])
            if not self._open_project_path(path, quiet=True):
                skipped += 1
                continue
            ws = self._workspace_for_tab(self._find_open_project_tab_by_dir(path))
            tabs = record.get("tabs")
            if not isinstance(tabs, list):
                continue
            for key in tabs:
                if not isinstance(key, str):
                    continue
                if key in fixed_pages:
                    self.open_fixed_page(key, ws)
                else:
                    self.open_task(key, ws)
            active = record.get("active")
            for index in range(ws.ui.task_tabs.count()):
                if self._session_tab_key(ws.ui.task_tabs.widget(index)) == active:
                    ws.ui.task_tabs.setCurrentIndex(index)
                    break
        if self.last_active_project:
            self._activate_open_project(Path(self.last_active_project))
        if skipped:
            self.statusBar().showMessage(tr("Pri obnovi seje ni bilo mogoče odpreti projektov: {count}.", count=skipped), 6000)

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
        bind_shortcut(detached, "Ctrl+F", lambda: self._find_workspace_element(ws), context=Qt.WindowShortcut)
        bind_shortcut(detached, "Ctrl+Shift+P", lambda: self.export_workspace_report(ws), context=Qt.WindowShortcut)
        bind_shortcut(detached, "Ctrl+W", lambda: self._close_focused_task_tab(ws) or detached.close(), context=Qt.WindowShortcut)
        detached.dock_requested.connect(self.reattach_workspace_tab)
        detached.close_requested.connect(self.close_detached_workspace_tab)
        if global_pos is not None:
            offset = grab_offset if grab_offset is not None else QPoint(24, 12)
            detached.move(global_pos - offset)
        detached.show()
        if continue_move:
            wh = detached.windowHandle()
            if wh is not None and hasattr(wh, "startSystemMove"):
                detached._arm_docking()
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
        self.workspace_tabs.setTabIcon(idx, workspace_icon("navigator"))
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
            self.workspace_tabs.setTabIcon(idx, workspace_icon("navigator"))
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

    def _activate_open_project(self, project_dir: Path) -> bool:
        tab = self._find_open_project_tab_by_dir(project_dir)
        if tab is None:
            return False
        if detached := self.detached_workspace_tabs.get(tab):
            detached.setWindowState(detached.windowState() & ~Qt.WindowMinimized)
            detached.show()
            detached.raise_()
            detached.activateWindow()
        else:
            self.workspace_tabs.setCurrentWidget(tab)
        return True

    def open_project_in_workspace(self, project_dir: Path, project: Project, disk_revision: str | None = None):
        if self._activate_open_project(project_dir):
            return

        tab, ui = self._create_project_tab()
        ws = WorkspaceProject(project_dir=project_dir, project=project, ui=ui, disk_revision=disk_revision)
        ws.save_timer = QTimer(tab, singleShot=True)
        ws.save_timer.setInterval(750)
        ws.save_timer.timeout.connect(lambda: self._save_workspace(ws, quiet=True))
        ws.saved_data = deepcopy(project.to_dict())
        self.workspace_projects[tab] = ws
        idx = self.workspace_tabs.addTab(tab, project.name)
        self.workspace_tabs.setTabIcon(idx, workspace_icon("navigator"))
        self._refresh_workspace_status(ws)
        self.workspace_tabs.setCurrentIndex(idx)

        self.refresh_tree(ws)
        self.open_fixed_page("project_info", ws)
        self._position_tabbar_buttons()
        self._update_workspace_tab_mobility()
        self._update_task_tab_mobility(ws)

    def new_project(self):
        self._new_project_from_tab_bar()

    def _new_project_from_tab_bar(self):
        self.new_project_with_tasks((), show_dialog=True)

    def _show_project_tab_menu(self, _position):
        anchor = self.new_project_pane_btn.rect().bottomLeft() + QPoint(0, 1)
        self.project_tab_menu.popup(self.new_project_pane_btn.mapToGlobal(anchor))

    def new_project_with_tasks(self, task_ids, *, show_dialog=False):
        if self.default_project_root is not None and not show_dialog:
            root = self.default_project_root
            try:
                root.mkdir(parents=True, exist_ok=True)
            except Exception as ex:
                QMessageBox.critical(self, "BetonCheck", tr(f"Privzete mape projektov ni mogoče ustvariti ali odpreti.\n{root}\n\n{ex}"))
                return

            project_name = self._next_auto_project_name(root)
            self.create_project_workspace(root / project_name, project_name, task_ids)
            return

        dlg = NewProjectDialog(self)
        if self.default_project_root is not None:
            dlg.path_edit.setText(str(self.default_project_root))
        if dlg.exec() != QDialog.Accepted:
            return

        project_name, base_path = dlg.get_values()
        if not project_name:
            QMessageBox.warning(self, "BetonCheck", tr("Vnesi naziv projekta."))
            return
        if not base_path:
            QMessageBox.warning(self, "BetonCheck", tr("Vnesi ali izberi nadrejeno mapo."))
            return

        if not valid_project_name(project_name):
            QMessageBox.warning(self, tr("Nov projekt"), tr("Naziv vsebuje znak, ki ga ni mogoče uporabiti v imenu mape."))
            return

        root_path = Path(base_path).expanduser()
        project_dir = root_path / project_name

        if project_dir.exists():
            overwrite = QMessageBox.question(
                self,
                tr("Projekt že obstaja"),
                tr(f"Na tej lokaciji že obstaja projekt.\n{project_dir}\n\nOdpreš obstoječi projekt?"),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if overwrite == QMessageBox.Yes:
                self._open_project_path(project_dir)
            return

        self.create_project_workspace(project_dir, project_name, task_ids)

    def create_project_workspace(self, project_dir: Path, project_name: str, task_ids):
        project = Project(name=project_name, auto_named_folder=project_dir.name == project_name)
        definitions = all_tasks()
        for key in task_ids:
            definition = definitions[key]
            project.tasks.append(TaskInstance(
                definition_id=key, title=definition.meta.name,
                elements=[Element(inputs=definition.default_element_inputs(),
                                  chosen_reinf=definition.default_chosen_reinf())],
            ))
        try:
            project_dir.mkdir(parents=True, exist_ok=False)
            revision = save_project(project_dir, project, expected_revision=None)
        except OSError as exc:
            QMessageBox.critical(self, "BetonCheck", tr(f"Projekta ni mogoče shraniti.\n{exc}"))
            return
        self._push_recent_project(project_dir)
        self.open_project_in_workspace(project_dir, project, revision)

    def open_project(self):
        current = self._current_workspace()
        directory = current.project_dir.parent if current is not None else self.default_project_root
        if directory is None and self.recent_projects:
            directory = self.recent_projects[0].parent
        selected = QFileDialog.getExistingDirectory(
            self, tr("Odpri mapo projekta"), str(directory) if directory is not None else "",
        )
        if selected:
            self._open_project_path(Path(selected))

    def open_project_document(self):
        workspace = self._current_workspace()
        directory = workspace.project_dir if workspace else self.default_project_root
        selected, _ = QFileDialog.getOpenFileName(
            self, tr("Odpri projektno datoteko …"), str(directory or ""),
            tr("Projekti BetonCheck (*.bck project.json)"),
        )
        if selected:
            self._open_project_path(Path(selected))

    def open_example(self):
        idx = self.workspace_tabs.indexOf(self.start_tab)
        if idx < 0:
            self.show_start_tab_action.setChecked(True)
            idx = self.workspace_tabs.indexOf(self.start_tab)
        if idx >= 0:
            self.workspace_tabs.setCurrentIndex(idx)

    def _open_project_path(self, source: Path, *, quiet=False):
        directory = source
        try:
            path = source.resolve()
            directory = path.parent if path.is_file() else path
            if path.is_file():
                project_path(path)
            if directory.name == BACKUP_DIRECTORY:
                raise ValueError("Varnostno kopijo obnovite iz mape projekta.")
            if self._activate_open_project(directory):
                return True
            project, revision = load_project_snapshot(directory)
        except (FileNotFoundError, ValueError, TypeError, AttributeError) as ex:
            if quiet:
                return False
            try:
                recovered = recover_project_snapshot(directory)
            except (OSError, ValueError):
                recovered = None
            if recovered and QMessageBox.question(self, "BetonCheck", tr(
                "Projektne datoteke ni mogoče prebrati. Obnovim zadnjo veljavno varnostno kopijo?"
            ), QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
                project, token = recovered
                try:
                    revision = save_project(directory, project, expected_revision=token, recovered=True)
                except (OSError, ValueError) as error:
                    QMessageBox.critical(self, "BetonCheck", str(error))
                    return False
            else:
                if isinstance(ex, FileNotFoundError):
                    QMessageBox.warning(self, "BetonCheck", tr("Izbrana mapa ne vsebuje projekta BetonCheck."))
                else:
                    QMessageBox.critical(self, "BetonCheck", tr("Projekta ni mogoče odpreti. {error}", error=ex))
                return False
        except OSError as ex:
            if not quiet:
                QMessageBox.critical(self, "BetonCheck", tr("Projekta ni mogoče odpreti. {error}", error=ex))
            return False

        project, draft_dirty = self._offer_project_draft(directory, project, revision) if not quiet else (project, False)
        self._push_recent_project(directory)
        self.open_project_in_workspace(directory, project, revision)
        if draft_dirty:
            ws = self._workspace_for_tab(self._find_open_project_tab_by_dir(directory))
            ws.saved_data = {}
            self._refresh_workspace_status(ws)
        return True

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
            try:
                document = project_path(p)
                title = document.stem if document.suffix.casefold() == PROJECT_EXTENSION else p.name
            except (OSError, ValueError):
                title = p.name
            item = QListWidgetItem(title or str(p))
            item.setData(Qt.UserRole, str(p))
            item.setToolTip(str(p))
            self.recent_list.addItem(item)
        self.recent_list.setCurrentRow(0)

    def open_recent_project(self, item: QListWidgetItem):
        raw = item.data(Qt.UserRole)
        if not raw:
            return
        p = Path(raw)
        if not p.is_dir():
            QMessageBox.warning(self, "BetonCheck", tr(f"Projekt trenutno ni dosegljiv.\n{p}"))
            return
        self._open_project_path(p)

    def _project_profile(self, ws: WorkspaceProject):
        index = ws.fixed_tab_by_id.get("project_info", -1)
        widget = ws.ui.task_tabs.widget(index)
        return widget if isinstance(widget, ProjectInfoWidget) else None

    def _refresh_workspace_status(self, ws: WorkspaceProject, *, schedule=True):
        name = ws.project.name
        dirty = ws.dirty
        ws.ui.title.setText(name)
        if dirty and schedule and ws.save_timer:
            ws.save_error = ""
            ws.save_timer.start()
        status = "Napaka pri shranjevanju" if ws.save_error else "Shranjevanje …" if dirty else "Vse spremembe shranjene"
        ws.ui.save_state.setText(tr(status))
        ws.ui.save_state.setToolTip(ws.save_error)
        ws.ui.save_state.setProperty("dirty", dirty)
        ws.ui.save_state.style().unpolish(ws.ui.save_state)
        ws.ui.save_state.style().polish(ws.ui.save_state)
        for tab, workspace in self.workspace_projects.items():
            if workspace is ws:
                title = f"{name} *" if dirty else name
                index = self.workspace_tabs.indexOf(tab)
                if index >= 0:
                    self.workspace_tabs.setTabText(index, title)
                    self.workspace_tabs.setTabToolTip(index, str(ws.project_dir))
                detached = self.detached_workspace_tabs.get(tab)
                if detached is not None:
                    detached._tab_title = title
                    detached.setWindowTitle(title)
                break

    def _save_workspace(self, ws: WorkspaceProject | None, *, quiet=False) -> bool:
        if ws is None:
            return False
        if not quiet:
            self._commit_project_form_name(ws)
        if ws.save_timer:
            ws.save_timer.stop()
        try:
            written = ws.dirty or ws.disk_revision is None or project_path(ws.project_dir).suffix.casefold() != PROJECT_EXTENSION
            if written:
                ws.disk_revision = save_project(ws.project_dir, ws.project, expected_revision=ws.disk_revision)
            elif project_file_revision(ws.project_dir) != ws.disk_revision:
                raise ProjectSaveConflict(
                    "Datoteka projekta se je po odprtju spremenila. "
                    "Zaprite projekt in ga ponovno odprite ali shranite kopijo v drugo mapo."
                )
        except (OSError, ValueError) as exc:
            ws.save_error = tr(str(exc))
            if ws.dirty:
                try:
                    draft = self._draft_path(ws.project_dir)
                    write_json_atomically(draft, {"base": ws.disk_revision, "project": ws.project.to_dict()})
                    ws.save_error += "\n" + tr("Neshranjena kopija: {path}", path=draft)
                except (OSError, ValueError):
                    pass
            self._refresh_workspace_status(ws, schedule=False)
            self._report_export_window(ws).statusBar().showMessage(tr("Napaka pri shranjevanju"), 6000)
            if not quiet:
                QMessageBox.critical(self, tr("Shranjevanje ni uspelo"), tr("Projekta ni bilo mogoče shraniti.\n{error}", error=exc))
            return False
        ws.save_error = ""
        ws.saved_data = deepcopy(ws.project.to_dict())
        if written:
            self._remove_project_draft(ws.project_dir)
        self._refresh_workspace_status(ws)
        self.refresh_recent_list()
        return True

    @staticmethod
    def _draft_path(directory):
        key = sha256(str(directory.resolve()).casefold().encode("utf-8")).hexdigest()
        return appdata_dir() / "Obnova" / f"{key}.json"

    def _remove_project_draft(self, directory):
        try:
            self._draft_path(directory).unlink(missing_ok=True)
        except OSError:
            pass

    def _offer_project_draft(self, directory, project, revision):
        draft = self._draft_path(directory)
        try:
            data = json.loads(draft.read_text(encoding="utf-8"))
            pending = Project.from_dict(data["project"])
            if pending.id != project.id or pending.to_dict() == project.to_dict():
                return project, False
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return project, False
        if data.get("base") != revision:
            self.statusBar().showMessage(tr("Na disku je novejša različica. Neshranjena kopija: {path}", path=draft), 10000)
            return project, False
        accepted = QMessageBox.question(self, "BetonCheck", tr("Obnovim neshranjene spremembe projekta?"),
                                        QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        return (pending, True) if accepted == QMessageBox.Yes else (project, False)

    def _confirm_close(self, ws: WorkspaceProject | None, parent=None) -> bool:
        if ws is None:
            return True
        self._commit_project_form_name(ws)
        if not ws.dirty:
            return True
        if self._save_workspace(ws, quiet=True):
            return True
        dialog = QMessageBox(parent or self)
        dialog.setIcon(QMessageBox.Warning)
        localize(dialog, "Neshranjene spremembe", "setWindowTitle")
        dialog.setTextFormat(Qt.PlainText)
        dialog.setText(tr(f'Shranim spremembe v projektu »{ws.project.name}«?'))
        save_button = dialog.addButton(tr("Shrani"), QMessageBox.AcceptRole)
        discard_button = dialog.addButton(tr("Zavrzi spremembe"), QMessageBox.DestructiveRole)
        cancel_button = dialog.addButton(tr("Prekliči"), QMessageBox.RejectRole)
        dialog.setDefaultButton(save_button)
        dialog.setEscapeButton(cancel_button)
        dialog.exec()
        action = dialog.clickedButton()
        if action is discard_button:
            self._remove_project_draft(ws.project_dir)
            return True
        return action is save_button and self._save_workspace(ws)

    def save(self):
        self._save_workspace(self._current_workspace())

    def save_open_projects(self) -> list[str]:
        failures = []
        for workspace in self.workspace_projects.values():
            self._commit_project_form_name(workspace)
            if workspace.dirty and not self._save_workspace(workspace, quiet=True):
                failures.append(f"{workspace.project.name}\n{workspace.save_error}")
        return failures

    def save_as(self):
        self._save_workspace_as(self._current_workspace())

    def _save_workspace_as(self, ws: WorkspaceProject | None, parent=None):
        parent = parent or self
        if not ws:
            QMessageBox.information(parent, "BetonCheck", tr("Najprej odpri projekt."))
            return

        self._commit_project_form_name(ws)
        directory = QFileDialog.getExistingDirectory(parent, tr("Izberi mapo za kopijo projekta"))
        if not directory:
            return
        destination = Path(directory).resolve()
        if destination == ws.project_dir.resolve():
            QMessageBox.warning(parent, "BetonCheck", tr("Izberite ciljno mapo zunaj trenutnega projekta."))
            return
        if destination.is_dir() and any(destination.iterdir()):
            destination = destination / Path(project_document_name(ws.project.name)).stem
        copied = deepcopy(ws.project)
        copied.id = uuid4().hex
        copied.auto_named_folder = False
        try:
            revision = copy_project_workspace(ws.project_dir, destination, copied)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(parent, tr("Shranjevanje ni uspelo"), str(exc))
            return
        # Keep the existing project and its editors bound to their original model.
        self._push_recent_project(destination)
        self.open_project_in_workspace(destination, copied, revision)

    def add_task(self):
        self._add_workspace_task(self._current_workspace())

    def _add_workspace_task(self, ws):
        if not ws:
            QMessageBox.information(self, "BetonCheck", tr("Najprej odpri ali ustvari projekt."))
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
        menu = self._control_menu(page, item)
        if menu is not None:
            menu.exec(position)
            menu.deleteLater()

    def _control_menu(self, page, item):
        ws = self._workspace_for_tab(page)
        if ws is None:
            return None
        task = self._control_for_tree_item(page, item)
        menu = QMenu(page)
        if task is not None:
            menu_command(menu, "Odpri", lambda: self.open_task(task.id, ws))
            menu_command(menu, "Preimenuj …", lambda: self._rename_control(ws, task), keys="F2")
            menu_command(menu, "Podvoji vhodne podatke", lambda: self._duplicate_control(ws, task))
            menu_command(menu, "Kopiraj kontrolo", lambda: self._copy_control(ws, task), keys="Ctrl+C")
        menu_command(menu, "Prilepi kontrolo", lambda: self._paste_control(ws), keys="Ctrl+V", enabled=self._copied_control is not None)
        menu_command(menu, "Dodaj kontrolo", lambda: self._add_workspace_task(ws))
        menu.addSeparator()
        if task is not None:
            row = ws.project.tasks.index(task)
            menu_command(menu, "Preračunaj elemente kontrole", lambda: self._recalculate_control(ws, task),
                         enabled=bool(task.elements) and task.definition_id in all_tasks())
            move = localize(menu.addMenu(""), "Premakni", "setTitle")
            menu_command(move, "Premakni navzgor", lambda: self._move_control(ws, task, -1), enabled=row > 0)
            menu_command(move, "Premakni navzdol", lambda: self._move_control(ws, task, 1), enabled=row + 1 < len(ws.project.tasks))
            include = localize(menu.addAction(""), "Vključi v poročilo PDF")
            include.setCheckable(True)
            include.setChecked(task.include_in_report)
            include.toggled.connect(lambda checked: self._set_control_inclusion(ws, task, checked))
            menu_command(menu, "Odstrani kontrolo …", lambda: self._remove_control(ws, task), keys="Delete")
        else:
            menu_command(menu, "Razširi drevo", ws.ui.tree.expandAll)
            menu_command(menu, "Strni drevo", ws.ui.tree.collapseAll)
            menu_command(menu, "Uredi poročilo", lambda: self.open_fixed_page("report_editor", ws))
        return menu

    def _act_on_selected_control(self, page, command):
        ws = self._workspace_for_tab(page)
        if ws and (task := self._control_for_tree_item(page, ws.ui.tree.currentItem())):
            command(ws, task)

    def _rename_selected_control(self, page: QWidget, item: QTreeWidgetItem | None):
        if (task := self._control_for_tree_item(page, item)) is not None:
            self._rename_control(self._workspace_for_tab(page), task)

    def _rename_control(self, ws: WorkspaceProject, task: TaskInstance):
        title, accepted = QInputDialog.getText(ws.ui.tree, tr("Preimenuj kontrolo"), tr("Naziv kontrole"), text=task.title)
        title = title.strip()
        if not accepted or not title or task.title == title:
            return
        task.title = self._unique_control_title(ws, title)
        self._rebuild_task_tab_index(ws)
        index = ws.task_tab_by_id.get(task.id)
        if index is not None:
            editor = ws.ui.task_tabs.widget(index)
            editor._beton_tab_title = task.title
            ws.ui.task_tabs.setTabText(index, tr(task.title))
            ws.ui.task_tabs.setTabToolTip(index, tr(task.title))
            if isinstance(editor, (ConcreteCheckWidget, ShearSlabWidget)):
                editor.title_label.setText(tr(task.title))
        self.refresh_tree(ws)
        self._refresh_workspace_status(ws)

    @staticmethod
    def _control_input_copy(source, title):
        return TaskInstance(
            definition_id=source.definition_id,
            title=title,
            include_in_report=source.include_in_report,
            elements=[
                Element(name=element.name, inputs=deepcopy(element.inputs), chosen_reinf=deepcopy(element.chosen_reinf))
                for element in source.elements
            ],
        )

    def _duplicate_control(self, ws: WorkspaceProject, source: TaskInstance):
        title = self._unique_control_title(ws, tr("{title} · kopija", title=source.title))
        self._insert_control(ws, self._control_input_copy(source, title), ws.project.tasks.index(source) + 1)

    def _copy_control(self, ws, task):
        self._copied_control = self._control_input_copy(task, task.title)
        self._report_export_window(ws).statusBar().showMessage(tr("Kontrola je kopirana."), 4000)

    def _paste_control(self, ws):
        if ws is not None and self._copied_control is not None:
            title = self._unique_control_title(ws, self._copied_control.title)
            self._insert_control(ws, self._control_input_copy(self._copied_control, title), len(ws.project.tasks))

    def _insert_control(self, ws, task, index):
        ws.project.tasks.insert(index, task)
        self.refresh_tree(ws)
        self.open_task(task.id, ws)
        self._refresh_workspace_status(ws)

    def _move_control(self, ws, task, direction):
        tasks = ws.project.tasks
        row = tasks.index(task)
        if 0 <= row + direction < len(tasks):
            tasks.insert(row + direction, tasks.pop(row))
            self.refresh_tree(ws)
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

    def _publish_selection(self, ws, task, element, *, sketches=False):
        from betoncheck.reporting.report_selection import report_level

        config = ws.project.report_configuration
        chapter = config.setdefault("chapters", {}).setdefault(task.id, {})
        excluded = chapter.get("excluded_elements", [])
        if element.id in excluded:
            chapter["excluded_elements"] = [key for key in excluded if key != element.id]
        default = "detailed" if self.detailed_pdf_report else "standard"
        if report_level(chapter.get("level"), report_level(config.get("level"), default)) == "summary":
            chapter["level"] = "standard"
        if sketches:
            chapter["sketches"] = True
        self._set_control_inclusion(ws, task, True)
        self._report_export_window(ws).statusBar().showMessage(tr("Izbor je vključen v poročilo."), 4500)

    def _remove_control(self, ws: WorkspaceProject, task: TaskInstance):
        dialog = QMessageBox(ws.ui.tree)
        dialog.setIcon(QMessageBox.Warning)
        localize(dialog, "Odstrani kontrolo", "setWindowTitle")
        dialog.setTextFormat(Qt.PlainText)
        dialog.setText(tr(f'Odstranim kontrolo »{task.title}« in vse njene elemente?'))
        remove = dialog.addButton(tr("Odstrani"), QMessageBox.DestructiveRole)
        cancel = dialog.addButton(tr("Prekliči"), QMessageBox.RejectRole)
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
        localize(dialog, "Dodaj kontrolo", "setWindowTitle")
        size_dialog(dialog, 690, 555)
        layout = QVBoxLayout(dialog)
        filters = QHBoxLayout()
        search = QLineEdit()
        localize(search, "Poišči po vrsti kontrole, npr. strig ali poves", "setPlaceholderText")
        localize(search, "Iskanje kontrol", "setAccessibleName")
        filters.addWidget(search, 1)
        category = QComboBox()
        localize(category, "Skupina kontrol", "setAccessibleName")
        for value in (tr("Vse kontrole"), "MSN", "MSU", "Detajliranje", "Vplivi"):
            category.addItem(tr(value), value)
        filters.addWidget(category)
        layout.addLayout(filters)
        choices = QListWidget()
        localize(choices, "Vrste kontrol", "setAccessibleName")
        layout.addWidget(choices, 1)
        description = QLabel()
        description.setTextFormat(Qt.PlainText)
        description.setWordWrap(True)
        description.setMinimumHeight(64)
        layout.addWidget(description)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        add = buttons.button(QDialogButtonBox.Ok)
        add.setText(tr("Dodaj kontrolo"))
        buttons.button(QDialogButtonBox.Cancel).setText(tr("Prekliči"))
        layout.addWidget(buttons)

        def update_description(current):
            add.setEnabled(current is not None)
            definition = definitions[current.data(Qt.UserRole)] if current is not None else None
            description.setText(tr(definition.meta.description) if definition else tr("Ni zadetkov."))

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
                if category.currentIndex() and current_group != category.currentData():
                    continue
                meta = definition.meta
                terms = search_text(f"{meta.name} {tr(meta.name)} {meta.description} {tr(meta.description)} "
                                    f"{current_group} {tr(current_group)}")
                if all(word in terms for word in words):
                    item = QListWidgetItem(task_icon(meta.id), tr(meta.name))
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

        system = QTreeWidgetItem([tr("Projekt")])
        system.setData(0, Qt.UserRole, ("group", "system"))
        system.setIcon(0, workspace_icon("navigator"))
        self._mark_navigation_group(system)
        tree.addTopLevelItem(system)

        for title, item_id in ((tr("Podatki o projektu"), "project_info"), (tr("Urejevalnik poročila"), "report_editor")):
            child = QTreeWidgetItem([title])
            child.setData(0, Qt.UserRole, ("fixed", item_id))
            child.setIcon(0, workspace_icon("paper"))
            system.addChild(child)

        checks = QTreeWidgetItem([tr("Kontrole")])
        checks.setData(0, Qt.UserRole, ("group", "checks"))
        checks.setIcon(0, workspace_icon("detail"))
        self._mark_navigation_group(checks)
        tree.addTopLevelItem(checks)

        for ti in ws.project.tasks:
            t_item = QTreeWidgetItem([tr(ti.title)])
            t_item.setData(0, Qt.UserRole, ("task", ti.id))
            t_item.setToolTip(0, tr(ti.title))
            t_item.setIcon(0, task_icon(ti.definition_id))
            checks.addChild(t_item)

        results = QTreeWidgetItem([tr("Rezultati")])
        results.setData(0, Qt.UserRole, ("group", "results"))
        results.setIcon(0, workspace_icon("chart"))
        self._mark_navigation_group(results)
        tree.addTopLevelItem(results)
        overview = QTreeWidgetItem([tr("Pregled kontrol")])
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
            w.name_edited.connect(lambda name: self._rename_project(ws, name))
            w.authors_edited.connect(lambda authors: self._update_project_authors(ws, authors))
            w.move_requested.connect(lambda: self._choose_project_destination(ws))
            w.open_folder_requested.connect(lambda: self._open_local_path(ws.project_dir))
            tab_title, icon = "Podatki o projektu", "navigator"
        elif fixed_id == "results_overview":
            w = ResultsOverview(ws.project)
            self._configure_result_columns(w, "overview")
            w.open_element.connect(lambda task_id, element_id: self.open_result(task_id, element_id, ws))
            w.open_warning.connect(lambda task_id, element_id: self.open_result(task_id, element_id, ws, inspect=True))
            w.export_requested.connect(lambda: self.export_workspace_report(ws))
            w.calculate_requested.connect(lambda element_ids: self._calculate_pending(ws, w, element_ids))
            tab_title, icon = "Pregled kontrol", "chart"
        elif fixed_id == "report_editor":
            from betoncheck.gui.report_editor import ReportEditor

            w = ReportEditor(ws.project, lambda: ws.project_dir,
                             lambda: (self.include_report_sketches, self.detailed_pdf_report),
                             set_inclusion=lambda task, checked: self._set_control_inclusion(ws, task, checked),
                             pane_widths=self.report_pane_widths)
            w.pane_widths_changed.connect(lambda left, right: setattr(self, "report_pane_widths", (left, right)))
            w.changed.connect(lambda: self._refresh_workspace_status(ws))
            w.export_requested.connect(lambda: self.export_workspace_report(ws))
            tab_title, icon = "Urejevalnik poročila", "paper"
        else:
            w = QWidget()
            lay = QVBoxLayout(w)
            lay.addWidget(QLabel(f"Page '{fixed_id}' is not implemented yet."))
            tab_title, icon = fixed_id.replace("_", " ").title(), "section"

        idx = localize_tab(ws.ui.task_tabs, w, tab_title, workspace_icon(icon))
        ws.ui.task_tabs.widget(idx).setProperty("fixed_id", fixed_id)
        ws.fixed_tab_by_id[fixed_id] = idx
        ws.ui.task_tabs.setCurrentIndex(idx)
        self._update_task_tab_mobility(ws)

    def _recalculate_control(self, ws, task):
        self._calculate_pending(ws, ws.ui.tree, [(task.id, item.id) for item in task.elements], recalculate=True)

    def _calculate_pending(self, ws: WorkspaceProject, parent: QWidget, selected: list[tuple[str, str]], *, recalculate=False):
        from betoncheck.core.calculation import current_status
        from betoncheck.core.models import RECALCULABLE_STATUSES

        selected_ids = set(selected)
        definitions = all_tasks()
        pending = [
            (task, element) for task in ws.project.tasks for element in task.elements
            if (task.id, element.id) in selected_ids
            and task.definition_id in definitions
            and (recalculate or current_status(definitions[task.definition_id], element) in RECALCULABLE_STATUSES)
        ]
        if not pending:
            return

        dialog = BatchCalculationDialog(pending, parent)
        dialog.start()
        self._rebuild_task_tab_index(ws)
        for task_id in dialog.completed_task_ids:
            index = ws.task_tab_by_id.get(task_id)
            if index is not None:
                editor = ws.ui.task_tabs.widget(index)
                if isinstance(editor, (ConcreteCheckWidget, ShearSlabWidget)):
                    editor.sync_results()
        self._refresh_workspace_status(ws)
        if isinstance(parent, ResultsOverview):
            parent.refresh()

        completed = dialog.processed - len(dialog.errors)
        remaining = len(pending) - dialog.processed
        summary = tr("Izračunanih: {completed} · Z napako: {errors} · Preostalih: {remaining}",
                     completed=completed, errors=len(dialog.errors), remaining=remaining)
        if dialog.errors:
            result = QMessageBox(parent)
            localize(result, "Rezultat skupinskega izračuna", "setWindowTitle")
            result.setIcon(QMessageBox.Warning)
            result.setTextFormat(Qt.PlainText)
            result.setText(summary)
            result.setDetailedText("\n\n".join(dialog.errors))
            result.exec()
            result.deleteLater()
        else:
            self._report_export_window(ws).statusBar().showMessage(summary, 6000)
        dialog.deleteLater()

    def open_result(self, task_id: str, element_id: str, ws: WorkspaceProject, *, inspect=False):
        previous = ws.ui.task_tabs.currentWidget()
        self.open_task(task_id, ws)
        widget = ws.ui.task_tabs.currentWidget()
        if isinstance(widget, (ConcreteCheckWidget, ShearSlabWidget)):
            for index, element in enumerate(widget.task.elements):
                if element.id == element_id:
                    widget.elements.setCurrentIndex(index)
                    widget.show_results()
                    if inspect:
                        widget.open_governing_context()
                        widget.inspection.return_to = lambda: self._return_to_tab(ws.ui.task_tabs, previous)
                    break

    @staticmethod
    def _return_to_tab(tabs, page):
        for index in range(tabs.count()):
            if tabs.widget(index) is page:
                tabs.setCurrentIndex(index)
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
            w.drawing_workspace.inspector_share = self.inspector_share
            w.drawing_workspace.inspector_share_changed.connect(lambda share: setattr(self, "inspector_share", share))
            if isinstance(w, ConcreteCheckWidget):
                self._configure_result_columns(w, "calculation")
            w.publish_selection = lambda element: self._publish_selection(ws, ti, element)
            if w.visualization is not None:
                w.visualization.add_to_report = lambda element: self._publish_selection(ws, ti, element, sketches=True)
        idx = localize_tab(ws.ui.task_tabs, w, ti.title, task_icon(ti.definition_id))
        ws.ui.task_tabs.widget(idx).setProperty("task_id", task_instance_id)
        ws.task_tab_by_id[task_instance_id] = idx
        ws.ui.task_tabs.setCurrentIndex(idx)
        self._update_task_tab_mobility(ws)

    def _configure_result_columns(self, view, key):
        columns = view.result_columns
        columns.load_preferences(self.table_widths.get(key))
        columns.preferences_changed.connect(lambda widths: self.table_widths.__setitem__(key, widths))

    def on_task_tab_close(self, index: int):
        task_tabs = self.sender()
        if not isinstance(task_tabs, QTabWidget):
            return
        ws = self._workspace_for_task_tabs(task_tabs)
        if ws:
            self._close_task_tab(ws, index)

    def _close_task_tab(self, ws, index):
        if not 0 <= index < ws.ui.task_tabs.count():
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

    def _update_project_authors(self, ws: WorkspaceProject, authors: list[str]):
        ws.project.set_authors(authors)
        self._refresh_workspace_status(ws)

    def _commit_project_form_name(self, ws: WorkspaceProject):
        if (profile := self._project_profile(ws)) and profile.name_edit.text().strip() != ws.project.name:
            self._rename_project(ws, profile.name_edit.text().strip())

    def _rename_project(self, ws: WorkspaceProject, name: str):
        if not valid_project_name(name):
            if profile := self._project_profile(ws):
                profile.name_edit.setText(ws.project.name)
            self._report_export_window(ws).statusBar().showMessage(tr("Naziva ni mogoče uporabiti kot ime projektne datoteke."), 6000)
            return
        ws.project.name = name
        if profile := self._project_profile(ws):
            profile.name_edit.setText(name)
        self._refresh_workspace_status(ws)

    def _choose_project_destination(self, ws: WorkspaceProject):
        if any(workspace is ws for workspace in self._report_exports.values()):
            self._report_export_window(ws).statusBar().showMessage(tr("Počakajte, da se izvoz PDF-ja zaključi."), 6000)
            return
        parent = self._report_export_window(ws)
        directory = QFileDialog.getExistingDirectory(parent, tr("Izberi novo nadrejeno mapo"), str(ws.project_dir.parent))
        if directory:
            self._move_project_directory(ws, Path(directory) / ws.project_dir.name)

    def _move_project_directory(self, ws: WorkspaceProject, new_dir: Path, *, keep_generated_name=False):
        old_dir = ws.project_dir
        try:
            old_resolved = old_dir.resolve()
            new_resolved = (old_resolved.parent / new_dir.expanduser()).resolve()
        except (OSError, ValueError) as ex:
            QMessageBox.critical(self, tr("Podatki o projektu"), tr(f"Pot do mape ni veljavna.\n\n{ex}"))
            return

        if old_resolved == new_resolved:
            return
        if any(workspace is ws for workspace in self._report_exports.values()):
            self._report_export_window(ws).statusBar().showMessage(tr("Počakajte, da se izvoz PDF-ja zaključi."), 6000)
            return
        if new_resolved.exists() or new_resolved.is_relative_to(old_resolved):
            QMessageBox.warning(
                self, tr("Podatki o projektu"),
                tr("Ciljna mapa že obstaja ali je znotraj trenutne mape.\n{path}\n\nIzberi pot do nove mape.", path=new_dir),
            )
            return
        logo = Path(ws.project.company_logo_path)
        if logo.is_absolute():
            try:
                ws.project.company_logo_path = str(logo.resolve().relative_to(old_resolved))
            except (OSError, ValueError):
                pass
        if not self._save_workspace(ws):
            return
        try:
            retired = move_project_workspace(old_resolved, new_resolved, ws.disk_revision)
        except OSError as ex:
            QMessageBox.critical(
                self, tr("Podatki o projektu"),
                tr("Mape projekta ni mogoče premakniti.\n{old}\n→ {new}\n\n{error}", old=old_dir, new=new_dir, error=ex),
            )
            return
        ws.project_dir = new_resolved
        if ws.project.auto_named_folder and not keep_generated_name and new_resolved.name != ws.project.name:
            ws.project.auto_named_folder = False
        if profile := self._project_profile(ws):
            profile.set_project_directory(new_resolved)
        if ws.last_pdf and ws.last_pdf.is_relative_to(old_resolved):
            ws.last_pdf = new_resolved / ws.last_pdf.relative_to(old_resolved)
        self.recent_projects = [new_resolved if p == old_resolved else p for p in self.recent_projects]
        self._push_recent_project(new_resolved)
        self._refresh_workspace_status(ws)
        if retired:
            self._report_export_window(ws).statusBar().showMessage(tr("Izvorna kopija je ostala v mapi {path}.", path=retired), 8000)

    def export_report(self):
        ws = self._current_workspace()
        if not ws:
            QMessageBox.information(self, "BetonCheck", tr("Najprej odpri projekt."))
            return

        self.export_workspace_report(ws)

    def export_workspace_report(self, ws: WorkspaceProject | None):
        from betoncheck.gui.report_editor import ExportWorker

        if ws is None:
            return
        report_parts = ["Porocilo-BetonCheck", export_label(ws.project.reference) or export_label(ws.project.name),
                        export_label(ws.project.revision, 40)]
        filename = "-".join(filter(None, report_parts)) + ".pdf"
        directory = ws.project_dir / "Poročila"
        try:
            directory.mkdir(exist_ok=True)
        except OSError:
            directory = ws.project_dir
            self._report_export_window(ws).statusBar().showMessage(
                tr("Podmape Poročila ni mogoče ustvariti. Izberite drugo mesto za izvoz."), 6000)
        suggestion = available_export_path(directory.resolve() / filename, reserved=self._report_exports)
        out = choose_export_path(ws.ui.tree, tr("Shrani PDF-poročilo"), str(suggestion),
                                 ".pdf", "PDF (*.pdf)", allow_replacement=False)
        if out is None:
            return
        try:
            out = out.resolve()
        except OSError as error:
            QMessageBox.critical(self, tr("Izvoz PDF-ja"), tr(f"Izvoz PDF-ja ni uspel.\n{error}"))
            return
        if out in self._report_exports:
            self._report_export_window(ws).statusBar().showMessage(tr("Na to mesto že poteka izvoz PDF-ja."), 6000)
            return
        out = available_export_path(out, reserved=self._report_exports)

        if not self._save_workspace(ws):
            return
        try:
            report_project = prepare_report(ws.project.to_dict(), ws.project_dir,
                                            sketches=self.include_report_sketches, detailed=self.detailed_pdf_report)
        except (OSError, ValueError, TypeError) as error:
            QMessageBox.critical(self, tr("Izvoz PDF-ja"), tr(f"Izvoz PDF-ja ni uspel.\n{error}"))
            return
        worker = ExportWorker(out, deepcopy(report_project))
        self._report_exports[out] = ws
        self._report_export_window(ws).statusBar().showMessage(tr("Izvoz PDF-ja poteka …"))
        worker.signals.finished.connect(self._report_export_finished, Qt.QueuedConnection)
        QThreadPool.globalInstance().start(worker)

    def _report_export_window(self, ws):
        for tab, workspace in self.workspace_projects.items():
            if workspace is ws:
                return self.detached_workspace_tabs.get(tab, self)
        return self

    @Slot(object, object)
    def _report_export_finished(self, path, error):
        ws = self._report_exports.pop(path)
        window = self._report_export_window(ws)
        if error is None:
            ws.last_pdf = path
            window.statusBar().showMessage(tr("PDF-poročilo je shranjeno kot {filename}.", filename=path.name), 8000)
            return
        window.statusBar().clearMessage()
        if isinstance(error, FileExistsError):
            QMessageBox.warning(window, tr("Izvoz PDF-ja"),
                                tr("Na izbranem mestu je med izvozom nastala datoteka. Ponovite izvoz z novim imenom."))
        elif isinstance(error, PermissionError):
            QMessageBox.critical(
                window, tr("Izvoz PDF-ja"),
                tr("PDF-ja ni mogoče zapisati. Zaprite datoteko, če je odprta, ali izberite drugo ime oziroma mapo."),
            )
        else:
            QMessageBox.critical(window, tr("Izvoz PDF-ja"), tr(f"Izvoz PDF-ja ni uspel.\n{error}"))



