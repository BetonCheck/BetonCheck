from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import (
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
    QMessageBox,
    QMenu,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QTabBar,
    QTabWidget,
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


@dataclass
class ProjectUi:
    tree: QTreeWidget
    task_tabs: QTabWidget
    task_stack: QStackedWidget


class DetachedTabWindow(QMainWindow):
    reattach_requested = Signal(QWidget, str)

    def __init__(self, content: QWidget, title: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._tab_title = title
        self.setWindowTitle(f"BetonCheck - {title}")
        self.resize(1100, 700)
        self.setCentralWidget(content)

    def closeEvent(self, event):
        content = self.takeCentralWidget()
        if content is not None:
            self.reattach_requested.emit(content, self._tab_title)
        event.accept()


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
        self.setWindowTitle("BetonCheck")
        self.resize(1260, 760)

        self.project_dir: Optional[Path] = None
        self.project: Optional[Project] = None

        self.recent_projects: list[Path] = []
        self.workspace_tabs = QTabWidget()
        self.workspace_tabs.setObjectName("workspaceTabs")
        self.workspace_tabs.setTabsClosable(True)
        self.workspace_tabs.setMovable(True)
        self.workspace_tabs.tabCloseRequested.connect(self.on_workspace_tab_close)
        self.workspace_tabs.tabBarDoubleClicked.connect(self.on_workspace_tab_double_click)
        self.new_project_tab_btn = QPushButton("+")
        self.new_project_tab_btn.setObjectName("newProjectTabButton")
        self.new_project_tab_btn.setFixedSize(24, 24)
        self.new_project_tab_btn.setToolTip("New project")
        self.new_project_tab_btn.clicked.connect(self.new_project)
        self.workspace_tabs.setCornerWidget(self.new_project_tab_btn, Qt.TopRightCorner)
        self.setCentralWidget(self.workspace_tabs)

        self.start_tab = self._build_start_tab()
        self.workspace_tabs.addTab(self.start_tab, "Start")

        self.project_tab: Optional[QWidget] = None
        self.project_ui: Optional[ProjectUi] = None
        self.task_tab_by_id: dict[str, int] = {}
        self.detached_workspace_tabs: dict[QWidget, DetachedTabWindow] = {}

        self._make_actions()
        self._apply_modern_theme()

    def _apply_modern_theme(self):
        close_icon_path = (Path(__file__).resolve().parent / "assets" / "close_tab.svg").as_posix()
        style = """
            QMainWindow {
                background: #f3f5f8;
                color: #1f2937;
            }
            QMenuBar {
                background: #ffffff;
                border-bottom: 1px solid #dbe2ea;
                padding: 4px 8px;
            }
            QMenuBar::item {
                padding: 6px 10px;
                border-radius: 8px;
                background: transparent;
            }
            QMenuBar::item:selected {
                background: #e9eff8;
            }
            QMenu {
                background: #ffffff;
                border: 1px solid #dbe2ea;
                padding: 4px;
            }
            QMenu::item {
                padding: 7px 12px;
                border-radius: 6px;
            }
            QMenu::item:selected {
                background: #e9eff8;
            }
            QTabWidget#workspaceTabs::pane {
                border: 1px solid #dbe2ea;
                border-radius: 0px;
                background: #ffffff;
                top: -1px;
            }
            QTabWidget#workspaceTabs QTabBar::tab {
                background: #e7ecf3;
                color: #243447;
                border: 1px solid #dbe2ea;
                border-bottom: none;
                padding: 8px 42px 8px 12px;
                margin-right: 4px;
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
                right: 14px;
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
            QPushButton#newProjectTabButton {
                border-radius: 6px;
                padding: 0px;
                min-width: 24px;
                min-height: 24px;
                max-width: 24px;
                max-height: 24px;
                font-size: 18px;
                font-weight: 500;
            }
            """
        self.setStyleSheet(style.replace("__CLOSE_ICON__", close_icon_path))

    def _make_actions(self):
        menubar = self.menuBar()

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
        light = QAction("Light", self)
        light.setCheckable(True)
        light.setChecked(True)
        dark = QAction("Dark", self)
        dark.setCheckable(True)
        display_group = QActionGroup(self)
        display_group.setExclusive(True)
        display_group.addAction(light)
        display_group.addAction(dark)
        display_menu.addAction(light)
        display_menu.addAction(dark)

        self.show_start_tab_action = QAction("Show starting tab", self)
        self.show_start_tab_action.setCheckable(True)
        self.show_start_tab_action.setChecked(True)
        self.show_start_tab_action.toggled.connect(self.toggle_start_tab)
        display_menu.addAction(self.show_start_tab_action)

        publish_action = QAction("Publish path...", self)
        publish_action.triggered.connect(lambda: QMessageBox.information(self, "BetonCheck", "Publish settings will be added here."))
        menu.addAction(publish_action)

        profile_action = QAction("Profile", self)
        profile_action.triggered.connect(lambda: QMessageBox.information(self, "BetonCheck", "Profile settings will be added here."))
        menu.addAction(profile_action)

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

    def on_workspace_tab_close(self, index: int):
        widget = self.workspace_tabs.widget(index)
        if widget is self.start_tab:
            self.show_start_tab_action.setChecked(False)
        if widget is self.project_tab:
            self.project_tab = None
            self.project_ui = None
            self.project = None
            self.project_dir = None
            self.task_tab_by_id.clear()
        self.workspace_tabs.removeTab(index)

    def on_workspace_tab_double_click(self, index: int):
        if index < 0:
            return

        widget = self.workspace_tabs.widget(index)
        if widget is None or widget is self.start_tab:
            return
        if widget in self.detached_workspace_tabs:
            return

        title = self.workspace_tabs.tabText(index)
        self.workspace_tabs.removeTab(index)

        detached = DetachedTabWindow(widget, title, self)
        detached.reattach_requested.connect(self.reattach_workspace_tab)
        detached.show()
        self.detached_workspace_tabs[widget] = detached

    def reattach_workspace_tab(self, widget: QWidget, title: str):
        detached = self.detached_workspace_tabs.pop(widget, None)
        if detached is not None:
            detached.deleteLater()

        idx = self.workspace_tabs.addTab(widget, title)
        self.workspace_tabs.setCurrentIndex(idx)

    def open_project_in_workspace(self):
        if not self.project:
            return

        if not self.project_tab or not self.project_ui:
            self.project_tab, self.project_ui = self._create_project_tab()
            self.workspace_tabs.addTab(self.project_tab, self.project.name)
        else:
            idx = self.workspace_tabs.indexOf(self.project_tab)
            if idx >= 0:
                self.workspace_tabs.setTabText(idx, self.project.name)

        self.refresh_tree()
        idx = self.workspace_tabs.indexOf(self.project_tab)
        if idx >= 0:
            self.workspace_tabs.setCurrentIndex(idx)

    def new_project(self):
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
        self.project_dir = root_path / project_name

        if self.project_dir.exists() and (self.project_dir / "project.json").exists():
            overwrite = QMessageBox.question(
                self,
                "Project exists",
                f"Project already exists at:\n{self.project_dir}\n\nOpen existing project?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if overwrite == QMessageBox.Yes:
                self._open_project_path(self.project_dir)
            return

        self.project = Project(name=project_name)
        save_project(self.project_dir, self.project)
        self._push_recent_project(self.project_dir)
        self.open_project_in_workspace()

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
        self.project_dir = project_path
        try:
            self.project = load_project(self.project_dir)
        except Exception as ex:
            QMessageBox.critical(self, "Error", f"Cannot open project: {ex}")
            return

        self._push_recent_project(project_path)
        self.open_project_in_workspace()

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
        if not self.project_dir or not self.project:
            return
        save_project(self.project_dir, self.project)

    def save_as(self):
        if not self.project:
            QMessageBox.information(self, "BetonCheck", "Open a project first.")
            return

        d = QFileDialog.getExistingDirectory(self, "Save project as")
        if not d:
            return

        self.project_dir = Path(d)
        self.project.name = self.project_dir.name
        self.save()
        self._push_recent_project(self.project_dir)
        self.open_project_in_workspace()

    def add_task(self):
        if not self.project:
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

        self.project.tasks.append(t)
        self.save()
        self.refresh_tree()

    def refresh_tree(self):
        if not self.project or not self.project_ui:
            return

        tree = self.project_ui.tree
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

        for ti in self.project.tasks:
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
        if not self.project_ui:
            return

        items = self.project_ui.tree.selectedItems()
        if not items:
            return

        kind, obj_id = items[0].data(0, Qt.UserRole) or (None, None)
        if kind == "task":
            self.open_task(obj_id)
        elif kind == "report":
            QMessageBox.information(self, "Report", "Report workflow will be available from the Results group.")

    def open_task(self, task_instance_id: str):
        if not self.project or not self.project_ui:
            return

        self._rebuild_task_tab_index()
        ti = next((t for t in self.project.tasks if t.id == task_instance_id), None)
        if not ti:
            return

        existing_tab_index = self.task_tab_by_id.get(task_instance_id)
        if existing_tab_index is not None and existing_tab_index < self.project_ui.task_tabs.count():
            self.project_ui.task_tabs.setCurrentIndex(existing_tab_index)
            return

        if ti.definition_id == "shear_slab":
            w = ShearSlabWidget(ti)
        else:
            w = QWidget()
            lay = QVBoxLayout(w)
            lay.addWidget(QLabel(f"Task '{ti.definition_id}' is not implemented yet."))

        idx = self.project_ui.task_tabs.addTab(w, ti.title)
        self.project_ui.task_tabs.widget(idx).setProperty("task_id", task_instance_id)
        self.task_tab_by_id[task_instance_id] = idx
        self.project_ui.task_tabs.setCurrentIndex(idx)

    def on_task_tab_close(self, index: int):
        if not self.project_ui:
            return
        if index == 0:
            return

        widget = self.project_ui.task_tabs.widget(index)
        self.project_ui.task_tabs.removeTab(index)
        if widget:
            widget.deleteLater()

        self._rebuild_task_tab_index()

    def on_task_tab_moved(self, _from: int, _to: int):
        self._rebuild_task_tab_index()

    def _rebuild_task_tab_index(self):
        if not self.project_ui:
            return
        remapped: dict[str, int] = {}
        for i in range(1, self.project_ui.task_tabs.count()):
            widget = self.project_ui.task_tabs.widget(i)
            task_id = widget.property("task_id") if widget is not None else None
            if isinstance(task_id, str) and task_id:
                remapped[task_id] = i
        self.task_tab_by_id = remapped

    def on_task_tab_changed(self, index: int):
        if index <= 0 or not self.project_ui or not self.project:
            return
        title = self.project_ui.task_tabs.tabText(index)
        matches = [t for t in self.project.tasks if t.title == title]
        if not matches:
            return
        target = matches[0]

        root = self.project_ui.tree.invisibleRootItem()
        for i in range(root.childCount()):
            group = root.child(i)
            for j in range(group.childCount()):
                child = group.child(j)
                kind, obj_id = child.data(0, Qt.UserRole) or (None, None)
                if kind == "task" and obj_id == target.id:
                    self.project_ui.tree.setCurrentItem(child)
                    return

    def export_report(self):
        if not self.project_dir or not self.project:
            QMessageBox.information(self, "BetonCheck", "Open a project first.")
            return

        out, _ = QFileDialog.getSaveFileName(
            self,
            "Save PDF report",
            str(self.project_dir / "report.pdf"),
            "PDF (*.pdf)",
        )
        if not out:
            return

        self.save()
        try:
            build_project_report_pdf(Path(out), self.project.to_dict())
            QMessageBox.information(self, "BetonCheck", "Report created.")
        except Exception as ex:
            QMessageBox.critical(self, "Error", f"Report export failed: {ex}")



