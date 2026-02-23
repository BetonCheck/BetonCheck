from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import (
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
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


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("BetonCheck")
        self.resize(1260, 760)

        self.project_dir: Optional[Path] = None
        self.project: Optional[Project] = None

        self.recent_projects: list[Path] = []
        self.workspace_tabs = QTabWidget()
        self.workspace_tabs.setTabsClosable(True)
        self.workspace_tabs.tabCloseRequested.connect(self.on_workspace_tab_close)
        self.setCentralWidget(self.workspace_tabs)

        self.start_tab = self._build_start_tab()
        self.workspace_tabs.addTab(self.start_tab, "Start")
        self.workspace_tabs.tabBar().setTabButton(0, QTabBar.ButtonPosition.RightSide, None)

        self.project_tab: Optional[QWidget] = None
        self.project_ui: Optional[ProjectUi] = None
        self.task_tab_by_id: dict[str, int] = {}

        self._make_actions()

    def _make_actions(self):
        menubar = self.menuBar()

        filem = menubar.addMenu("File")

        a_new = QAction("New project", self)
        a_new.triggered.connect(self.new_project)
        filem.addAction(a_new)

        a_open = QAction("Open project...", self)
        a_open.triggered.connect(self.open_project)
        filem.addAction(a_open)

        a_save = QAction("Save", self)
        a_save.triggered.connect(self.save)
        filem.addAction(a_save)

        a_save_as = QAction("Save as...", self)
        a_save_as.triggered.connect(self.save_as)
        filem.addAction(a_save_as)

        filem.addSeparator()

        a_add_task = QAction("Add task...", self)
        a_add_task.triggered.connect(self.add_task)
        filem.addAction(a_add_task)

        filem.addSeparator()

        a_report = QAction("Export report (PDF)...", self)
        a_report.triggered.connect(self.export_report)
        filem.addAction(a_report)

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

        left = QWidget()
        left.setMinimumWidth(220)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(8, 8, 8, 8)

        title = QLabel("Start")
        title.setStyleSheet("font-weight: 700; font-size: 16px;")
        left_layout.addWidget(title)

        new_btn = QPushButton("New project")
        new_btn.clicked.connect(self.new_project)
        left_layout.addWidget(new_btn)

        open_btn = QPushButton("Open project")
        open_btn.clicked.connect(self.open_project)
        left_layout.addWidget(open_btn)

        left_layout.addWidget(QLabel("Recent projects"))
        self.recent_list = QListWidget()
        self.recent_list.itemDoubleClicked.connect(self.open_recent_project)
        left_layout.addWidget(self.recent_list, 1)

        root.addWidget(left, 0)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(8, 8, 8, 8)

        right_layout.addWidget(QLabel("Example tasks"))

        grid_holder = QWidget()
        grid = QGridLayout(grid_holder)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)

        examples = ["Slab - ULS", "Beam - SLS", "Shear slab"]
        for i, name in enumerate(examples):
            btn = QPushButton(name)
            btn.setMinimumSize(150, 100)
            btn.clicked.connect(self.new_project)
            grid.addWidget(btn, i // 4, i % 4)

        for i in range(len(examples), 8):
            ph = QPushButton("...")
            ph.setEnabled(False)
            ph.setMinimumSize(150, 100)
            grid.addWidget(ph, i // 4, i % 4)

        right_layout.addWidget(grid_holder, 1)

        root.addWidget(right, 1)
        return page

    def _create_project_tab(self) -> tuple[QWidget, ProjectUi]:
        page = QWidget()
        root = QVBoxLayout(page)

        splitter = QSplitter(Qt.Horizontal)
        root.addWidget(splitter)

        tree = QTreeWidget()
        tree.setHeaderLabels(["Project"])
        tree.setMinimumWidth(230)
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
        task_tabs.setTabPosition(QTabWidget.South)
        task_tabs.setTabsClosable(True)
        task_tabs.tabCloseRequested.connect(self.on_task_tab_close)
        task_tabs.currentChanged.connect(self.on_task_tab_changed)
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
                self.workspace_tabs.tabBar().setTabButton(0, QTabBar.ButtonPosition.RightSide, None)
        else:
            idx = self.workspace_tabs.indexOf(self.start_tab)
            if idx >= 0:
                self.workspace_tabs.removeTab(idx)

    def on_workspace_tab_close(self, index: int):
        widget = self.workspace_tabs.widget(index)
        if widget is self.start_tab:
            return
        if widget is self.project_tab:
            self.project_tab = None
            self.project_ui = None
            self.project = None
            self.project_dir = None
            self.task_tab_by_id.clear()
        self.workspace_tabs.removeTab(index)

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
        d = QFileDialog.getExistingDirectory(self, "Select project folder")
        if not d:
            return
        self.project_dir = Path(d)
        self.project = Project(name=self.project_dir.name)
        save_project(self.project_dir, self.project)
        self._push_recent_project(self.project_dir)
        self.open_project_in_workspace()

    def open_project(self):
        d = QFileDialog.getExistingDirectory(self, "Open project folder")
        if not d:
            return
        self._open_project_path(Path(d))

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
            QMessageBox.information(self, "Report", "Use File -> Export report (PDF)...")

    def open_task(self, task_instance_id: str):
        if not self.project or not self.project_ui:
            return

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

        self.task_tab_by_id = {}
        for i in range(1, self.project_ui.task_tabs.count()):
            title = self.project_ui.task_tabs.tabText(i)
            if not self.project:
                continue
            task = next((t for t in self.project.tasks if t.title == title), None)
            if task:
                self.task_tab_by_id[task.id] = i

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



