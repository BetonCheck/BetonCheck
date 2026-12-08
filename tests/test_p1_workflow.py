import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtPdf import QPdfDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QToolButton, QWidget

from preview_support import wait_for_preview

from betoncheck.core.calculation import calculate_element
from betoncheck.core.models import Element, Project, TaskInstance, load_project, save_project
from betoncheck.gui.concrete_check_widget import ConcreteCheckWidget
from betoncheck.gui.main_window import MainWindow
from betoncheck.gui.report_editor import ReportEditor
from betoncheck.gui.ui_language import refresh_localized
from betoncheck.localization import set_ui_language, tr
from betoncheck.reporting.pdf_report import build_project_report_pdf
from betoncheck.reporting.report_selection import prepare_report
from betoncheck.tasks.registry import get


def checked_project(key, **overrides):
    definition = get(key)
    element = Element(inputs=definition.default_element_inputs() | overrides)
    calculate_element(definition, element)
    task = TaskInstance(definition_id=key, title="P1", elements=[element])
    return definition, task, Project(name="P1", tasks=[task])


def document_text(document):
    return " ".join(" ".join(document.getAllText(page).text().split()) for page in range(document.pageCount()))


class P1WorkflowTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.addCleanup(set_ui_language, "sl")

    def test_warning_links_to_the_input_equations_and_compression_zone(self):
        definition, task, _ = checked_project("sls_rect", M=250)
        editor = ConcreteCheckWidget(task, definition)
        self.addCleanup(editor.close)
        editor.resize(1120, 680)
        editor.show()
        for language in ("sl", "en"):
            set_ui_language(language)
            refresh_localized(editor)
            editor.show_results()
            QTest.qWait(20)
            QTest.mouseClick(editor.status, Qt.LeftButton, pos=QPoint(15, editor.status.height() // 2))
            self.assertTrue(editor.inspection.isVisible())
            self.assertEqual(editor.inspection.control, editor.fields["M"])
            self.assertTrue(editor.fields["M"].property("inspectionInput"))
            self.assertEqual(editor.sections.currentWidget(), editor.scroll)
            self.assertIn(tr("Robna tlačna napetost"), editor.inspection.formula.text())
            self.assertEqual(editor.visualization.canvas.inspection_target, "compression")
            self.assertIsNotNone(editor.visualization.canvas.inspection_area())
            editor.inspection.go_back()
            self.assertEqual(editor.sections.currentWidget(), editor.result_page)
            self.assertIsNone(editor.visualization.canvas.inspection_target)
            self.assertFalse(editor.fields["M"].property("inspectionInput"))

    def test_keyboard_result_row_and_compact_input_and_sketch(self):
        definition, task, _ = checked_project("sls_rect", M=250)
        editor = ConcreteCheckWidget(task, definition)
        self.addCleanup(editor.close)
        editor.resize(680, 520)
        editor.show()
        editor.show_results()
        QTest.qWait(20)
        editor.results.setCurrentCell(2, 4)
        editor.results.setFocus()
        QTest.keyClick(editor.results, Qt.Key_Return)
        self.assertEqual(editor.inspection.control, editor.fields["wmax"])
        self.assertIn("Računska širina razpoke", editor.inspection.formula.text())
        self.assertEqual(editor.sections.currentWidget(), editor.drawing_workspace.drawing_tab)
        self.assertEqual(editor.visualization.canvas.inspection_target, "tension")
        editor.inspection.input_button.click()
        self.assertEqual(editor.sections.currentWidget(), editor.scroll)
        editor.inspection.sketch_button.click()
        self.assertEqual(editor.sections.currentWidget(), editor.drawing_workspace.drawing_tab)
        editor.edit_input("M", "240")
        self.assertFalse(editor.inspection.isVisible())

    def test_validation_warning_uses_the_field_range_and_dimension(self):
        definition, task, _ = checked_project("sls_rect")
        editor = ConcreteCheckWidget(task, definition)
        self.addCleanup(editor.close)
        editor.resize(1030, 640)
        editor.show()
        editor.edit_input("b", "5")
        editor.run_calc()
        editor.status.requested.emit()
        self.assertIs(editor.inspection.control, editor.fields["b"])
        self.assertIn("≤ b ≤", editor.inspection.formula.text())
        self.assertEqual(editor.visualization.canvas.inspection_target, "b")

    def test_drawing_and_inspector_keep_their_context_when_switching_layout(self):
        definition, task, _ = checked_project("sls_rect", M=250)
        editor = ConcreteCheckWidget(task, definition)
        self.addCleanup(editor.close)
        editor.resize(680, 520)
        editor.show()
        QTest.qWait(20)
        workspace = editor.drawing_workspace
        editor.show_results()
        workspace.show_drawing()
        editor.visualization.show_mode("stress")
        editor.visualization.canvas.scale = 1.4

        editor.resize(1120, 620)
        QTest.qWait(20)
        self.assertTrue(workspace.split)
        self.assertIs(editor.sections.currentWidget(), editor.result_page)
        self.assertEqual(editor.visualization.mode.currentData(), "stress")
        self.assertEqual(editor.visualization.canvas.scale, 1.4)

        editor.resize(680, 520)
        QTest.qWait(20)
        self.assertIs(editor.sections.currentWidget(), workspace.drawing_tab)
        editor.resize(1120, 620)
        QTest.qWait(20)
        editor.sections.setCurrentWidget(editor.scroll)
        editor.resize(680, 520)
        QTest.qWait(20)
        self.assertIs(editor.sections.currentWidget(), editor.scroll)

    def test_project_overview_warning_and_plus_geometry(self):
        _, task, project = checked_project("sls_rect", M=250)
        with patch("betoncheck.gui.main_window.appdata_dir", return_value=self.directory):
            window = MainWindow()
            self.addCleanup(window.close)
            window._startup_monitor_applied = True
            window._maximize_on_first_show = False
            window.resize(1150, 700)
            window.show()
            window.open_project_in_workspace(self.directory, project)
            workspace = window._current_workspace()
            window.open_fixed_page("results_overview", workspace)
            overview = workspace.ui.task_tabs.currentWidget()
            QTest.qWait(20)
            status_rect = overview.table.visualRect(overview.table.model().index(0, 2))
            QTest.mouseClick(overview.table.viewport(), Qt.LeftButton, pos=status_rect.center())
            editor = workspace.ui.task_tabs.currentWidget()
            self.assertEqual(editor.task.id, task.id)
            self.assertEqual(editor.inspection.control, editor.fields["M"])
            editor.inspection.go_back()
            self.assertIs(workspace.ui.task_tabs.currentWidget(), overview)

            bar = window.workspace_tabs.tabBar()
            plus = window.new_project_pane_btn
            rect = bar.tabRect(bar.count() - 1)
            self.assertEqual((plus.width(), plus.height()), (rect.height(), rect.height()))
            self.assertLessEqual(abs(plus.geometry().center().y() - (bar.y() + rect.center().y())), 1)
            self.assertEqual(plus.x() - (bar.x() + rect.right()), 1)
            for index in range(10):
                window.workspace_tabs.addTab(QWidget(), f"Projekt z dolgim nazivom {index}")
            QTest.qWait(20)
            self.assertFalse(any(plus.geometry().intersects(button.geometry().translated(bar.pos()))
                                 for button in bar.findChildren(QToolButton, options=Qt.FindDirectChildrenOnly)
                                 if button.isVisible()))
            self.assertLess(plus.geometry().right(), window.workspace_tabs.width())

    def test_nm_and_sketch_are_independent_in_gui_preview_and_bilingual_pdf(self):
        _, _, project = checked_project("sls_round_nonlinear")
        editor = ReportEditor(project, lambda: self.directory, lambda: (True, False))
        self.addCleanup(editor.close)
        editor.show()
        self.assertTrue(editor.interaction_diagrams.isChecked())
        editor.interaction_diagrams.setChecked(False)
        self.assertFalse(project.report_configuration["interaction_diagrams"])
        self.assertTrue(editor.sketches.isChecked())
        save_project(self.directory, project)
        self.assertFalse(load_project(self.directory).report_configuration["interaction_diagrams"])
        document = QPdfDocument(None)
        for language in ("sl", "en"):
            set_ui_language(language)
            editor.language.setCurrentIndex(editor.language.findData(language))
            for level in ("standard", "detailed"):
                editor.level.setCurrentIndex(editor.level.findData(level))
                for diagrams, sketches in ((True, False), (False, True), (True, True), (False, False)):
                    with self.subTest(language=language, level=level, diagrams=diagrams, sketches=sketches):
                        editor.interaction_diagrams.setChecked(diagrams)
                        editor.sketches.setChecked(sketches)
                        editor.render_preview()
                        wait_for_preview(self, editor)
                        preview = document_text(editor.document)
                        prepared = prepare_report(project.to_dict(), self.directory, sketches=True, detailed=False)
                        path = self.directory / f"p1-{language}-{level}-{diagrams}-{sketches}.pdf"
                        build_project_report_pdf(path, prepared, include_sketches=prepared["report_sketches"])
                        document.load(str(path))
                        self.assertEqual(document.status(), QPdfDocument.Status.Ready)
                        self.assertEqual(document_text(document), preview)
                        document.close()
                        self.assertEqual(tr("Interakcijski diagram N–M") in preview, diagrams)
                        self.assertEqual(tr("Prečni prerez").casefold() in preview.casefold(), sketches)
                        self.assertIn(tr("Računska širina razpoke wk"), preview)
