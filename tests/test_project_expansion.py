import unittest

from betoncheck.tasks.registry import get


class ProjectExpansionTest(unittest.TestCase):
    def run_check(self, identifier, example=None, **changes):
        task = get(identifier)
        options = task.examples[example][1] if example is not None else {}
        return task.run({**task.default_element_inputs(), **options, **changes}, {})

    def quantity(self, result, label):
        return next(row["value"] for row in result["steps"] if row["label"] == label)

    def test_cover_design_workbooks_and_aggregate_size(self):
        self.assertAlmostEqual(self.run_check("ec2_cover", 0)["checks"][0]["demand"], 60)
        self.assertAlmostEqual(self.run_check("ec2_cover", 1)["checks"][0]["demand"], 30)
        result = self.run_check("ec2_cover", exposure=1, **{"class": 1, "phi": 20, "dg": 40})
        self.assertEqual(self.quantity(result, "Minimum glede na sprijemnost"), 25)

    def test_nominal_stiffness_regression_and_instability(self):
        result = self.run_check("ec2_column_second_order", 0)
        self.assertAlmostEqual(self.quantity(result, "Kritična sila"), 13332.7402126, places=4)
        self.assertAlmostEqual(self.quantity(result, "Projektni moment za kontrolo prereza"), 120.17833896, places=5)
        self.assertEqual(get("ec2_column_second_order").summarize_status(result), "IZRAČUNANO")
        unstable = self.run_check("ec2_column_second_order", 0, l0=40)
        self.assertEqual(get("ec2_column_second_order").summarize_status(unstable), "NE USTREZA")
        self.assertFalse(any(row["label"] == "Projektni moment za kontrolo prereza" for row in unstable["steps"]))

    def test_rectangular_interaction_rejects_outside_even_when_n_is_inside(self):
        result = self.run_check("ec2_rect_uls", 0)
        self.assertEqual(get("ec2_rect_uls").summarize_status(result), "NE USTREZA")
        self.assertAlmostEqual(self.quantity(result, "Zgornja meja M pri vneseni N"), 71.47937586, places=5)
        for moment in (-50, 50):
            inside = self.run_check("ec2_rect_uls", 0, M=moment)
            self.assertEqual(get("ec2_rect_uls").summarize_status(inside), "USTREZA")

    def test_exact_strip_shear_excel_pass_fail(self):
        checks = self.run_check("ec2_strip_shear", 0)["checks"]
        self.assertAlmostEqual(checks[0]["limit"], 293.769335747, places=6)
        self.assertAlmostEqual(checks[1]["limit"], 206.225585747, places=6)
        self.assertLess(checks[0]["ratio"], 1)
        self.assertGreater(checks[1]["ratio"], 1)

    def test_bearing_and_biaxial_punching_reference(self):
        local = self.run_check("ec2_local_bearing", 0)
        self.assertAlmostEqual(local["checks"][0]["limit"], 1507.96447372, places=6)
        self.assertAlmostEqual(local["checks"][1]["demand"], 146.8125, places=6)
        result = self.run_check("ec2_punching_links", 0)
        self.assertAlmostEqual(self.quantity(result, "Faktor ekscentričnosti"), 1.03788803713, places=10)
        self.assertAlmostEqual(result["checks"][0]["limit"], 5.28, places=7)
        self.assertAlmostEqual(result["checks"][1]["demand"], 0.76801163228, places=9)
        self.assertAlmostEqual(self.quantity(result, "Oddaljenost zunanjega obsega od roba stebra"), 700.09584636, places=4)

    def test_signed_load_envelope_omits_independent_favourable_variables(self):
        result = self.run_check("ec0_combinations", G1=100, G2=-40, Q1=50, Q2=-20, Q3=0)
        self.assertEqual(self.quantity(result, "Merodajna osnovna kombinacija MSN · največ"), 170)
        self.assertEqual(self.quantity(result, "Merodajna osnovna kombinacija MSN · najmanj"), 16)
        with self.assertRaises(ValueError):
            self.run_check("ec0_combinations", p2_1=0.8)

    def test_lap_and_anchorage_respond_to_bond_conditions(self):
        good = self.run_check("ec2_anchorage", bond=1)
        poor = self.run_check("ec2_anchorage", bond=2)
        lap = self.run_check("ec2_anchorage", mode=3, lap_pct=100)
        self.assertGreater(poor["checks"][0]["demand"], good["checks"][0]["demand"])
        self.assertGreater(lap["checks"][0]["demand"], good["checks"][0]["demand"])

