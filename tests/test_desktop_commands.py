from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import QPointF, QMimeData, Qt, QTimer, QUrl
from PySide6.QtGui import QContextMenuEvent, QDropEvent
from PySide6.QtPdf import QPdfDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu

from betoncheck.core.models import Element, Project, TaskInstance, load_project_snapshot, project_path, save_project
from betoncheck.gui.main_window import MainWindow
from betoncheck.gui.results_overview import ResultsOverview
from betoncheck.localization import set_ui_language, tr
from betoncheck.reporting.pdf_report import build_project_report_pdf
from betoncheck.reporting.report_selection import prepare_report
from betoncheck.tasks.registry import get


class DesktopCommandTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.addCleanup(set_ui_language, "sl")
        temp = self.enterContext(TemporaryDirectory())
        self.root = Path(temp)
        self.enterContext(patch("betoncheck.gui.main_window.appdata_dir", return_value=self.root))
        self.window = MainWindow()
        self.enterContext(patch.object(self.window, "_confirm_close", return_value=True))
        self.addCleanup(self.window.close)
        definition = get("sls_rect")
        self.first = self.open_workspace("A", [TaskInstance(
            definition_id="sls_rect", title="Nosilec", elements=[Element(inputs=definition.default_element_inputs())],
        )])
        self.second = self.open_workspace("B", [])
        self.window.show()
        self.window.activateWindow()
        QTest.qWait(20)

    def open_workspace(self, name, tasks):
        folder = self.root / name
        project = Project(name=name, tasks=tasks)
        self.window.open_project_in_workspace(folder, project, save_project(folder, project))
        return self.window._current_workspace()

    def test_project_context_targets_clicked_tab_and_honors_cancel(self):
        clicked = self.window._find_open_project_tab_by_dir(self.first.project_dir)
        self.first.project.report_notes = "Spremenjeno"
        self.window._refresh_workspace_status(self.first)
        self.second.project.report_notes = "Druga sprememba"
        self.assertTrue(self.window.workspace_tabs.tabText(self.window.workspace_tabs.indexOf(clicked)).endswith("*"))
        menu = self.window._workspace_tab_context(clicked)
        actions = {action.text(): action for action in menu.actions() if not action.isSeparator()}
        actions[tr("Shrani")].trigger()
        self.assertEqual(load_project_snapshot(self.first.project_dir)[0].report_notes, "Spremenjeno")
        self.assertEqual(load_project_snapshot(self.second.project_dir)[0].report_notes, "")
        self.assertIs(self.window._current_workspace(), self.second)
        actions[tr("Kopiraj celotno pot projektne datoteke")].trigger()
        self.assertEqual(QApplication.clipboard().text(), str(project_path(self.first.project_dir)))
        with patch.object(self.window, "_confirm_close", return_value=False) as confirm:
            actions[tr("Zapri")].trigger()
            confirm.assert_called_once_with(self.first)
        self.assertIsNotNone(self.window._find_open_project_tab_by_dir(self.first.project_dir))
        menu.deleteLater()

    def test_cross_project_paste_uses_independent_input_snapshot(self):
        source = self.first.project.tasks[0]
        self.window._copy_control(self.first, source)
        source.elements[0].inputs["b"] = 999
        self.window._paste_control(self.second)
        self.window._paste_control(self.second)
        first, second = self.second.project.tasks
        self.assertEqual(first.elements[0].inputs["b"], 300)
        self.assertNotEqual(first.id, second.id)
        self.assertNotEqual(first.elements[0].id, source.elements[0].id)
        first.elements[0].inputs["b"] = 200
        self.assertEqual(second.elements[0].inputs["b"], 300)
        self.assertFalse(first.elements[0].results)

    def test_find_and_middle_click_use_the_active_window(self):
        QTest.keyClick(self.window, Qt.Key_F, Qt.ControlModifier)
        self.app.processEvents()
        self.assertIsInstance(self.second.ui.task_tabs.currentWidget(), ResultsOverview)
        bar = self.second.ui.task_tabs.tabBar()
        active = bar.currentIndex()
        QTest.mouseClick(bar, Qt.MiddleButton, pos=bar.tabRect(active).center())
        self.assertEqual(bar.count(), 1)
        self.assertIs(self.window._current_workspace(), self.second)
        QTest.keyClick(self.window, Qt.Key_Tab, Qt.ControlModifier | Qt.ShiftModifier)
        self.assertIs(self.window._current_workspace(), self.first)

    def test_restore_saved_session_does_not_duplicate_projects(self):
        self.window.open_task(self.first.project.tasks[0].id, self.first)
        self.window.open_fixed_page("results_overview", self.second)
        self.window.close()
        resumed = MainWindow()
        self.addCleanup(resumed.close)
        resumed.restore_last_session()
        resumed.restore_last_session()
        self.assertEqual(len(resumed.workspace_projects), 2)
        self.assertIsInstance(resumed._current_workspace().ui.task_tabs.currentWidget(), ResultsOverview)
        first_tab = resumed._find_open_project_tab_by_dir(self.first.project_dir)
        self.assertEqual(resumed._workspace_for_tab(first_tab).ui.task_tabs.currentWidget().property("task_id"),
                         self.first.project.tasks[0].id)

    def test_chapter_page_break_survives_reload_and_starts_a_new_page(self):
        tasks = [TaskInstance(definition_id="sls_rect", title=title) for title in ("Prvo poglavje", "Drugo poglavje")]
        project = Project(name="Prelom", tasks=tasks)
        document = QPdfDocument()
        chapter_pages = []
        for enabled in (False, True):
            project.report_configuration = {"chapters": {tasks[1].id: {"page_break_before": enabled}}}
            normalized = Project.from_dict(project.to_dict())
            report = prepare_report(normalized.to_dict(), self.root, sketches=False, detailed=False)
            output = self.root / f"porocilo-{enabled}.pdf"
            build_project_report_pdf(output, report)
            document.load(str(output))
            self.assertEqual(document.status(), QPdfDocument.Status.Ready)
            chapter_pages.append(next(index for index in range(2, document.pageCount())
                                      if "Drugo poglavje" in document.getAllText(index).text()))
            document.close()
        self.assertEqual(chapter_pages, [2, 3])

    def test_right_click_displays_localized_project_menu_without_activating_tab(self):
        bar = self.window.workspace_tabs.tabBar()
        clicked = self.window._find_open_project_tab_by_dir(self.first.project_dir)
        point = bar.tabRect(self.window.workspace_tabs.indexOf(clicked)).center()
        for language, open_folder in (("sl", "Odpri mapo projekta"), ("en", "Open project folder")):
            set_ui_language(language)
            seen = []

            def close_menu():
                menu = QApplication.activePopupWidget()
                if isinstance(menu, QMenu):
                    seen.extend(action.text() for action in menu.actions())
                    menu.close()

            QTimer.singleShot(30, close_menu)
            QApplication.sendEvent(bar, QContextMenuEvent(QContextMenuEvent.Mouse, point, bar.mapToGlobal(point)))
            self.assertIn(open_folder, seen)
            self.assertIs(self.window._current_workspace(), self.second)

    def test_drop_of_saved_document_activates_existing_project(self):
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(project_path(self.first.project_dir))),
                      QUrl.fromLocalFile(str(self.first.project_dir))])
        event = QDropEvent(QPointF(15, 140), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
        self.window.dropEvent(event)
        self.assertTrue(event.isAccepted())
        self.assertEqual(len(self.window.workspace_projects), 2)
        self.assertIs(self.window._current_workspace(), self.first)

    def test_drawing_publication_only_enables_drawings_for_the_selected_check(self):
        task = self.first.project.tasks[0]
        item = task.elements[0]
        task.include_in_report = False
        self.first.project.report_configuration = {"sketches": False, "level": "summary", "chapters": {
            task.id: {"excluded_elements": [item.id]},
        }}
        other = TaskInstance(definition_id="sls_rect", title="Druga kontrola")
        self.first.project.tasks.append(other)
        self.window._publish_selection(self.first, task, item, sketches=True)
        snapshot = Project.from_dict(self.first.project.to_dict())
        prepared = prepare_report(snapshot.to_dict(), self.first.project_dir, sketches=False, detailed=False)
        selected, background = prepared["tasks"]
        self.assertFalse(prepared["report_sketches"])
        self.assertEqual(selected["report_level"], "standard")
        self.assertTrue(selected["report_chapter_sketches"])
        self.assertEqual(selected["elements"][0]["id"], item.id)
        self.assertEqual(background["report_level"], "summary")
        self.assertIsNone(background["report_chapter_sketches"])
