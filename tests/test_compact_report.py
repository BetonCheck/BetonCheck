import unittest

from betoncheck.reporting.compact_report import checks_for, governing_check, select_key_steps
from betoncheck.reporting.equations import math_markup, measurement_markup, standalone_fraction
from betoncheck.reporting.report_substitution import step_substitution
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

    def test_numeric_substitution_uses_normalized_input_units_and_exact_formula(self):
        definition = get("rc_beam")
        inputs = definition.default_element_inputs() | {"d": "45 cm", "fck": 35, "alpha_cc": 0.85}
        output = definition.run(inputs, {})
        by_formula = {row["formula"]: row for row in output["steps"]}
        lever = by_formula["z = 0,9 × d"]
        self.assertEqual(step_substitution(definition, {"inputs": inputs}, lever), "z = 0,9 × 450\u00a0mm")
        self.assertEqual(lever["value"], 405)
        strength = by_formula["fcd = alpha_cc × fck / gamma_c"]
        self.assertEqual(step_substitution(definition, {"inputs": inputs}, strength), "fcd = (0,85 × 35\u00a0MPa) / 1,5")
        self.assertIsNone(step_substitution(definition, {"inputs": inputs}, {"formula": "z = 0,8 × d"}))
        self.assertEqual(measurement_markup("7,05e-09 kN"), "7,05 × 10<super>-9</super>\u00a0kN")

    def test_circular_report_retains_the_model_parameters_for_governing_stress(self):
        definition = get("sls_round_nonlinear")
        inputs = definition.default_element_inputs()
        results = definition.run(inputs, {})
        governing = governing_check(checks_for({"inputs": inputs, "results": results}))
        self.assertEqual(governing["label"], "Tlačna napetost betona")
        names = [entry["label"] for entry in select_key_steps(definition.meta.id, results, governing)]
        self.assertEqual(names, ["Koeficient nelinearnega zakona", "Tlačna napetost betona na robu"])

    def test_slab_shear_report_uses_the_same_resistance_limit_as_the_calculation(self):
        definition = get("shear_slab")
        resistance = definition.run({}, {})["VRd_max_kN"]
        result = definition.run({"VEd_kN": resistance}, {"phi_mm": 22, "n_legs": 4, "st_cm": 10})
        diagonal = checks_for({"results": result})[0]
        self.assertEqual(diagonal["ratio"], 1)
        self.assertTrue(diagonal["passes"])


if __name__ == "__main__":
    unittest.main()
