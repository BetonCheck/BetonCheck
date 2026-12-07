import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QIODevice, QRect
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import QApplication, QTabBar, QTabWidget, QToolButton, QWidget

from betoncheck.core.calculation import calculate_element
from betoncheck.core.models import Element, Project, TaskInstance
from betoncheck.gui.main_window import MainWindow
from betoncheck.gui.results_overview import ResultsOverview
from betoncheck.gui.styling import apply_application_style
from betoncheck.gui.window_layout import WorkspaceTabs, fit_window, saved_bounds
from betoncheck.gui.workspace_icons import workspace_icon
from betoncheck.localization import set_ui_language, tr
from betoncheck.reporting.pdf_report import build_project_report_pdf
from betoncheck.reporting.report_selection import prepare_report
from betoncheck.tasks.registry import get


class WindowPlacementTests(unittest.TestCase):
    def test_removed_display_centres_window_on_available_display(self):
        primary = QRect(0, 0, 1280, 680)
        old = saved_bounds([2600, 900, 2000, 1200])
        self.assertEqual(fit_window(old, [primary], primary), primary)
        self.assertFalse(saved_bounds(["2600", 0, 400, 300]).isValid())

    def test_active_display_preserves_and_clamps_window(self):
        primary = QRect(0, 0, 1280, 680)
        second = QRect(-1800, -180, 1600, 900)
        old = QRect(-1750, -40, 1000, 700)
        self.assertEqual(fit_window(old, [primary, second], primary), old)
        adjusted = fit_window(QRect(-1850, -200, 1000, 700), [primary, second], primary)
        self.assertTrue(second.contains(adjusted))


class WorkspacePresentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        set_ui_language("sl")
        self.addCleanup(set_ui_language, "sl")

    def test_tab_geometry_and_close_after_reordering(self):
        apply_application_style(self.app)
        heights = set()
        for position in (QTabWidget.North, QTabWidget.South):
            tabs = WorkspaceTabs()
            self.addCleanup(tabs.close)
            tabs.setTabPosition(position)
            tabs.setTabsClosable(True)
            first, second = QWidget(), QWidget()
            tabs.addTab(first, workspace_icon("home"), "Začetek")
            tabs.addTab(second, workspace_icon("navigator"), "Projekt")
            tabs.resize(420, 120)
            tabs.show()
            self.app.processEvents()
            bar = tabs.tabBar()
            gaps = set()
            for index in range(2):
                rect = bar.tabRect(index)
                slot = bar.tabButton(index, QTabBar.RightSide)
                button = slot.findChild(QToolButton, "tabCloseButton")
                heights.add(rect.height())
                gaps.add(rect.right() - (slot.x() + button.geometry().right()))
                self.assertLessEqual(abs(rect.center().y() - (slot.y() + button.geometry().center().y())), 1)
            self.assertEqual(len(gaps), 1)
            self.assertGreaterEqual(next(iter(gaps)), 5)
            close = bar.tabButton(0, QTabBar.RightSide).findChild(QToolButton, "tabCloseButton")
            closed = []
            tabs.tabCloseRequested.connect(lambda index: closed.append(tabs.widget(index)))
            bar.moveTab(0, 1)
            close.click()
            self.assertEqual(closed, [first])
        self.assertEqual(heights, {32})

    def test_workspace_open_saves_geometry_language_and_panel_widths(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with patch("betoncheck.gui.main_window.appdata_dir", return_value=path):
                window = MainWindow()
                self.assertEqual(window.app_menu_bar.actions()[0].text(), "Datoteka")
                window._startup_monitor_applied = True
                window._maximize_on_first_show = False
                window.setGeometry(20, 40, 700, 500)
                window.show()
                self.app.processEvents()
                window.inspector_width = 370
                window.report_pane_widths = (205, 200)
                window.set_interface_language("en")
                self.assertEqual(window.app_menu_bar.actions()[0].text(), "File")
                window.close()
                restored = MainWindow()
                self.assertEqual(restored.app_menu_bar.actions()[0].text(), "File")
                self.assertEqual(restored.inspector_width, 370)
                self.assertEqual(restored.report_pane_widths, (205, 200))
                self.assertEqual(restored.window_layout["bounds"], [20, 40, 700, 500])
                restored.close()

    def test_result_filter_uses_codes_and_respects_pdf_element_selection(self):
        set_ui_language("en")
        definition = get("sls_rect")
        element = Element(inputs=definition.default_element_inputs())
        calculate_element(definition, element)
        task = TaskInstance(definition_id="sls_rect", title=definition.meta.name, elements=[element])
        project = Project(tasks=[task], report_configuration={"chapters": {task.id: {"excluded_elements": [element.id]}}})
        overview = ResultsOverview(project)
        overview.filter.setCurrentIndex(overview.filter.findData(element.status))
        overview.report_filter.setCurrentIndex(overview.report_filter.findData(False))
        self.assertEqual([row.element_id for row in overview.shown_rows()], [element.id])
        self.assertEqual(overview.table.topLevelItem(0).text(2), tr(element.status))
        overview.report_filter.setCurrentIndex(overview.report_filter.findData(True))
        self.assertEqual(overview.shown_rows(), [])
        overview.close()

    def test_live_language_changes_headers_and_icons_on_existing_tabs(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)
            with patch("betoncheck.gui.main_window.appdata_dir", return_value=path):
                window = MainWindow()
                definition = get("sls_rect")
                element = Element(name="Prerez A–A", inputs=definition.default_element_inputs())
                task = TaskInstance(definition_id="sls_rect", title=definition.meta.name, elements=[element])
                project = Project(tasks=[task], report_configuration={"language": "sl"})
                window.open_project_in_workspace(path / "model", project)
                workspace = window._current_workspace()
                window.open_task(task.id, workspace)
                tabs = workspace.ui.task_tabs
                editor = tabs.currentWidget()
                editor.edit_input("b", "350")
                editor.run_calc()
                window.open_fixed_page("report_editor", workspace)
                report = tabs.currentWidget()
                report.refresh()
                report.render_preview()
                original_document = report.rendered_report
                chapter = report.tree.topLevelItem(0)
                chapter.setExpanded(True)
                workspace.saved_data = project.to_dict()

                window.language_actions["en"].trigger()
                self.assertEqual(window.app_menu_bar.actions()[0].text(), "File")
                self.assertEqual(window.workspace_tabs.tabText(0), "Start")
                self.assertEqual(editor.run_button.text(), "Calculate")
                self.assertEqual(editor.sections.tabText(0), "Input data")
                self.assertEqual(editor.visualization.mode.currentText(), "Cross-section")
                self.assertEqual(editor.results.horizontalHeaderItem(0).text(), "Check")
                self.assertFalse(tabs.tabIcon(tabs.indexOf(editor)).isNull())
                self.assertIs(report, tabs.currentWidget())
                self.assertTrue(chapter.isExpanded())
                self.assertIn("Rectangular section", chapter.text(0))
                self.assertEqual(report.level.currentText(), "Standard")
                self.assertEqual(report.language.currentData(), "sl")
                self.assertIs(report.rendered_report, original_document)
                self.assertEqual(element.inputs["b"], "350")
                self.assertTrue(editor.history.canUndo())
                self.assertIsNotNone(editor.current_element())

                window.language_actions["sl"].trigger()
                self.assertEqual(editor.run_button.text(), "Izračunaj")
                self.assertEqual(report.level.currentText(), "Standardno")
                window.close()

    def test_report_language_is_independent_of_slovenian_interface(self):
        definition = get("sls_rect")
        element = Element(inputs=definition.default_element_inputs())
        calculate_element(definition, element)
        task = TaskInstance(definition_id="sls_rect", title=definition.meta.name, elements=[element])
        project = Project(name="Prerez A–A", tasks=[task], report_configuration={"language": "en"})
        with TemporaryDirectory() as directory:
            directory = Path(directory)
            output = directory / "report.pdf"
            report = prepare_report(project.to_dict(), directory, sketches=True, detailed=True)
            build_project_report_pdf(output, report, include_sketches=report["report_sketches"])
            document = QPdfDocument()
            buffer = QBuffer()
            buffer.setData(output.read_bytes())
            buffer.open(QIODevice.ReadOnly)
            try:
                document.load(buffer)
                self.assertEqual(document.status(), QPdfDocument.Status.Ready)
                text = " ".join(" ".join(document.getAllText(i).text().split()) for i in range(document.pageCount()))
                self.assertIn("Structural calculation report", text)
                self.assertIn("Concrete compressive stress", text)
                self.assertIn("cross-section", text)
                self.assertEqual(tr("Izvozi PDF"), "Izvozi PDF")
            finally:
                document.close()
