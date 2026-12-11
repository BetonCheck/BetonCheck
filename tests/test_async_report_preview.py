from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from betoncheck.core.calculation import calculate_element
from betoncheck.core.models import Element, Project, STALE, TaskInstance, save_project
from betoncheck.gui.main_window import MainWindow
from betoncheck.gui.report_editor import ReportEditor
from betoncheck.localization import tr
from betoncheck.reporting.pdf_report import build_project_report_pdf
from betoncheck.tasks.registry import get
from preview_support import wait_for_preview


class AsyncReportPreviewTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_gui_remains_responsive_and_only_latest_preview_is_published(self):
        with TemporaryDirectory() as folder:
            project = Project(name="Preizkus", report_configuration={"language": "sl"})
            editor = ReportEditor(project, lambda: Path(folder), lambda: (True, False))
            self.addCleanup(editor.close)
            entered, release = Event(), Event()
            languages = []

            def slow_build(path, report, **kwargs):
                languages.append(report["report_language"])
                entered.set()
                if not release.wait(5):
                    raise TimeoutError("The Qt event loop did not release the report worker")
                build_project_report_pdf(path, report, **kwargs)

            with patch("betoncheck.gui.report_editor.build_project_report_pdf", side_effect=slow_build):
                editor.render_preview()
                try:
                    self.assertTrue(entered.wait(2))
                    activated = []
                    editor.export_requested.connect(lambda: activated.append(True))
                    QTimer.singleShot(0, editor.export_requested.emit)
                    QTest.qWait(30)
                    self.assertEqual(activated, [True])
                    editor.store_setting("language", "en")
                    editor.render_preview()
                    self.assertIsNone(editor.rendered_report)
                finally:
                    release.set()
                wait_for_preview(self, editor)
            self.assertEqual(languages, ["sl", "en"])
            self.assertEqual(editor.rendered_report["report_language"], "en")
            self.assertIn("Structural calculation report", editor.document.getAllText(0).text())

    def test_chapter_expansion_and_selection_survive_refresh(self):
        project = Project(tasks=[TaskInstance(title="A"), TaskInstance(title="B")])
        editor = ReportEditor(project, lambda: Path.cwd(), lambda: (True, False))
        self.addCleanup(editor.close)
        editor.refresh()
        one, two = (editor.tree.topLevelItem(index) for index in range(2))
        one.setExpanded(True)
        two.setExpanded(True)
        editor.tree.setCurrentItem(two)
        editor.refresh()
        self.assertTrue(editor.tree.topLevelItem(0).isExpanded())
        self.assertTrue(editor.tree.topLevelItem(1).isExpanded())
        self.assertEqual(editor.tree.currentItem().data(0, Qt.UserRole)[0], project.tasks[1].id)

    def test_closing_one_report_during_build_keeps_other_project_independent(self):
        with TemporaryDirectory() as folder:
            first = ReportEditor(Project(name="Prvi"), lambda: Path(folder), lambda: (True, False))
            second = ReportEditor(Project(name="Drugi"), lambda: Path(folder), lambda: (True, False))
            self.addCleanup(second.close)
            entered, release = Event(), Event()

            def slow_build(path, report, **kwargs):
                if report["name"] == "Prvi":
                    entered.set()
                    if not release.wait(5):
                        raise TimeoutError("The first report was not released")
                build_project_report_pdf(path, report, **kwargs)

            with patch("betoncheck.gui.report_editor.build_project_report_pdf", side_effect=slow_build):
                first.render_preview()
                try:
                    self.assertTrue(entered.wait(2))
                    first.close()
                    second.render_preview()
                    wait_for_preview(self, second)
                    self.assertEqual(second.rendered_report["name"], "Drugi")
                finally:
                    release.set()
                wait_for_preview(self, first)
            self.assertIsNone(first.rendered_report)

    def test_chapter_tree_uses_the_same_status_as_the_preview(self):
        definition = get("sls_rect")
        element = Element(inputs=definition.default_element_inputs())
        calculate_element(definition, element)
        element.inputs["M"] = 250
        project = Project(tasks=[TaskInstance(definition_id="sls_rect", elements=[element])])
        editor = ReportEditor(project, lambda: Path.cwd(), lambda: (True, False))
        self.addCleanup(editor.close)
        editor.refresh()
        self.assertIn(tr(STALE), editor.tree.topLevelItem(0).child(0).text(0))
        editor.render_preview()
        wait_for_preview(self, editor)
        self.assertEqual(editor.rendered_report["tasks"][0]["elements"][0]["status"], STALE)

    def test_export_is_single_flight_and_finishes_after_project_tab_closes(self):
        with TemporaryDirectory() as folder, patch("betoncheck.gui.main_window.appdata_dir", return_value=Path(folder)):
            location = Path(folder)
            output = location / "report.pdf"
            project = Project(name="Izvoz")
            revision = save_project(location, project)
            window = MainWindow()
            self.addCleanup(window.close)
            window.open_project_in_workspace(location, project, revision)
            workspace = window._current_workspace()
            entered, release = Event(), Event()
            targets = []

            def slow_build(path, report, **kwargs):
                targets.append(path)
                entered.set()
                if not release.wait(5):
                    raise TimeoutError("The export was not released")
                build_project_report_pdf(path, report, **kwargs)

            with (patch("betoncheck.gui.report_editor.build_project_report_pdf", side_effect=slow_build),
                  patch("betoncheck.gui.main_window.choose_export_path", return_value=output)):
                window.export_workspace_report(workspace)
                try:
                    self.assertTrue(entered.wait(2))
                    window.export_workspace_report(workspace)
                    self.assertEqual(len(window._report_exports), 1)
                    self.assertFalse(window.close())
                    window.on_workspace_tab_close(window.workspace_tabs.currentIndex())
                    self.assertEqual(len(window.workspace_projects), 0)
                finally:
                    release.set()
                deadline = monotonic() + 8
                while window._report_exports and monotonic() < deadline:
                    QTest.qWait(20)
            self.assertFalse(window._report_exports)
            self.assertEqual(targets, [output.resolve()])
            self.assertTrue(output.read_bytes().startswith(b"%PDF-"))
