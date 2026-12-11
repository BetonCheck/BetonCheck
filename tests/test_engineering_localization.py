import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import QApplication

from preview_support import wait_for_preview

from betoncheck.core.calculation import calculate_element
from betoncheck.core.models import Element, INVALID, Project, TaskInstance
from betoncheck.gui.concrete_check_widget import ConcreteCheckWidget
from betoncheck.gui.report_editor import ReportEditor
from betoncheck.localization import set_ui_language, tr
from betoncheck.reporting.pdf_report import build_project_report_pdf
from betoncheck.reporting.report_selection import prepare_report
from betoncheck.tasks.registry import all_tasks, get


def document_text(document):
    return " ".join(
        word for index in range(document.pageCount())
        for word in document.getAllText(index).text().lower().split()
    )


class EngineeringLocalizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.addCleanup(set_ui_language, "sl")

    def test_field_and_geometry_errors_are_displayed_in_the_selected_language(self):
        definition = get("sls_rect")
        for language, phrase in (("en", "allowed range"), ("sl", "dovoljeni razpon")):
            set_ui_language(language)
            element = Element(inputs=definition.default_element_inputs() | {"b": 1})
            task = TaskInstance(definition_id="sls_rect", title=definition.meta.name, elements=[element])
            widget = ConcreteCheckWidget(task, definition)
            widget.run_calc()
            self.assertIn(phrase, widget.status.text())
            self.assertEqual(element.status, INVALID)
            self.assertEqual(widget.invalid_field.objectName(), "b")
            widget.close()
        set_ui_language("en")
        self.assertIn("whole number", tr("Število krakov stremena mora biti celo število."))

    def test_all_standard_and_detailed_reports_use_selected_language_independently_of_ui(self):
        tasks = []
        for key, definition in all_tasks().items():
            element = Element(name="Sample", inputs=definition.default_element_inputs(),
                              chosen_reinf=definition.default_chosen_reinf())
            calculate_element(definition, element)
            tasks.append(TaskInstance(definition_id=key, title=definition.meta.name, elements=[element]))
        project = Project(name="Sample project", tasks=tasks)
        statuses = [task.elements[0].status for task in tasks]
        with TemporaryDirectory() as temporary:
            directory = Path(temporary)
            for ui, pdf, name, sample in (
                ("sl", "en", "structural calculation report", "concrete compressive stress"),
                ("en", "sl", "računsko poročilo", "tlačna napetost betona"),
            ):
                set_ui_language(ui)
                project.report_configuration["language"] = pdf
                for detailed in (False, True):
                    with self.subTest(ui=ui, pdf=pdf, detailed=detailed):
                        output = directory / "report.pdf"
                        prepared = prepare_report(project.to_dict(), directory, sketches=True, detailed=detailed)
                        build_project_report_pdf(output, prepared, include_sketches=prepared["report_sketches"])
                        buffer = QBuffer()
                        buffer.setData(output.read_bytes())
                        buffer.open(QIODevice.ReadOnly)
                        document = QPdfDocument()
                        document.load(buffer)
                        self.assertIn(name, document.getAllText(0).text().lower())
                        contents = document.getAllText(1).text().lower()
                        self.assertIn("contents" if pdf == "en" else "kazalo vsebine", contents)
                        text = document_text(document)
                        document.close()
                        self.assertIn("01.01", text)
                        self.assertIn(name, text)
                        self.assertIn(sample, text)
                        if detailed:
                            self.assertIn("calculation procedure" if pdf == "en" else "računski postopek", text)
                        if pdf == "en":
                            self.assertIn("slab shear check", text)
                            self.assertIn("nonlinear fibre analysis", text)
                            self.assertNotIn("vnesena kombinacija", text)
                        else:
                            self.assertIn("kontrola striga", text)
                            self.assertIn("nelinearni lamelni račun", text)
                editor = ReportEditor(project, lambda: directory, lambda: (True, True))
                editor.render_preview()
                wait_for_preview(self, editor)
                self.assertIn(name, document_text(editor.document))
                editor.close()
        self.assertEqual([task.elements[0].status for task in tasks], statuses)
