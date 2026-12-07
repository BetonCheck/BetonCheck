from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Dict, List
import math

from .base import TaskMeta
from .beam_design import shear_calculation
from .concrete_checks import display_value, report_styles, report_trace, step
from betoncheck.core.models import FAIL, INCOMPLETE, PASS, result_status

@dataclass
class ShearSlabTask:
    meta: TaskMeta = TaskMeta(
        id="shear_slab",
        name="Kontrola striga – plošča",
        description="Kontrola striga plošče s strižno armaturo po EC2.",
    )

    basis = "MSN · EN 1992-1-1:2004 + AC:2010 in SIST EN 1992-1-1:2005/A101:2006."
    sources = "EC2 6.2.2, 6.2.3 in 9.2.2. Neprednapet prerez, αcw = 1, osnovna veja (6.6N)."

    def default_element_inputs(self) -> Dict[str, Any]:
        return {
            "b_cm": 100.0,
            "h_cm": 20.0,
            "a_s_tension_cm": 5.03,  # razdalja do natezne armature (spodaj)
            "Asl_cm2": 5.03,         # vzdolžna natezna armatura za upogib (na širino b)
            "VEd_kN": 60.0,
            "NEd_kN": 0.0,           # tlačna osna sila je "+"
            "fck_MPa": 30.0,
            "fyk_MPa": 500.0,
            "gamma_c": 1.5,
            "gamma_s": 1.15,
            "alpha_deg": 90.0,       # kot strižne armature
            "theta_deg": 45.0,       # kot tlačne diagonale
        }

    def default_chosen_reinf(self) -> Dict[str, Any]:
        return {
            "phi_mm": 8.0,
            "n_legs": 2,     # št. strižnih ravnin/krakov
            "s_cm": 10.0,
            "st_cm": None,  # Existing projects did not record transverse spacing.
        }

    def normalized_inputs(self, inputs: dict, chosen_reinf: dict) -> dict:
        inputs = self.default_element_inputs() | inputs
        steel = self.default_chosen_reinf() | chosen_reinf
        raw = {
            "b": (inputs["b_cm"], 10), "h": (inputs["h_cm"], 10),
            "a": (inputs["a_s_tension_cm"], 10), "as_long": (inputs["Asl_cm2"], 100),
            "V": (inputs["VEd_kN"], 1), "N": (inputs["NEd_kN"], 1),
            "fck": (inputs["fck_MPa"], 1), "fyk": (inputs["fyk_MPa"], 1),
            "gamma_c": (inputs["gamma_c"], 1), "gamma_s": (inputs["gamma_s"], 1),
            "alpha": (inputs["alpha_deg"], 1), "theta": (inputs["theta_deg"], 1),
            "phi": (steel["phi_mm"], 1), "legs": (steel["n_legs"], 1), "s": (steel["s_cm"], 10),
        }
        transverse = steel["st_cm"]
        try:
            values = {key: float(value) * scale for key, (value, scale) in raw.items()}
            values["st"] = None if transverse in (None, "") else float(transverse) * 10
        except (ValueError, TypeError, OverflowError):
            raise ValueError("Vnosi za strig morajo biti končna števila.") from None
        if any(value is not None and not math.isfinite(value) for value in values.values()):
            raise ValueError("Vnosi za strig morajo biti končna števila.")
        b, h, a = (values[key] for key in ("b", "h", "a"))
        if not (b > 0 and 0 < a < h):
            raise ValueError("Statična višina d mora biti manjša od višine prereza h.")
        if not (12 <= values["fck"] <= 90 and 400 <= values["fyk"] <= 600
                and 1 <= values["gamma_c"] <= 3 and 1 <= values["gamma_s"] <= 2):
            raise ValueError("Materiali ali delni faktorji so zunaj območja kontrole striga.")
        if not (45 <= values["alpha"] <= 90 and 0 < values["theta"] <= 45):
            raise ValueError("Za kontrolo striga velja 45° ≤ α ≤ 90° in 1 ≤ cot θ ≤ 2,5.")
        cot_theta = 1 / math.tan(math.radians(values.pop("theta")))
        if cot_theta > 2.5 + 1e-12:
            raise ValueError("Za kontrolo striga velja 45° ≤ α ≤ 90° in 1 ≤ cot θ ≤ 2,5.")
        if (values["as_long"] < 0 or values["phi"] <= 0 or values["s"] <= 0
                or values["legs"] < 1 or not values["legs"].is_integer()
                or (values["st"] is not None and not 0 < values["st"] <= b)):
            raise ValueError("Preverite količino armature, število krakov in razmike stremen.")
        return {**values, "d": h - a, "cot_theta": min(2.5, max(1.0, cot_theta)), "alpha_cc": 1.0}

    def run(self, inputs: Dict[str, Any], chosen_reinf: Dict[str, Any]) -> Dict[str, Any]:
        values = self.normalized_inputs(inputs, chosen_reinf)
        checks, details, steps, metrics = shear_calculation(values)
        transverse_missing = values["st"] is None
        status = FAIL if any(row["ratio"] > 1 for row in checks) else INCOMPLETE if transverse_missing else PASS
        if transverse_missing:
            details += "\n" + "Vnesite prečni razmik krakov stremen za dokončanje kontrole."
        return {
            "checks": checks,
            "details": details,
            "transverse_missing": transverse_missing,
            "d_cm": values["d"] / 10,
            "d_mm": values["d"],
            "z_cm": metrics["z"] / 10,
            "rho_l": metrics["rho"],
            "sigma_cp_MPa": metrics["sigma_cp"],
            "k": metrics["k"],
            "VRd_max_kN": metrics["vrd_max"],
            "VRd_c_kN": metrics["vrd_c"],
            "Asw_s_req_cm2_per_m": metrics["required"] / 100,
            "Asw1_cm2": metrics["area"] / (100 * values["legs"]),
            "Asw_s_act_cm2_per_m": metrics["actual"] / 100,
            "sl_max_cm": metrics["s_max"] / 10,
            "utilization": checks[1]["ratio"],
            "overall_ok": status == PASS,
            "steps": [step("Statična višina", "d = h − a_s", values["d"] / 10, "cm"), *steps],
        }

    def summarize_status(self, results: Dict[str, Any]) -> str:
        if any(row["ratio"] > 1 for row in results.get("checks", ())):
            return FAIL
        if results.get("transverse_missing"):
            return INCOMPLETE
        return PASS if results.get("overall_ok") else FAIL

    # ---- Reporting (ReportLab flowables)
    def report_chapter(self, task_title: str, elements: List[Dict[str, Any]], *, include_sketches: bool = False,
                       include_interaction: bool = True) -> List[Any]:
        from xml.sax.saxutils import escape

        from reportlab.lib import colors
        from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

        from betoncheck.reporting.element_diagram import numeric, report_element_sketches
        from betoncheck.localization import report_tr

        styles = report_styles()
        body = styles["BodyText"]
        flow = [
            Paragraph(escape(task_title), styles["Heading2"]),
            Paragraph(escape(report_tr(self.meta.description)), body),
            Paragraph(escape(report_tr(self.basis)), body),
            Spacer(1, 8),
        ]

        columns = (
            "Element", "VEd [kN]", "VRd,c [kN]", "VRd,max [kN]", "Asw/s p. [cm²/m]",
            "Asw/s d. [cm²/m]", "s [cm]", "s_t [cm]", "Status",
        )
        sources = (
            ("inputs", "VEd_kN"), ("results", "VRd_c_kN"), ("results", "VRd_max_kN"),
            ("results", "Asw_s_req_cm2_per_m"), ("results", "Asw_s_act_cm2_per_m"), ("chosen_reinf", "s_cm"),
            ("chosen_reinf", "st_cm"),
        )
        rows = [[Paragraph(escape(report_tr(column)).replace(" [", "<br/>[")
                           .replace("s_t<br/>", "s<sub>t</sub><br/>"), body) for column in columns]]
        for element in elements:
            name = escape(element.get("name", "Element"))
            values = [numeric((element.get(group) or {}).get(key)) for group, key in sources]
            status = result_status(element.get("status", "NEIZVEDENO"), element.get("results"))
            rows.append([
                Paragraph(name, body),
                *[display_value(value, "") if value is not None else "–" for value in values],
                Paragraph(escape(report_tr(status)), body),
            ])

        table = Table(rows, colWidths=(63, 43, 46, 61, 58, 60, 40, 40, 72), repeatRows=1, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eaf0f6")),
            ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.grey),
            ("FONTNAME", (0, 0), (-1, -1), body.fontName),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (1, 1), (-2, -1), "RIGHT"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f7f9")]),
        ]))
        flow.extend([table, Spacer(1, 6), Paragraph(report_tr("p. = potrebna armatura, d. = dejanska armatura"), body)])
        for element in elements:
            if element.get("results"):
                flow.append(Paragraph(escape(element.get("name", "Element")), styles["Heading3"]))
                for detail in element["results"].get("details", "").splitlines():
                    flow.append(Paragraph(escape(report_tr(detail)), body))
                flow.extend(report_trace(element["results"], self.sources))
            if include_sketches:
                flow.extend(report_element_sketches(self, element))
        return flow
