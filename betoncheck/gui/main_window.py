from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import re
from typing import Optional

from PySide6.QtCore import QEvent, QEasingCurve, QPropertyAnimation, QPoint, QRect, QSize, Qt, Signal, QTimer
from PySide6.QtGui import QAction, QActionGroup, QCursor, QGuiApplication, QIcon, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenuBar,
    QMessageBox,
    QMenu,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QTabBar,
    QTabWidget,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from betoncheck.core.models import Element, Project, TaskInstance, load_project, save_project
from betoncheck.gui.diagnostics_dialog import DiagnosticsDialog
from betoncheck.gui.shear_slab_widget import ShearSlabWidget
from betoncheck.reporting.pdf_report import build_project_report_pdf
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
            p.drawLine(cx - half, cy - half, cx + half, cy + half)
            p.drawLine(cx - half, cy + half, cx + half, cy - half)


class CustomTitleBar(QWidget):
    def __init__(self, window: QMainWindow, title: str):
        super().__init__(window)
        self._window = window
        self.setObjectName("customTitleBar")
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
    task_stack: QStackedWidget


@dataclass
class WorkspaceProject:
    project_dir: Path
    project: Project
    ui: ProjectUi
    task_tab_by_id: dict[str, int] = field(default_factory=dict)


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
        self.setWindowTitle(f"BetonCheck - {title}")
        self.resize(1100, 700)
        self._content = content

        self._title_bar = CustomTitleBar(self, self.windowTitle())
        self.setMenuWidget(self._title_bar)

        host = QWidget()
        host_layout = QVBoxLayout(host)
        host_layout.setContentsMargins(8, 8, 8, 8)
        host_layout.setSpacing(6)
        host_layout.addWidget(self._content, 1)
        self.setCentralWidget(host)

        dock_icon = QIcon(str(Path(__file__).resolve().parent / "assets" / "dock_back.svg"))
        self._dock_btn = QToolButton(self._title_bar)
        self._dock_btn.setObjectName("dockBackButton")
        self._dock_btn.setAutoRaise(True)
        self._dock_btn.setIcon(dock_icon)
        self._dock_btn.setFixedSize(22, 22)
        self._dock_btn.setToolTip("Dock back")
        self._dock_btn.clicked.connect(self.request_dock)
        self._title_bar.add_right_widget(self._dock_btn)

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
        self.setWindowTitle("New project")
        self.resize(560, 170)

        root = QVBoxLayout(self)
        form = QFormLayout()

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("e.g. Project 1")
        form.addRow("Name of project:", self.name_edit)

        path_row = QHBoxLayout()
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("Choose or type base path")
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self.browse_path)
        path_row.addWidget(self.path_edit, 1)
        path_row.addWidget(browse_btn, 0)
        form.addRow("Path of project:", path_row)

        root.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def browse_path(self):
        d = QFileDialog.getExistingDirectory(self, "Choose project base folder")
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
        self._maximize_on_first_show = True
        self._startup_monitor_applied = False
        self.startup_monitor_id = "primary"
        self._monitor_action_group: Optional[QActionGroup] = None
        self.current_theme = "light"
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

        self.recent_projects: list[Path] = []
        self.default_project_root: Optional[Path] = None
        self.workspace_projects: dict[QWidget, WorkspaceProject] = {}
        self.workspace_tabs = QTabWidget()
        self.workspace_tabs.setObjectName("workspaceTabs")
        workspace_bar = DetachableTabBar(self.workspace_tabs)
        workspace_bar.detach_requested.connect(self.on_workspace_tab_detach_requested)
        self.workspace_tabs.setTabBar(workspace_bar)
        self.workspace_tabs.setTabsClosable(True)
        self.workspace_tabs.setMovable(True)
        self.workspace_tabs.tabCloseRequested.connect(self.on_workspace_tab_close)
        self.workspace_tabs.tabBarDoubleClicked.connect(self.on_workspace_tab_double_click)
        self.new_project_pane_btn = QPushButton("+")
        self.new_project_pane_btn.setObjectName("panePlusButton")
        self.new_project_pane_btn.setCursor(Qt.PointingHandCursor)
        self.new_project_pane_btn.setToolTip("New project")
        self.new_project_pane_btn.setFixedSize(24, 24)
        self.new_project_pane_btn.clicked.connect(self.on_new_project_plus_clicked)
        self.dock_all_btn = QToolButton(self.app_menu_bar)
        self.dock_all_btn.setObjectName("dockAllButton")
        self.dock_all_btn.setAutoRaise(True)
        self.dock_all_btn.setIcon(QIcon(str(Path(__file__).resolve().parent / "assets" / "dock_all.svg")))
        self.dock_all_btn.setFixedSize(22, 22)
        self.dock_all_btn.setToolTip("Dock all tabs")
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
        self.workspace_tabs.addTab(self.start_tab, "Start")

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
        close_icon_path = (Path(__file__).resolve().parent / "assets" / "close_tab.svg").as_posix()
        app = QApplication.instance()
        if app is None:
            return
        style = self._build_theme_stylesheet(self.current_theme)
        app.setStyleSheet(style.replace("__CLOSE_ICON__", close_icon_path))

    def _build_theme_stylesheet(self, theme: str) -> str:
        if theme == "dark":
            return """
            QWidget {
                background: #0f1720;
                color: #d7e1ec;
            }
            QMainWindow {
                background: #0f1720;
                color: #e5ecf5;
            }
            QLabel {
                color: #d7e1ec;
                background: transparent;
            }
            QWidget#topMenuContainer {
                background: #0f1720;
            }
            QWidget#customTitleBar {
                background: #8c9095;
                border-bottom: 1px solid #777b80;
            }
            QLabel#customTitleLabel {
                color: #ffffff;
                font-weight: 600;
                background: transparent;
            }
            QLabel#customTitleIcon {
                background: transparent;
            }
            QToolButton#titleBarControl, QToolButton#titleBarClose {
                background: transparent;
                color: #ffffff;
                border: 1px solid transparent;
                border-radius: 0px;
                padding: 0px;
            }
            QToolButton#titleBarControl:hover {
                background: #575757;
                color: #1a1a1a;
                border-color: transparent;
            }
            QToolButton#titleBarControl:pressed {
                background: #8e9399;
                color: #000000;
                border-color: transparent;
            }
            QToolButton#titleBarClose:hover {
                background: #d34c4c;
                color: #ffffff;
                border-color: transparent;
            }
            QToolButton#titleBarClose:pressed {
                background: #b54141;
                color: #ffffff;
                border-color: transparent;
            }
            QMenuBar#appMenuBar {
                background: #cad0d6;
                border-bottom: 1px solid #b2bac4;
                padding: 4px 8px;
            }
            QMenuBar#appMenuBar::item {
                padding: 6px 10px;
                border-radius: 8px;
                background: transparent;
                color: #000000;
            }
            QMenuBar#appMenuBar::item:selected {
                background: #bcc4cd;
                color: #000000;
            }
            QMenu {
                background: #f4f6f9;
                color: #000000;
                border: 1px solid #d9dee6;
                padding: 0px;
                margin: 0px;
            }
            QMenu::item {
                padding: 7px 22px 7px 12px;
                border-radius: 6px;
            }
            QMenu::item:selected {
                background: #e7ebf0;
            }
            QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
                background: #111b27;
                color: #e7eef6;
                border: 1px solid #2f4256;
                selection-background-color: #2a4058;
                selection-color: #f7fbff;
            }
            QLineEdit:disabled, QTextEdit:disabled, QPlainTextEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {
                color: #8aa0b6;
                background: #0f1720;
                border: 1px solid #263647;
            }
            QHeaderView::section {
                background: #13202d;
                color: #e6eef7;
                border: 1px solid #2b3a4d;
                padding: 4px 6px;
            }
            QTabWidget#workspaceTabs::pane {
                border-left: 1px solid #2b3a4d;
                border-right: 1px solid #2b3a4d;
                border-bottom: 1px solid #2b3a4d;
                border-top: none;
                border-radius: 0px;
                background: #0f1720;
                top: 0px;
            }
            QTabWidget#workspaceTabs QTabBar {
                qproperty-drawBase: 0;
                border: none;
            }
            QTabWidget#workspaceTabs QTabBar::tab {
                background: #1a2736;
                color: #9fb2c7;
                border: 1px solid #2b3a4d;
                border-bottom: none;
                padding: 8px 40px 8px 12px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
            }
            QTabWidget#workspaceTabs QTabBar::tab:selected {
                background: #0f1720;
                color: #f2f6fb;
            }
            QTabWidget#workspaceTabs QTabBar::tab:hover {
                background: #233347;
            }
            QTabWidget#workspaceTabs QTabBar::close-button {
                image: url("__CLOSE_ICON__");
                subcontrol-origin: padding;
                subcontrol-position: right;
                width: 12px;
                height: 12px;
                margin-right: 5px;
            }
            QTabWidget#workspaceTabs QTabBar::close-button:hover {
                background: #3b4f64;
                border-radius: 2px;
            }
            QTabWidget#taskTabs::pane {
                border: 1px solid #2b3a4d;
                border-top-left-radius: 0px;
                border-top-right-radius: 0px;
                border-bottom-left-radius: 10px;
                border-bottom-right-radius: 10px;
                background: #0f1720;
                bottom: -1px;
            }
            QTabWidget#taskTabs QTabBar::tab {
                background: #1a2736;
                color: #9fb2c7;
                border: 1px solid #2b3a4d;
                border-top: none;
                padding: 8px 42px 8px 12px;
                margin-right: 4px;
                border-top-left-radius: 0px;
                border-top-right-radius: 0px;
                border-bottom-left-radius: 8px;
                border-bottom-right-radius: 8px;
            }
            QTabWidget#taskTabs QTabBar::tab:selected {
                background: #0f1720;
                color: #f2f6fb;
            }
            QTabWidget#taskTabs QTabBar::tab:hover {
                background: #233347;
            }
            QTabWidget#taskTabs QTabBar::close-button {
                image: url("__CLOSE_ICON__");
                subcontrol-origin: padding;
                subcontrol-position: right;
                width: 12px;
                height: 12px;
                right: 14px;
            }
            QTabWidget#taskTabs QTabBar::close-button:hover {
                background: #3b4f64;
                border-radius: 2px;
            }
            QSplitter::handle {
                background: #2b3a4d;
                width: 1px;
            }
            QTreeWidget, QListWidget {
                background: #111b27;
                color: #d7e1ec;
                border: 1px solid #2b3a4d;
                border-radius: 10px;
                outline: 0;
                padding: 4px;
                alternate-background-color: #142232;
                selection-background-color: #2a4058;
                selection-color: #f2f6fb;
            }
            QTreeWidget::item, QListWidget::item {
                border-radius: 6px;
                padding: 6px;
                margin: 1px;
            }
            QTreeWidget::item:selected, QListWidget::item:selected {
                background: #2a4058;
                color: #f2f6fb;
            }
            QTreeWidget::item:disabled, QListWidget::item:disabled {
                color: #90a4b9;
            }
            QPushButton {
                background: #162331;
                color: #d7e1ec;
                border: 1px solid #314457;
                border-radius: 10px;
                padding: 8px 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: #1f3145;
                border-color: #3f5670;
            }
            QPushButton:pressed {
                background: #2b3f57;
            }
            QPushButton:disabled {
                color: #71849a;
                background: #111b27;
                border-color: #28384b;
            }
            QLabel#startTitle {
                font-size: 24px;
                font-weight: 700;
                color: #f2f6fb;
            }
            QLabel#sectionTitle {
                font-size: 14px;
                font-weight: 700;
                color: #bccbda;
                margin-top: 4px;
                margin-bottom: 2px;
            }
            QWidget#leftPanel, QWidget#rightPanel {
                background: #111b27;
                border: 1px solid #2b3a4d;
                border-radius: 12px;
            }
            QPushButton#exampleCard {
                background: #162331;
                border: 1px dashed #36506a;
                border-radius: 12px;
            }
            QPushButton#panePlusButton {
                background: transparent;
                border: none;
                color: #a8bdd3;
                font-size: 18px;
                font-weight: 600;
                padding: 0px;
            }
            QPushButton#panePlusButton:hover {
                color: #f2f6fb;
                background: transparent;
                border: none;
            }
            QPushButton#panePlusButton:pressed {
                color: #ffffff;
                background: transparent;
                border: none;
            }
            QToolButton#dockAllButton, QToolButton#dockBackButton {
                background: transparent;
                border: none;
                padding: 0px;
            }
            QToolButton#dockAllButton:hover, QToolButton#dockBackButton:hover {
                background: #213246;
                border: 1px solid #3a5168;
                border-radius: 6px;
            }
            """
        return """
            QMainWindow {
                background: #f3f5f8;
                color: #1f2937;
            }
            QWidget#topMenuContainer {
                background: #dfe5ed;
            }
            QWidget#customTitleBar {
                background: #8c9095;
                border-bottom: 1px solid #777b80;
            }
            QLabel#customTitleLabel {
                color: #000000;
                font-weight: 600;
                background: transparent;
            }
            QLabel#customTitleIcon {
                background: transparent;
            }
            QToolButton#titleBarControl, QToolButton#titleBarClose {
                background: transparent;
                color: #000000;
                border: 1px solid transparent;
                border-radius: 0px;
                padding: 0px;
            }
            QToolButton#titleBarControl:hover {
                background: #e5e5e5;
                color: #1a1a1a;
                border-color: transparent;
            }
            QToolButton#titleBarControl:pressed {
                background: #d5d5d5;
                color: #000000;
                border-color: transparent;
            }
            QToolButton#titleBarClose:hover {
                background: #e81123;
                color: #ffffff;
                border-color: transparent;
            }
            QToolButton#titleBarClose:pressed {
                background: #bf0f1d;
                color: #ffffff;
                border-color: transparent;
            }
            QMenuBar#appMenuBar {
                background: #cad0d6;
                border-bottom: 1px solid #b2bac4;
                padding: 4px 8px;
            }
            QMenuBar#appMenuBar::item {
                padding: 6px 10px;
                border-radius: 8px;
                background: transparent;
                color: #000000;
            }
            QMenuBar#appMenuBar::item:selected {
                background: #bcc4cd;
            }
            QMenu {
                background: #f4f6f9;
                color: #000000;
                border: 1px solid #d9dee6;
                padding: 0px;
                margin: 0px;
            }
            QMenu::item {
                padding: 7px 22px 7px 12px;
                border-radius: 6px;
            }
            QMenu::item:selected {
                background: #e7ebf0;
            }
            QTabWidget#workspaceTabs::pane {
                border-left: 1px solid #dbe2ea;
                border-right: 1px solid #dbe2ea;
                border-bottom: 1px solid #dbe2ea;
                border-top: none;
                border-radius: 0px;
                background: #ffffff;
                top: 0px;
            }
            QTabWidget#workspaceTabs QTabBar {
                qproperty-drawBase: 0;
                border: none;
            }
            QTabWidget#workspaceTabs QTabBar::tab {
                background: #e7ecf3;
                color: #243447;
                border: 1px solid #dbe2ea;
                border-bottom: none;
                padding: 8px 40px 8px 12px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
            }
            QTabWidget#workspaceTabs QTabBar::tab:selected {
                background: #ffffff;
                color: #0f172a;
            }
            QTabWidget#workspaceTabs QTabBar::tab:hover {
                background: #dde6f1;
            }
            QTabWidget#workspaceTabs QTabBar::close-button {
                image: url("__CLOSE_ICON__");
                subcontrol-origin: padding;
                subcontrol-position: right;
                width: 12px;
                height: 12px;
                margin-right: 5px;
            }
            QTabWidget#workspaceTabs QTabBar::close-button:hover {
                background: #e2e8f0;
                border-radius: 2px;
            }
            QTabWidget#taskTabs::pane {
                border: 1px solid #dbe2ea;
                border-top-left-radius: 0px;
                border-top-right-radius: 0px;
                border-bottom-left-radius: 10px;
                border-bottom-right-radius: 10px;
                background: #ffffff;
                bottom: -1px;
            }
            QTabWidget#taskTabs QTabBar::tab {
                background: #e7ecf3;
                color: #243447;
                border: 1px solid #dbe2ea;
                border-top: none;
                padding: 8px 42px 8px 12px;
                margin-right: 4px;
                border-top-left-radius: 0px;
                border-top-right-radius: 0px;
                border-bottom-left-radius: 8px;
                border-bottom-right-radius: 8px;
            }
            QTabWidget#taskTabs QTabBar::tab:selected {
                background: #ffffff;
                color: #0f172a;
            }
            QTabWidget#taskTabs QTabBar::tab:hover {
                background: #dde6f1;
            }
            QTabWidget#taskTabs QTabBar::close-button {
                image: url("__CLOSE_ICON__");
                subcontrol-origin: padding;
                subcontrol-position: right;
                width: 12px;
                height: 12px;
                right: 14px;
            }
            QTabWidget#taskTabs QTabBar::close-button:hover {
                background: #e2e8f0;
                border-radius: 2px;
            }
            QSplitter::handle {
                background: #e5eaf1;
                width: 1px;
            }
            QTreeWidget, QListWidget {
                background: #ffffff;
                border: 1px solid #dbe2ea;
                border-radius: 10px;
                outline: 0;
                padding: 4px;
            }
            QTreeWidget::item, QListWidget::item {
                border-radius: 6px;
                padding: 6px;
                margin: 1px;
            }
            QTreeWidget::item:selected, QListWidget::item:selected {
                background: #dce9ff;
                color: #0f172a;
            }
            QPushButton {
                background: #ffffff;
                color: #1f2937;
                border: 1px solid #cfd9e5;
                border-radius: 10px;
                padding: 8px 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: #f4f8ff;
                border-color: #b7c8df;
            }
            QPushButton:pressed {
                background: #eaf1fb;
            }
            QPushButton:disabled {
                color: #95a1b1;
                background: #f4f6f8;
                border-color: #dfe5ec;
            }
            QLabel#startTitle {
                font-size: 24px;
                font-weight: 700;
                color: #0f172a;
            }
            QLabel#sectionTitle {
                font-size: 14px;
                font-weight: 700;
                color: #334155;
                margin-top: 4px;
                margin-bottom: 2px;
            }
            QWidget#leftPanel, QWidget#rightPanel {
                background: #f8fafc;
                border: 1px solid #dbe2ea;
                border-radius: 12px;
            }
            QPushButton#exampleCard {
                background: #f8fbff;
                border: 1px dashed #c8d7ea;
                border-radius: 12px;
            }
            QPushButton#panePlusButton {
                background: transparent;
                border: none;
                color: #324860;
                font-size: 18px;
                font-weight: 600;
                padding: 0px;
            }
            QPushButton#panePlusButton:hover {
                color: #111827;
                background: transparent;
                border: none;
            }
            QPushButton#panePlusButton:pressed {
                color: #0f172a;
                background: transparent;
                border: none;
            }
            QToolButton#dockAllButton, QToolButton#dockBackButton {
                background: transparent;
                border: none;
                padding: 0px;
            }
            QToolButton#dockAllButton:hover, QToolButton#dockBackButton:hover {
                background: #eef3fa;
                border: 1px solid #d4dbe5;
                border-radius: 6px;
            }
            """

    def set_theme(self, theme: str):
        if theme not in ("light", "dark"):
            return
        if self.current_theme == theme:
            return
        self.current_theme = theme
        self._apply_modern_theme()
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

        old_dir = ws.project_dir
        new_dir = old_dir.parent / new_name

        if old_dir.name != new_name:
            if new_dir.exists():
                QMessageBox.warning(
                    self,
                    "Rename failed",
                    f"Folder already exists:\n{new_dir}",
                )
                return
            try:
                old_dir.rename(new_dir)
            except Exception as ex:
                QMessageBox.critical(
                    self,
                    "Rename failed",
                    f"Cannot rename project folder:\n{old_dir}\n\nto\n{new_dir}\n\n{ex}",
                )
                return
            ws.project_dir = new_dir
            old_resolved = old_dir.resolve()
            new_resolved = new_dir.resolve()
            self.recent_projects = [
                new_resolved if p.resolve() == old_resolved else p for p in self.recent_projects
            ]
            self.refresh_recent_list()

        ws.project.name = new_name
        self.workspace_tabs.setTabText(idx, new_name)
        try:
            save_project(ws.project_dir, ws.project)
        except Exception as ex:
            QMessageBox.warning(self, "BetonCheck", f"Project renamed but save failed: {ex}")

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

        filem = menubar.addMenu("File")

        a_new = QAction("New project", self)
        a_new.triggered.connect(self.new_project)
        filem.addAction(a_new)

        a_open = QAction("Open project...", self)
        a_open.triggered.connect(self.open_project)
        filem.addAction(a_open)

        a_open_example = QAction("Open Example...", self)
        a_open_example.triggered.connect(self.open_example)
        filem.addAction(a_open_example)

        a_save = QAction("Save", self)
        a_save.triggered.connect(self.save)
        filem.addAction(a_save)

        a_save_as = QAction("Save as...", self)
        a_save_as.triggered.connect(self.save_as)
        filem.addAction(a_save_as)

        filem.addSeparator()

        a_exit = QAction("Exit", self)
        a_exit.triggered.connect(self.close)
        filem.addAction(a_exit)

        settingsm = menubar.addMenu("Settings")
        self._build_settings_menu(settingsm)

        aboutm = menubar.addMenu("About")

        a_about_program = QAction("Program", self)
        a_about_program.triggered.connect(self.show_program_info)
        aboutm.addAction(a_about_program)

        a_version = QAction("Version check", self)
        a_version.triggered.connect(self.show_version_info)
        aboutm.addAction(a_version)

    def _build_settings_menu(self, menu: QMenu):
        language_menu = menu.addMenu("Language")
        language_group = QActionGroup(self)
        language_group.setExclusive(True)
        for label, checked in (("EN", True), ("SI", False)):
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(checked)
            language_group.addAction(action)
            language_menu.addAction(action)

        standard_menu = menu.addMenu("Standard")
        std_ec2 = QAction("EC2", self)
        std_ec2.setCheckable(True)
        std_ec2.setChecked(True)
        standard_menu.addAction(std_ec2)

        units_menu = menu.addMenu("Units")
        units_group = QActionGroup(self)
        units_group.setExclusive(True)
        for label, checked in (("m, cm, mm", True), ("kN, N", False)):
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(checked)
            units_group.addAction(action)
            units_menu.addAction(action)

        display_menu = menu.addMenu("Display")
        theme_menu = display_menu.addMenu("Theme")
        self.theme_light_action = QAction("Light", self)
        self.theme_light_action.setCheckable(True)
        self.theme_light_action.setChecked(self.current_theme == "light")
        self.theme_light_action.triggered.connect(lambda checked: self.set_theme("light") if checked else None)
        self.theme_dark_action = QAction("Dark", self)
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

        self.show_start_tab_action = QAction("Show starting tab", self)
        self.show_start_tab_action.setCheckable(True)
        self.show_start_tab_action.setChecked(True)
        self.show_start_tab_action.toggled.connect(self.toggle_start_tab)
        display_menu.addAction(self.show_start_tab_action)

        project_path_action = QAction("Project path...", self)
        project_path_action.triggered.connect(self.set_default_project_root)
        menu.addAction(project_path_action)

        publish_action = QAction("Publish path...", self)
        publish_action.triggered.connect(lambda: QMessageBox.information(self, "BetonCheck", "Publish settings will be added here."))
        menu.addAction(publish_action)

        profile_action = QAction("Profile", self)
        profile_action.triggered.connect(lambda: QMessageBox.information(self, "BetonCheck", "Profile settings will be added here."))
        menu.addAction(profile_action)

    def set_default_project_root(self):
        d = QFileDialog.getExistingDirectory(self, "Set default project path")
        if not d:
            return
        self.default_project_root = Path(d).expanduser().resolve()
        QMessageBox.information(
            self,
            "BetonCheck",
            f"Default project path set to:\n{self.default_project_root}\n\nNew project will auto-create as N_project.",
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
        monitor_id = data.get("startup_monitor")
        if isinstance(monitor_id, str) and monitor_id.strip():
            self.startup_monitor_id = monitor_id

    def _save_ui_settings(self):
        data = {"startup_monitor": self.startup_monitor_id}
        self._ui_settings_file().write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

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
            primary_action = QAction("Primary monitor", self)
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

    def _build_start_tab(self) -> QWidget:
        page = QWidget()
        root = QHBoxLayout(page)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(14)

        left = QWidget()
        left.setObjectName("leftPanel")
        left.setMinimumWidth(220)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(12, 12, 12, 12)
        left_layout.setSpacing(10)

        title = QLabel("Start")
        title.setObjectName("startTitle")
        left_layout.addWidget(title)

        new_btn = QPushButton("New project")
        new_btn.clicked.connect(self.new_project)
        left_layout.addWidget(new_btn)

        open_btn = QPushButton("Open project")
        open_btn.clicked.connect(self.open_project)
        left_layout.addWidget(open_btn)

        recent_title = QLabel("Recent projects")
        recent_title.setObjectName("sectionTitle")
        left_layout.addWidget(recent_title)
        self.recent_list = QListWidget()
        self.recent_list.setAlternatingRowColors(True)
        self.recent_list.itemDoubleClicked.connect(self.open_recent_project)
        left_layout.addWidget(self.recent_list, 1)

        root.addWidget(left, 0)

        right = QWidget()
        right.setObjectName("rightPanel")
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(12, 12, 12, 12)
        right_layout.setSpacing(10)

        examples_title = QLabel("Example tasks")
        examples_title.setObjectName("sectionTitle")
        right_layout.addWidget(examples_title)

        grid_holder = QWidget()
        grid = QGridLayout(grid_holder)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)

        examples = ["Slab - ULS", "Beam - SLS", "Shear slab"]
        for i, name in enumerate(examples):
            btn = QPushButton(name)
            btn.setObjectName("exampleCard")
            btn.setMinimumSize(150, 100)
            btn.clicked.connect(self.new_project)
            grid.addWidget(btn, i // 4, i % 4)

        for i in range(len(examples), 8):
            ph = QPushButton("...")
            ph.setObjectName("exampleCard")
            ph.setEnabled(False)
            ph.setMinimumSize(150, 100)
            grid.addWidget(ph, i // 4, i % 4)

        right_layout.addWidget(grid_holder, 1)

        root.addWidget(right, 1)
        return page

    def _create_project_tab(self) -> tuple[QWidget, ProjectUi]:
        page = QWidget()
        root = QVBoxLayout(page)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        root.addWidget(splitter)

        tree = QTreeWidget()
        tree.setHeaderLabels(["Project"])
        tree.setMinimumWidth(230)
        tree.setAlternatingRowColors(True)
        tree.itemSelectionChanged.connect(self.on_tree_select)
        splitter.addWidget(tree)

        right = QWidget()
        right_layout = QVBoxLayout(right)

        task_stack = QStackedWidget()
        placeholder = QWidget()
        ph_lay = QVBoxLayout(placeholder)
        ph_lay.addWidget(QLabel("Main window showing tasks"), alignment=Qt.AlignCenter)
        task_stack.addWidget(placeholder)

        task_tabs = QTabWidget()
        task_tabs.setObjectName("taskTabs")
        task_tabs.setTabPosition(QTabWidget.South)
        task_tabs.setTabsClosable(True)
        task_tabs.setMovable(True)
        task_tabs.tabCloseRequested.connect(self.on_task_tab_close)
        task_tabs.currentChanged.connect(self.on_task_tab_changed)
        task_tabs.tabBar().tabMoved.connect(self.on_task_tab_moved)
        task_tabs.addTab(task_stack, "Task area")
        task_tabs.tabBar().setTabButton(0, QTabBar.ButtonPosition.RightSide, None)

        right_layout.addWidget(task_tabs)
        splitter.addWidget(right)
        splitter.setStretchFactor(1, 1)

        return page, ProjectUi(tree=tree, task_tabs=task_tabs, task_stack=task_stack)

    def show_program_info(self):
        QMessageBox.information(
            self,
            "About BetonCheck",
            "BetonCheck\nAuthor: BetonCheck team\nLicense: MIT",
        )

    def show_version_info(self):
        QMessageBox.information(self, "Version", f"Current version: {APP_VERSION}")

    def show_diagnostics(self):
        dlg = DiagnosticsDialog(self)
        dlg.exec()

    def toggle_start_tab(self, enabled: bool):
        if enabled:
            if self.workspace_tabs.indexOf(self.start_tab) == -1:
                self.workspace_tabs.insertTab(0, self.start_tab, "Start")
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
        self.workspace_projects.pop(widget, None)
        self.workspace_tabs.removeTab(index)
        self._position_tabbar_buttons()
        self._update_workspace_tab_mobility()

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

    def open_project_in_workspace(self, project_dir: Path, project: Project):
        existing_tab = self._find_open_project_tab_by_dir(project_dir)
        if existing_tab is not None:
            idx = self.workspace_tabs.indexOf(existing_tab)
            if idx >= 0:
                self.workspace_tabs.setCurrentIndex(idx)
            return

        tab, ui = self._create_project_tab()
        ws = WorkspaceProject(project_dir=project_dir, project=project, ui=ui)
        self.workspace_projects[tab] = ws
        idx = self.workspace_tabs.addTab(tab, project.name)
        self.workspace_tabs.setCurrentIndex(idx)

        self.refresh_tree(ws)
        self._position_tabbar_buttons()
        self._update_workspace_tab_mobility()
        self._update_task_tab_mobility(ws)

    def new_project(self):
        if self.default_project_root is not None:
            root = self.default_project_root
            try:
                root.mkdir(parents=True, exist_ok=True)
            except Exception as ex:
                QMessageBox.critical(self, "BetonCheck", f"Cannot create/access default project path:\n{root}\n\n{ex}")
                return

            project_name = self._next_auto_project_name(root)
            project_dir = root / project_name
            project = Project(name=project_name)
            save_project(project_dir, project)
            self._push_recent_project(project_dir)
            self.open_project_in_workspace(project_dir, project)
            return

        dlg = NewProjectDialog(self)
        if dlg.exec() != QDialog.Accepted:
            return

        project_name, base_path = dlg.get_values()
        if not project_name:
            QMessageBox.warning(self, "BetonCheck", "Please enter project name.")
            return
        if not base_path:
            QMessageBox.warning(self, "BetonCheck", "Please enter or choose project path.")
            return

        root_path = Path(base_path).expanduser()
        project_dir = root_path / project_name

        if project_dir.exists() and (project_dir / "project.json").exists():
            overwrite = QMessageBox.question(
                self,
                "Project exists",
                f"Project already exists at:\n{project_dir}\n\nOpen existing project?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if overwrite == QMessageBox.Yes:
                self._open_project_path(project_dir)
            return

        project = Project(name=project_name)
        save_project(project_dir, project)
        self._push_recent_project(project_dir)
        self.open_project_in_workspace(project_dir, project)

    def open_project(self):
        d = QFileDialog.getExistingDirectory(self, "Open project folder")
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
            project = load_project(project_path)
        except Exception as ex:
            QMessageBox.critical(self, "Error", f"Cannot open project: {ex}")
            return

        self._push_recent_project(project_path)
        self.open_project_in_workspace(project_path, project)

    def _push_recent_project(self, p: Path):
        p = p.resolve()
        self.recent_projects = [x for x in self.recent_projects if x != p]
        self.recent_projects.insert(0, p)
        self.recent_projects = self.recent_projects[:10]
        self.refresh_recent_list()

    def refresh_recent_list(self):
        self.recent_list.clear()
        for p in self.recent_projects:
            item = QListWidgetItem(str(p))
            item.setData(Qt.UserRole, str(p))
            self.recent_list.addItem(item)

    def open_recent_project(self, item: QListWidgetItem):
        raw = item.data(Qt.UserRole)
        if not raw:
            return
        p = Path(raw)
        if not p.exists():
            QMessageBox.warning(self, "BetonCheck", "Recent project path no longer exists.")
            self.recent_projects = [x for x in self.recent_projects if x != p]
            self.refresh_recent_list()
            return
        self._open_project_path(p)

    def save(self):
        ws = self._current_workspace()
        if not ws:
            return
        save_project(ws.project_dir, ws.project)

    def save_as(self):
        ws = self._current_workspace()
        if not ws:
            QMessageBox.information(self, "BetonCheck", "Open a project first.")
            return

        d = QFileDialog.getExistingDirectory(self, "Save project as")
        if not d:
            return

        ws.project_dir = Path(d)
        ws.project.name = ws.project_dir.name
        save_project(ws.project_dir, ws.project)
        self._push_recent_project(ws.project_dir)
        tab = next((t for t, v in self.workspace_projects.items() if v is ws), None)
        if tab is not None:
            idx = self.workspace_tabs.indexOf(tab)
            if idx >= 0:
                self.workspace_tabs.setTabText(idx, ws.project.name)

    def add_task(self):
        ws = self._current_workspace()
        if not ws:
            QMessageBox.information(self, "BetonCheck", "Open or create a project first.")
            return

        task_def = all_tasks().get("shear_slab")
        if not task_def:
            QMessageBox.critical(self, "Error", "Task shear_slab is not registered.")
            return

        t = TaskInstance(definition_id=task_def.meta.id, title=task_def.meta.name)

        e = Element(name="Element 1")
        e.inputs = task_def.default_element_inputs()
        e.chosen_reinf = task_def.default_chosen_reinf()
        t.elements.append(e)

        ws.project.tasks.append(t)
        save_project(ws.project_dir, ws.project)
        self.refresh_tree(ws)

    def refresh_tree(self, ws: WorkspaceProject):
        tree = ws.ui.tree
        tree.clear()

        system = QTreeWidgetItem(["System"])
        system.setData(0, Qt.UserRole, ("group", "system"))
        tree.addTopLevelItem(system)

        for title, item_id in (("Project info", "project_info"), ("Materials", "materials"), ("Geometry", "geometry")):
            child = QTreeWidgetItem([title])
            child.setData(0, Qt.UserRole, ("fixed", item_id))
            system.addChild(child)

        slab_design = QTreeWidgetItem(["Slab design"])
        slab_design.setData(0, Qt.UserRole, ("group", "slab_design"))
        tree.addTopLevelItem(slab_design)

        for ti in ws.project.tasks:
            t_item = QTreeWidgetItem([ti.title])
            t_item.setData(0, Qt.UserRole, ("task", ti.id))
            slab_design.addChild(t_item)

        results = QTreeWidgetItem(["Results"])
        results.setData(0, Qt.UserRole, ("group", "results"))
        tree.addTopLevelItem(results)
        rep = QTreeWidgetItem(["Report"])
        rep.setData(0, Qt.UserRole, ("report", None))
        results.addChild(rep)

        tree.expandAll()
        tree.setCurrentItem(system.child(0))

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
        elif kind == "report":
            QMessageBox.information(self, "Report", "Report workflow will be available from the Results group.")

    def open_task(self, task_instance_id: str, ws: WorkspaceProject):
        self._rebuild_task_tab_index(ws)
        ti = next((t for t in ws.project.tasks if t.id == task_instance_id), None)
        if not ti:
            return

        existing_tab_index = ws.task_tab_by_id.get(task_instance_id)
        if existing_tab_index is not None and existing_tab_index < ws.ui.task_tabs.count():
            ws.ui.task_tabs.setCurrentIndex(existing_tab_index)
            return

        if ti.definition_id == "shear_slab":
            w = ShearSlabWidget(ti)
        else:
            w = QWidget()
            lay = QVBoxLayout(w)
            lay.addWidget(QLabel(f"Task '{ti.definition_id}' is not implemented yet."))

        idx = ws.ui.task_tabs.addTab(w, ti.title)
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
        if index == 0:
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
        for i in range(1, ws.ui.task_tabs.count()):
            widget = ws.ui.task_tabs.widget(i)
            task_id = widget.property("task_id") if widget is not None else None
            if isinstance(task_id, str) and task_id:
                remapped[task_id] = i
        ws.task_tab_by_id = remapped

    def on_task_tab_changed(self, index: int):
        task_tabs = self.sender()
        if not isinstance(task_tabs, QTabWidget):
            return
        ws = self._workspace_for_task_tabs(task_tabs)
        if index <= 0 or not ws:
            return
        title = ws.ui.task_tabs.tabText(index)
        matches = [t for t in ws.project.tasks if t.title == title]
        if not matches:
            return
        target = matches[0]

        root = ws.ui.tree.invisibleRootItem()
        for i in range(root.childCount()):
            group = root.child(i)
            for j in range(group.childCount()):
                child = group.child(j)
                kind, obj_id = child.data(0, Qt.UserRole) or (None, None)
                if kind == "task" and obj_id == target.id:
                    ws.ui.tree.setCurrentItem(child)
                    return

    def export_report(self):
        ws = self._current_workspace()
        if not ws:
            QMessageBox.information(self, "BetonCheck", "Open a project first.")
            return

        out, _ = QFileDialog.getSaveFileName(
            self,
            "Save PDF report",
            str(ws.project_dir / "report.pdf"),
            "PDF (*.pdf)",
        )
        if not out:
            return

        save_project(ws.project_dir, ws.project)
        try:
            build_project_report_pdf(Path(out), ws.project.to_dict())
            QMessageBox.information(self, "BetonCheck", "Report created.")
        except Exception as ex:
            QMessageBox.critical(self, "Error", f"Report export failed: {ex}")



