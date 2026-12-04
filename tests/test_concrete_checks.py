import math
import unittest

from betoncheck.core.service_section import Section, round_section, solve_stress
from betoncheck.tasks.registry import get


class ConcreteChecksTest(unittest.TestCase):
    def calculate(self, task_id, **inputs):
        task = get(task_id)
        return task.run({**task.default_element_inputs(), **inputs}, task.default_chosen_reinf())

    def test_shear_matches_source_after_unit_conversion(self):
        # MSN_kontrola striga_nosilec.xlsx, B29, F29, B42, B48.
        result = self.calculate("uls_shear_detail", as_long=3 * math.pi * 12**2 / 4)
        checks = result["checks"]
        steps = {step["label"]: step["value"] for step in result["steps"]}
        self.assertAlmostEqual(steps["Strižna nosilnost brez stremen"], 49.129991203, places=7)
        self.assertAlmostEqual(checks[0]["limit"], 513.216, places=7)
        self.assertAlmostEqual(checks[1]["demand"], 709.87654321, places=6)
        self.assertAlmostEqual(steps["Dodatek vzdolžne natezne armature zaradi striga"], 115.0, places=7)

    def test_slenderness_checks_both_branches_and_optional_span_factor(self):
        first = self.calculate("sls_slenderness")["checks"][0]
        self.assertAlmostEqual(first["limit"], 35.987623645, places=7)
        second = self.calculate(
            "sls_slenderness", b=1000, d=550, span=10, K=1.5,
            as_req=3500, as_top_req=1000, span_cap="",
        )["checks"][0]
        self.assertAlmostEqual(second["limit"], 31.74446546, places=7)

    def test_axial_force_and_moment_equilibrium_with_signed_bending(self):
        rectangle = Section(600, 300, ((552, 1256), (48, 503)))
        circle = round_section(1200, 500, 30, math.pi * 16**2)
        for section in (rectangle, circle):
            for normal, moment in ((855e3, 1.4e9), (-550e3, -80e6), (750e3, 0), (-900e3, 0)):
                with self.subTest(normal=normal, moment=moment, circular=section.circular):
                    result = solve_stress(section, 33000, 200000, normal, moment, cracked=True)
                    moment_sign = -1 if result.reversed_axes else 1
                    self.assertAlmostEqual(result.normal, normal, delta=0.001)
                    self.assertAlmostEqual(moment_sign * result.moment, moment, delta=0.03)

    def test_deflection_matches_elastic_closed_form_before_cracking(self):
        result = self.calculate(
            "sls_deflection", b=300, h=600, a=48, at=48, n=2, nt=2, diameter=16,
            diameter_top=16, ec=34000, fct=3.2, span=2, q=1, creep=0, shrinkage=0,
        )
        area = 2 * math.pi * 16**2 / 4
        inertia = 300 * 600**3 / 12 + 2 * (200000 / 34000 - 1) * area * 252**2
        expected = 5 * 2000**4 / (384 * 34000 * inertia)
        self.assertAlmostEqual(result["checks"][0]["demand"], expected, delta=expected * 1e-5)

    def test_previous_cracking_is_preserved_in_service_check(self):
        uncracked = self.calculate("sls_rect", M=10, prior=0)
        previously_cracked = self.calculate("sls_rect", M=10, prior=1)
        self.assertEqual(uncracked["checks"][2]["demand"], 0)
        self.assertGreater(previously_cracked["checks"][2]["demand"], 0)

