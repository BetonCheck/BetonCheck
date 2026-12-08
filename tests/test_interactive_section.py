import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtPdf import QPdfDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from preview_support import wait_for_preview

from betoncheck.core.models import Element, Project, TaskInstance, load_project, save_project
from betoncheck.core.calculation import calculate_element
from betoncheck.core.numeric_input import parse_number
from betoncheck.gui.concrete_check_widget import ConcreteCheckWidget
from betoncheck.gui.report_editor import ReportEditor
from betoncheck.reporting.report_selection import prepare_report
from betoncheck.reporting.element_diagram import ElementDiagram
from betoncheck.tasks.concrete_checks import NO_RESULT
from betoncheck.tasks.registry import get


class NumericInputTests(unittest.TestCase):
    def test_arithmetic_and_units(self):
        self.assertEqual(parse_number("(30,5 + 2,5) cm", "mm"), 330)
        self.assertEqual(parse_number("2 × 1e3 N", "kN"), 2)
        self.assertEqual(parse_number("160 kN·m", "kNm"), 160)
        self.assertEqual(parse_number("0.3 GPa", "MPa"), 300)

    def test_non_numeric_or_incompatible_values(self):
        for raw in ("2**3", "50 kg", "1/0 mm", "1+open('file')", "1//4 mm", "0x15 mm"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_number(raw, "mm")


class SectionReferenceTests(unittest.TestCase):
    def test_rectangular_excel_reference_cover_assumption(self):
        definition = get("sls_rect")
        _, values = definition.examples[0]
        element = Element(inputs=definition.default_element_inputs() | values)
        self.assertIsNone(ElementDiagram(definition, element).svg("stress"))
        calculate_element(definition, element)
        stress_c, stress_s, crack = [check["demand"] for check in element.results["checks"]]
        self.assertAlmostEqual(stress_c, 14.4278504068, places=6)  # MSU_Napetosti!F16, MPa.
        self.assertAlmostEqual(stress_s, 229.2964676600, places=6)  # MSU_Razpoke!F23, MPa.
        self.assertEqual(element.status, "USTREZA")  # MSU_Razpoke!F28.
        steps = {step["label"]: step["value"] for step in element.results["steps"]}
        self.assertEqual(steps["Krovni sloj vzdolžne armature"], 40)
        # MSU_Razpoke!F22 uses 30 mm, so the sole change is k3 times the cover difference.
        excel_width = 0.16215973523228677
        closing_difference = 3.4 * (40 - 30) * steps["Razlika srednjih deformacij"]
        self.assertAlmostEqual(crack - excel_width, closing_difference, places=9)
        self.assertIn(b"149,12 mm", ElementDiagram(definition, element).svg("stress"))

    def test_upper_rebar_row_outside_section_prevents_positive_status(self):
        definition = get("sls_rect")
        element = Element(inputs=definition.default_element_inputs() | {"nt": 20})
        with self.assertRaisesRegex(ValueError, "svetla razdalja"):
            calculate_element(definition, element)
        self.assertEqual(element.status, NO_RESULT)


class InteractiveSectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.definition = get("sls_rect")
        self.element = Element(name="Prerez A", inputs=self.definition.default_element_inputs())
        self.task = TaskInstance(definition_id="sls_rect", title=self.definition.meta.name, elements=[self.element])
        self.editor = ConcreteCheckWidget(self.task, self.definition)
        self.editor.resize(1220, 660)
        self.editor.show()
        QTest.qWait(20)
        self.addCleanup(self.editor.close)

    def wait_for_calculation(self):
        deadline = monotonic() + 3
        while self.editor.active_calculation is not None and monotonic() < deadline:
            QTest.qWait(15)
        self.assertIsNone(self.editor.active_calculation)

    def test_dimension_click_armature_undo_and_report_preview(self):
        canvas = self.editor.visualization.canvas
        width_label = canvas.preview_diagram.dimension_labels["b"].center()
        QTest.mouseClick(canvas, Qt.LeftButton, pos=canvas._screen(width_label).toPoint())
        self.assertTrue(canvas.inline.isVisible())
        canvas.inline.setText("2 × 17,5 cm")
        QTest.keyClick(canvas.inline, Qt.Key_Tab)
        self.assertEqual(float(self.element.inputs["b"]), 350)
        self.assertEqual(self.editor.fields["b"].text(), "350")
        self.assertEqual(canvas.field_key, "h")
        QTest.keyClick(canvas.inline, Qt.Key_Escape)
        self.editor.history.undo()
        self.assertEqual(self.editor.fields["b"].text(), "300")
        self.editor.history.redo()
        canvas.begin_edit("n")
        canvas.inline.setText("5,5")
        QTest.keyClick(canvas.inline, Qt.Key_Return)
        self.assertTrue(canvas.inline.isVisible())
        self.assertEqual(self.element.inputs["n"], 4)
        canvas.inline.setText("5")
        QTest.keyClick(canvas.inline, Qt.Key_Return)
        self.assertEqual(self.editor.fields["n"].text(), "5")
        self.editor.run_button.click()
        self.wait_for_calculation()
        expected = self.definition.run(self.element.inputs, {})
        self.assertEqual(self.element.results, expected)

        with TemporaryDirectory() as directory:
            directory = Path(directory)
            project = Project(name="Prerez s skico", tasks=[self.task])
            report = ReportEditor(project, lambda: directory, lambda: (True, False))
            report.show()
            report.timer.stop()
            report.render_preview()
            wait_for_preview(self, report)
            self.assertEqual(report.document.status(), QPdfDocument.Status.Ready)
            self.assertGreater(report.document.pageCount(), 1)
            report.level.setCurrentIndex(report.level.findData("summary"))
            report.render_preview()
            wait_for_preview(self, report)
            self.assertEqual(report.document.pageCount(), 1)
            save_project(directory, project)
            self.assertEqual(load_project(directory).report_configuration["level"], "summary")
            report.close()

    def test_edited_snapshot_does_not_replace_new_inputs_or_status(self):
        self.editor.request_calculation()
        self.editor.edit_from_drawing("b", "325")
        self.wait_for_calculation()
        self.assertEqual(self.element.status, NO_RESULT)
        self.assertFalse(self.element.results)
        self.editor.auto_calc.setChecked(True)
        self.editor.edit_from_drawing("b", "330")
        QTest.qWait(self.editor.auto_timer.interval() + 35)
        self.wait_for_calculation()
        self.assertEqual(self.element.results, self.definition.run(self.element.inputs, {}))

    def test_paste_excel_parameters_is_atomic_and_undoable(self):
        with self.assertRaises(ValueError):
            self.editor.apply_parameter_table("b\t35 cm\nh\t50 kg")
        self.assertEqual(self.element.inputs["b"], 300)
        self.editor.apply_parameter_table("parameter\tvrednost\nb\t35 cm\nh\t2 × 30 cm")
        self.assertEqual(self.editor.fields["b"].text(), "350")
        self.assertEqual(self.editor.fields["h"].text(), "600")
        self.editor.history.undo()
        self.assertEqual(self.element.inputs["b"], 300)
        self.assertEqual(self.element.inputs["h"], 600)

    def test_drag_snaps_width_and_undo_restores_original(self):
        canvas = self.editor.visualization.canvas
        start = canvas._handles()["b"].toPoint()
        end = start + QPoint(30, 0)
        QTest.mousePress(canvas, Qt.LeftButton, Qt.ShiftModifier, start)
        QTest.keyPress(canvas, Qt.Key_Shift)
        QTest.mouseMove(canvas, end)
        QTest.mouseRelease(canvas, Qt.LeftButton, Qt.ShiftModifier, end)
        QTest.keyRelease(canvas, Qt.Key_Shift)
        width = int(self.element.inputs["b"])
        self.assertGreater(width, 300)
        self.assertEqual(width % 5, 0)
        self.editor.history.undo()
        self.assertEqual(self.element.inputs["b"], 300)

    def test_order_and_excluded_failures_do_not_mutate_model(self):
        self.element.inputs["M"] = 250
        calculate_element(self.definition, self.element)
        second = TaskInstance(definition_id="sls_rect", title="Druga kontrola")
        project = Project(tasks=[self.task, second], report_configuration={
            "order": [second.id, self.task.id],
            "chapters": {self.task.id: {"excluded_elements": [self.element.id]}},
        })
        report = prepare_report(project.to_dict(), Path("."), sketches=True, detailed=False)
        self.assertEqual([task["id"] for task in report["tasks"]], [second.id, self.task.id])
        self.assertEqual(report["omitted_failures"], 1)
        self.assertEqual(report["tasks"][1]["elements"], [])
        self.assertEqual(project.tasks[0].elements[0].status, "NE USTREZA")
