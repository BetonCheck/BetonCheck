import unittest

from betoncheck.tasks.registry import get


class CircularNonlinearTest(unittest.TestCase):
    def setUp(self):
        self.task = get("sls_round_nonlinear")

    def calculate(self, **overrides):
        return self.task.run({**self.task.default_element_inputs(), **overrides}, {})

    def test_reference_stresses_cracks_and_status(self):
        # The two worksheets have different rules for the bars in the effective area.
        expected = (
            (12.781707952752878, 127.668128745612, 0.19304222336249952),
            (2.34698663598604, 4.1385689426068295, 0.01286605374236165),
        )
        for (name, overrides), reference in zip(self.task.examples, expected):
            with self.subTest(reference=name):
                results = self.calculate(**overrides)
                for check, value, tolerance in zip(results["checks"], reference, (0.0001, 0.0001, 0.000001)):
                    self.assertAlmostEqual(check["demand"], value, delta=tolerance)
                    self.assertLess(check["ratio"], 1)
                self.assertEqual(self.task.summarize_status(results), "USTREZA")
                self.assertLess(next(item["value"] for item in results["steps"]
                                     if item["label"] == "Odstopanje ravnotežja"), 0.00001)

    def test_positive_branch_matches_all_workbook_interaction_points(self):
        reference = [
            (-0.000000000, 3141.592653590),
            (335.103216383, 1745.329251994),
            (369.531069023, 1641.577049729),
            (451.252040725, 1450.414480704),
            (581.682668122, 1160.097564303),
            (755.821524186, 770.781824937),
            (768.560393862, 387.522978285),
            (800.697342801, -47.259830721),
            (861.322523753, -565.539662677),
            (965.358259620, -1232.461181808),
            (1133.373203833, -2191.444562902),
            (1368.531743759, -3828.195095924),
            (1339.692955508, -7413.887824415),
            (641.999049532, -11823.832643841),
            (-0.000000000, -15950.337482812),
        ]  # int.diagrami!L28:L42 and K28:K42. Excel uses negative compression.
        _, overrides = self.task.examples[1]
        data = self.calculate(**overrides)["interaction"]
        self.assertEqual(len(data["curve"]), 29)
        self.assertEqual(data["curve"][0], data["curve"][-1])
        for (moment, normal), (ref_m, ref_n) in zip(data["curve"], reference):
            # The program computes the exact limit strain. Excel uses its T5 iterate.
            self.assertAlmostEqual(moment, ref_m, delta=0.25)
            self.assertAlmostEqual(normal, -ref_n, delta=2)

    def test_over_limit_load_does_not_pass(self):
        result = self.calculate(M=1800)
        self.assertGreater(result["checks"][0]["ratio"], 1)
        self.assertEqual(self.task.summarize_status(result), "NE USTREZA")

    def test_reverse_bending_and_axial_compression(self):
        forward, reverse = self.calculate(), self.calculate(M=-1400)
        for positive, negative in zip(forward["checks"], reverse["checks"]):
            self.assertAlmostEqual(positive["demand"], negative["demand"], places=8)
        self.assertEqual(self.calculate(M=0)["checks"][2]["demand"], 0)

    def test_age_and_invalid_geometry(self):
        young = self.calculate(age=7)
        self.assertLess(young["checks"][0]["limit"], self.calculate()["checks"][0]["limit"])
        with self.assertRaises(ValueError):
            self.calculate(D=200, a=120)

