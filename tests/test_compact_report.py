import unittest

from betoncheck.reporting.compact_report import checks_for, governing_check, select_key_steps
from betoncheck.reporting.equations import math_markup, standalone_fraction
from betoncheck.tasks.registry import get


class CompactReportTests(unittest.TestCase):
    def test_equation_markup_preserves_decimal_exponents_and_prose(self):
        self.assertEqual(math_markup("k^1,5 × eta²"), "k<super>1,5</super> × η²")
        self.assertEqual(math_markup("sigma_c / fck"), "σ<sub>c</sub> / f<sub>ck</sub>")
        self.assertEqual(math_markup("MSU_krožni"), "MSU_krožni")

    def test_stacked_fraction_only_applies_to_single_complete_quotient(self):
        self.assertEqual(standalone_fraction("x = As × fyd / (0,8 × b × fcd)"),
                         ("x", "As × fyd", "(0,8 × b × fcd)"))
        self.assertIsNone(standalone_fraction("x = a + b / c"))
        self.assertIsNone(standalone_fraction("x = a / (b) × (c)"))

    def test_circular_report_retains_the_model_parameters_for_governing_stress(self):
        definition = get("sls_round_nonlinear")
        inputs = definition.default_element_inputs()
        results = definition.run(inputs, {})
        governing = governing_check(checks_for(definition, {"inputs": inputs, "results": results}))
        self.assertEqual(governing["label"], "Tlačna napetost betona")
        names = [entry["label"] for entry in select_key_steps(definition.meta.id, results, governing)]
        self.assertEqual(names, ["Koeficient nelinearnega zakona", "Tlačna napetost betona na robu"])

    def test_legacy_shear_report_respects_strict_resistance_limit(self):
        definition = get("shear_slab")
        tests = checks_for(definition, {
            "inputs": {"VEd_kN": 60},
            "results": {"VRd_max_kN": 60, "ok_VRdmax": False},
        })
        governing = governing_check(tests)
        self.assertEqual(governing["ratio"], 1)
        self.assertTrue(governing["strict"])
        self.assertFalse(governing["passes"])


if __name__ == "__main__":
    unittest.main()
