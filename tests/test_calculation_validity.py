import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import QApplication

from preview_support import wait_for_preview

from betoncheck.core.calculation import calculate_element, current_status
from betoncheck.core.models import Element, FAIL, INCOMPLETE, INVALID, PASS, Project, STALE, TaskInstance
from betoncheck.core.models import load_project, project_path, save_project
from betoncheck.gui.concrete_check_widget import ConcreteCheckWidget
from betoncheck.gui.report_editor import ReportEditor
from betoncheck.gui.results_overview import ResultsOverview
from betoncheck.gui.shear_slab_widget import ShearSlabWidget
from betoncheck.localization import set_ui_language, tr
from betoncheck.reporting.pdf_report import build_project_report_pdf
from betoncheck.reporting.report_selection import prepare_report
from betoncheck.tasks.registry import get


def project_for(key, *, inputs=None, steel=None):
    definition = get(key)
    element = Element(inputs=definition.default_element_inputs() | (inputs or {}),
                      chosen_reinf=definition.default_chosen_reinf() | (steel or {}))
    task = TaskInstance(definition_id=key, title=definition.meta.name, elements=[element])
    calculate_element(definition, element)
    return Project(tasks=[task]), definition, element


def document_text(document):
    return " ".join(" ".join(document.getAllText(page).text().split()) for page in range(document.pageCount()))


class CalculationValidityTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(set_ui_language, "sl")
        self.directory = Path(directory.name)

    def report(self, project, language, level, *, direct=False):
        project.report_configuration.update(language=language, level=level)
        path = self.directory / "report.pdf"
        if direct:
            data = {**project.to_dict(), "report_language": language}
        else:
            data = prepare_report(project.to_dict(), self.directory, sketches=False, detailed=False)
        build_project_report_pdf(path, data, detailed=level == "detailed")
        document = QPdfDocument(None)
        document.load(str(path))
        self.assertEqual(document.status(), QPdfDocument.Status.Ready)
        text = document_text(document)
        document.close()
        return text

    def test_slab_shear_matches_basic_ec2_expression_in_both_directions(self):
        steel = {"n_legs": 4, "phi_mm": 22, "st_cm": 10}
        project, definition, element = project_for("shear_slab", inputs={"VEd_kN": 750}, steel=steel)
        widget = ShearSlabWidget(project.tasks[0])
        self.addCleanup(widget.close)
        for language, sign in (("sl", 1), ("en", -1)):
            set_ui_language(language)
            widget.in_VEd.setValue(sign * 750)
            widget.run_calc()
            self.assertEqual(element.status, FAIL)
            self.assertEqual(element.inputs["VEd_kN"], sign * 750)
            self.assertAlmostEqual(element.results["VRd_max_kN"], 711.3744, places=4)
            self.assertIn(tr(FAIL), widget.status.text())
            for level in ("standard", "detailed"):
                text = self.report(project, language, level)
                self.assertIn(tr(FAIL), text)
                self.assertIn("711,37", text)
                self.assertIn("6.6N", text)
        element.inputs["VEd_kN"] = -1000
        calculate_element(definition, element)
        self.assertEqual(element.status, FAIL)
        limit = element.results["VRd_max_kN"]
        for demand, passing in ((limit - 0.001, True), (limit, True), (limit + 0.001, False)):
            row = definition.run({"VEd_kN": demand}, steel)["checks"][0]
            self.assertEqual(row["ratio"] <= 1, passing)
        for invalid in ({"a_s_tension_cm": 20}, {"theta_deg": 50}, {"VEd_kN": float("inf")}):
            with self.assertRaises(ValueError):
                definition.run(invalid, steel)

    def test_slab_shear_missing_transverse_spacing_preserves_known_failure(self):
        _, definition, element = project_for("shear_slab")
        self.assertEqual(element.status, INCOMPLETE)
        element.chosen_reinf["st_cm"] = 10
        calculate_element(definition, element)
        self.assertEqual(element.status, PASS)
        element.chosen_reinf["st_cm"] = 15
        calculate_element(definition, element)
        self.assertEqual(element.status, FAIL)

    def test_changed_json_is_stale_through_visible_editor_preview_and_export(self):
        original, definition, element = project_for("sls_rect", inputs={"M": 90})
        self.assertEqual(element.status, PASS)
        save_project(self.directory, original)
        file = project_path(self.directory)
        payload = json.loads(file.read_text(encoding="utf-8"))
        stored = payload["tasks"][0]["elements"][0]
        stored["inputs"]["M"] = 250
        file.write_text(json.dumps(payload), encoding="utf-8")
        project = load_project(self.directory)
        task = project.tasks[0]
        opened = task.elements[0]
        self.assertEqual(opened.status, STALE)
        self.assertEqual(opened.previous_calculation["status"], PASS)
        self.assertFalse(opened.results)
        widget = ConcreteCheckWidget(task, definition)
        overview = ResultsOverview(project)
        preview = ReportEditor(project, lambda: self.directory, lambda: (False, False))
        for window in (widget, overview, preview):
            self.addCleanup(window.close)
        element.inputs["M"] = 250
        for language in ("sl", "en"):
            set_ui_language(language)
            project.report_configuration.update(language=language)
            preview.render_preview()
            wait_for_preview(self, preview)
            widget.retranslate_ui()
            overview.refresh()
            self.assertEqual(overview.shown_rows()[0].status, STALE)
            self.assertIsNone(overview.shown_rows()[0].ratio)
            self.assertIn(tr(STALE), widget.status.text())
            self.assertIn(tr(STALE), document_text(preview.document))
            for level in ("summary", "standard", "detailed"):
                self.assertIn(tr(STALE), self.report(project, language, level))
            # Calling the PDF generator directly must guard the same stored result.
            self.assertIn(tr(STALE), self.report(original, language, "detailed", direct=True))
        widget.run_calc()
        self.assertEqual(opened.status, FAIL)
        self.assertAlmostEqual(opened.results["checks"][0]["ratio"], 1.6387251, places=6)
        self.assertAlmostEqual(opened.results["checks"][2]["ratio"], 1.3352128, places=6)
        overview.refresh()
        self.assertEqual(overview.shown_rows()[0].status, FAIL)
        for language in ("sl", "en"):
            set_ui_language(language)
            widget.retranslate_ui()
            self.assertIn(tr(FAIL), widget.status.text())
            self.assertIn(tr(FAIL), self.report(project, language, "standard"))

    def test_calculation_identity_uses_numeric_inputs_armature_revision_and_result(self):
        project, definition, element = project_for("sls_rect", inputs={"M": 90})
        element.inputs["M"] = "90,0"
        self.assertEqual(current_status(definition, element), PASS)
        self.assertEqual(Project.from_dict(project.to_dict()).tasks[0].elements[0].status, PASS)
        with patch.dict("betoncheck.core.calculation.METHOD_REVISIONS", {"sls_rect": 98}):
            self.assertEqual(current_status(definition, element), STALE)
        element.inputs["n"] = 7
        self.assertEqual(current_status(definition, element), STALE)
        element.inputs["M"] = float("nan")
        self.assertEqual(current_status(definition, element), INVALID)
        element.inputs.update(M=90, n=4)
        element.results["checks"][0]["demand"] = 0
        self.assertEqual(current_status(definition, element), STALE)
        element.calculation = {}
        self.assertEqual(current_status(definition, element), STALE)

    def test_legacy_failed_status_counts_when_excluded_and_is_localized(self):
        project, _, element = project_for("shear_slab", inputs={"VEd_kN": 100})
        task = project.tasks[0]
        self.assertEqual(element.status, FAIL)
        element.status = "NI OK"
        for folder in (True, False):
            task.include_in_report = not folder
            project.report_configuration["chapters"] = {} if folder else {task.id: {"excluded_elements": [element.id]}}
            for language in ("sl", "en"):
                set_ui_language(language)
                for level in ("summary", "standard", "detailed"):
                    with self.subTest(folder=folder, language=language, level=level):
                        text = self.report(project, language, level)
                        self.assertIn(tr("Med izpuščenimi elementi jih {count} ne ustreza kontroli.", count=1), text)
            prepared = prepare_report(project.to_dict(), self.directory, sketches=False, detailed=False)
            self.assertEqual(prepared["omitted_failures"], 1)
            self.assertEqual(prepared["omitted_pending"], 0)
        element.calculation = {}
        prepared = prepare_report(project.to_dict(), self.directory, sketches=False, detailed=False)
        self.assertEqual(prepared["omitted_failures"], 0)
        self.assertEqual(prepared["omitted_pending"], 1)

    def test_unknown_module_does_not_prevent_reporting_known_checks(self):
        project, _, _ = project_for("sls_rect", inputs={"M": 90})
        unknown = TaskInstance(definition_id="future_module", title="Future module", elements=[Element(results={"custom": 27})])
        project.tasks.append(unknown)
        loaded = Project.from_dict(project.to_dict())
        self.assertEqual(loaded.tasks[1].elements[0].results, {"custom": 27})
        for language in ("sl", "en"):
            set_ui_language(language)
            text = self.report(loaded, language, "detailed")
            self.assertIn(tr(PASS), text)
            self.assertIn(tr("Trenutna izdaja ne podpira teh kontrol: {controls}.", controls="Future module"), text)
