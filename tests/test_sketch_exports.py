from csv import reader
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from reportlab.graphics.renderPDF import drawToString

from betoncheck.core.calculation import calculate_element
from betoncheck.core.models import Element, Project, TaskInstance
from betoncheck.gui.export_file import available_export_path
from betoncheck.gui.results_overview import ResultRow, results_csv
from betoncheck.reporting.element_diagram import ElementDiagram, element_views
from betoncheck.reporting.pdf_report import build_project_report_pdf
from betoncheck.tasks.registry import all_tasks, get


class SketchExportTests(unittest.TestCase):
    def test_default_element_views_render_as_vector_graphics(self):
        for definition in all_tasks().values():
            for mode in element_views(definition.meta.id):
                with self.subTest(definition=definition.meta.id, mode=mode):
                    element = Element(
                        name="Čelni prerez & opombe", inputs=definition.default_element_inputs(),
                        chosen_reinf=definition.default_chosen_reinf(),
                    )
                    if mode in {"moment", "deflections", "stress"}:
                        calculate_element(definition, element)
                    diagram = ElementDiagram(definition, element)
                    svg = diagram.svg(mode)
                    self.assertIsNotNone(svg)
                    root = ElementTree.fromstring(svg)
                    ns = {"svg": "http://www.w3.org/2000/svg"}
                    self.assertIn(element.name, root.findtext("svg:title", namespaces=ns))
                    self.assertNotIn(b"<!DOCTYPE", svg)
                    self.assertTrue(drawToString(diagram.drawing(mode)).startswith(b"%PDF-"))

    def test_calculated_compression_zone_uses_stored_result_and_leaves_inputs_unchanged(self):
        definition = get("sls_round_nonlinear")
        element = Element(inputs=definition.default_element_inputs())
        original_inputs = dict(element.inputs)
        calculate_element(definition, element)
        calculated = ElementDiagram(definition, element)
        self.assertIn(b"400,89 mm", calculated.svg("section"))
        self.assertIn("nevtralno os", calculated.caption("section")[0])
        self.assertEqual(element.inputs, original_inputs)
        element.results.clear()
        pending = ElementDiagram(definition, element)
        self.assertNotIn(b"400,89 mm", pending.svg("section"))

    def test_span_diagrams_share_calculated_extremes_and_support_conditions(self):
        definition = get("sls_deflection")
        element = Element(inputs=definition.default_element_inputs())
        self.assertIsNone(ElementDiagram(definition, element).svg("deflections"))
        calculate_element(definition, element)
        profile = element.results["span_profile"]
        first, last = profile["samples"][0], profile["samples"][-1]
        self.assertEqual(first[0], 0)
        self.assertAlmostEqual(last[0], element.inputs["span"])
        self.assertEqual(first[2:], [0.0, 0.0])
        self.assertEqual(last[2:], [0.0, 0.0])
        extreme = max((abs(load + shrinkage) for _, _, load, shrinkage in profile["samples"]))
        self.assertAlmostEqual(extreme, element.results["checks"][0]["demand"])
        self.assertAlmostEqual(abs(profile["governing"][1]), extreme)
        chart = ElementDiagram(definition, element)
        displacement_svg = chart.svg("deflections")
        self.assertIn(b"w [mm]", displacement_svg)
        self.assertNotIn(b"fill: None", displacement_svg)
        self.assertIn(b"M [kNm]", chart.svg("moment"))

    def test_excel_deflection_example_uses_workbook_geometry_and_same_limit(self):
        definition = get("sls_deflection")
        title, example = definition.examples[0]
        self.assertIn("MSU_Povesi", title)
        element = Element(inputs=definition.default_element_inputs() | example)
        calculate_element(definition, element)
        # Excel F4 is 32.06 kN/m, B29 is 6.4 m, and L43 is 2.13333 cm.
        self.assertAlmostEqual(max(point[1] for point in element.results["span_profile"]["samples"]), 164.1472)
        self.assertAlmostEqual(element.results["checks"][0]["limit"], 21.3333333333)
        self.assertEqual(element.status, "USTREZA")
        # H43 is 18.07616 mm using a single interpolation factor. This model integrates local curvature.
        self.assertAlmostEqual(element.results["checks"][0]["demand"], 17.38814493)
        steps = {row["label"]: row["value"] for row in element.results["steps"]}
        self.assertAlmostEqual(steps["Referenčni pomik v Excelu"], 18.0761628854)
        self.assertAlmostEqual(steps["Razlika glede na Excel"], -0.6880179562)
        element.inputs["q"] += 1
        calculate_element(definition, element)
        self.assertNotIn("Referenčni pomik v Excelu", {row["label"] for row in element.results["steps"]})

    def test_report_contains_bookmarks_with_and_without_sketches(self):
        definition = get("rc_slab_flexure")
        element = Element(inputs=definition.default_element_inputs())
        calculate_element(definition, element)
        project = Project(name="Plošča", tasks=[
            TaskInstance(definition_id=definition.meta.id, title=definition.meta.name, elements=[element])
        ])
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            simple, illustrated = folder / "simple.pdf", folder / "illustrated.pdf"
            build_project_report_pdf(simple, project.to_dict())
            build_project_report_pdf(illustrated, project.to_dict(), include_sketches=True)
            plain_data, illustrated_data = simple.read_bytes(), illustrated.read_bytes()
            for data in (plain_data, illustrated_data):
                self.assertIn(b"/Type /Outlines", data)
                self.assertIn(b"/Subtype /Link", data)
            self.assertGreater(len(illustrated_data), len(plain_data))

    def test_failed_pdf_replacement_preserves_existing_report(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "report.pdf"
            build_project_report_pdf(output, Project(name="Prva izdaja").to_dict())
            original = output.read_bytes()
            with patch.object(Path, "replace", side_effect=PermissionError("Datoteka je odprta.")):
                with self.assertRaises(PermissionError):
                    build_project_report_pdf(output, Project(name="Druga izdaja").to_dict())
            self.assertEqual(output.read_bytes(), original)
            self.assertEqual(list(output.parent.iterdir()), [output])

    def test_pdf_export_protects_existing_and_reserved_names(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            output = folder / "Porocilo-AB-026-R03.pdf"
            output.write_bytes(b"Already issued")
            reserved = folder / "Porocilo-AB-026-R03-02.pdf"
            suggestion = available_export_path(output, reserved={reserved})
            self.assertEqual(suggestion.name, "Porocilo-AB-026-R03-03.pdf")
            with self.assertRaises(FileExistsError):
                build_project_report_pdf(output, Project(name="Nova izdaja").to_dict(), replace_existing=False)
            self.assertEqual(output.read_bytes(), b"Already issued")
            self.assertEqual(list(folder.iterdir()), [output])
            build_project_report_pdf(suggestion, Project(name="Nova izdaja").to_dict(), replace_existing=False)
            self.assertTrue(suggestion.read_bytes().startswith(b"%PDF-"))

    def test_csv_uses_excel_locale_and_treats_names_as_text(self):
        data = results_csv([ResultRow("t", "Kontrola č", "e", "=3+4", "NE USTREZA", 1.005, False)])
        row = list(reader(StringIO(data.decode("utf-8-sig")), delimiter=";"))[1]
        self.assertEqual(row, ["Kontrola č", "'=3+4", "NE USTREZA", "100,5", "Ne"])


if __name__ == "__main__":
    unittest.main()
