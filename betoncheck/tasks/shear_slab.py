from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Dict, List
import math

from .base import TaskMeta

def area_bar_cm2(phi_mm: float) -> float:
    # area in cm2 (phi in mm): A = pi*phi^2/4 (mm2) -> /100 for cm2
    return math.pi * (phi_mm ** 2) / 400.0

@dataclass
class ShearSlabTask:
    meta: TaskMeta = TaskMeta(
        id="shear_slab",
        name="Kontrola striga – plošča",
        description="Kontrola strižne nosilnosti plošče in potrebne/dejanske strižne armature (logika iz Excela).",
    )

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
        }

    def run(self, inputs: Dict[str, Any], chosen_reinf: Dict[str, Any]) -> Dict[str, Any]:
        # ---- inputs
        b_cm = float(inputs["b_cm"])
        h_cm = float(inputs["h_cm"])
        a_s_cm = float(inputs["a_s_tension_cm"])
        Asl_cm2 = float(inputs["Asl_cm2"])
        VEd_kN = float(inputs["VEd_kN"])
        NEd_kN = float(inputs.get("NEd_kN", 0.0))

        fck_MPa = float(inputs["fck_MPa"])
        fyk_MPa = float(inputs["fyk_MPa"])
        gamma_c = float(inputs.get("gamma_c", 1.5))
        gamma_s = float(inputs.get("gamma_s", 1.15))
        alpha_deg = float(inputs.get("alpha_deg", 90.0))
        theta_deg = float(inputs.get("theta_deg", 45.0))

        # ---- derived geometry
        d_cm = max(h_cm - a_s_cm, 0.0)
        z_cm = 0.9 * d_cm
        d_mm = d_cm * 10.0
        bw_mm = b_cm * 10.0

        # ---- material design values
        fcd_MPa = fck_MPa / gamma_c
        fywd_MPa = fyk_MPa / gamma_s

        # ---- EC2-ish shear (replicates Excel logic/units)
        # VRd,max = alpha_cw * bw * z * v1 * fcd / (cot(theta)+tan(theta))
        alpha_cw = 1.0
        v1 = 0.6  # as in Excel
        cot_theta = 1.0 / math.tan(math.radians(theta_deg))
        VRd_max_kN = (alpha_cw * b_cm * z_cm * v1 * (fcd_MPa / 10.0)) / (cot_theta + math.tan(math.radians(theta_deg)))
        # note: fcd_MPa/10 converts MPa -> kN/cm2 (as in Excel)

        # VRd,c per Excel
        CRdc = 0.18 / gamma_c
        k = min(1.0 + math.sqrt(200.0 / d_mm), 2.0)
        Asl_mm2 = Asl_cm2 * 100.0
        rho_l = Asl_mm2 / (bw_mm * d_mm) if bw_mm * d_mm > 0 else 0.0
        rho_l_ok = rho_l <= 0.02

        # sigma_cp [MPa] = NEd/Ac, limited to 0.2*fcd
        Ac_mm2 = bw_mm * (h_cm * 10.0)  # bw * h in mm2
        sigma_cp = 0.0
        if Ac_mm2 > 0:
            sigma_cp = (NEd_kN * 1000.0) / Ac_mm2  # kN->N (1000), /mm2 = MPa
            sigma_cp = min(sigma_cp, 0.2 * fcd_MPa)

        k1 = 0.15
        vmin = 0.035 * (k ** 1.5) * math.sqrt(fck_MPa)

        term1 = (CRdc * k * ((100.0 * rho_l * fck_MPa) ** (1.0 / 3.0)) + k1 * sigma_cp) * bw_mm * d_mm
        term2 = (vmin + k1 * sigma_cp) * bw_mm * d_mm
        VRd_c_kN = max(term1, term2) / 1000.0  # N -> kN

        need_shear_reinf = VRd_c_kN <= VEd_kN

        # (Asw/s) required [cm2/m]
        if need_shear_reinf:
            # Asw/s (cm2/cm) = VEd / (z * fywd * cot(theta))
            # convert to cm2/m => *100
            fywd_kNcm2 = fywd_MPa / 10.0
            Asw_s_req_cm2_per_m = (VEd_kN / (z_cm * fywd_kNcm2 * cot_theta)) * 100.0 if z_cm * fywd_kNcm2 * cot_theta > 0 else float("inf")
            req_type = "POTREBNA STRIŽNA ARMATURA"
        else:
            # minimal (Excel): 0.08*sqrt(fck)/(fyk) * b_cm*100 * sin(alpha)
            Asw_s_req_cm2_per_m = 0.08 * math.sqrt(fck_MPa) / fyk_MPa * (b_cm * 100.0) * math.sin(math.radians(alpha_deg))
            req_type = "MINIMALNA STRIŽNA ARMATURA"

        # spacing limit (Excel): sl,max = 0.75*d*(1+cot(alpha))
        cot_alpha = 1.0 / math.tan(math.radians(alpha_deg)) if abs(math.tan(math.radians(alpha_deg))) > 1e-12 else 0.0
        sl_max_cm = 0.75 * d_cm * (1.0 + cot_alpha)

        # ---- chosen reinforcement check
        phi = float(chosen_reinf.get("phi_mm", 8.0))
        n_legs = int(chosen_reinf.get("n_legs", 2))
        s_cm = float(chosen_reinf.get("s_cm", 10.0))

        Asw1_cm2 = area_bar_cm2(phi)
        Asw_s_act_cm2_per_m = (n_legs * Asw1_cm2) / (s_cm / 100.0) if s_cm > 0 else 0.0

        ok_VRdmax = VEd_kN < VRd_max_kN
        ok_spacing = s_cm <= sl_max_cm
        ok_Asw = Asw_s_act_cm2_per_m >= Asw_s_req_cm2_per_m

        utilization = Asw_s_req_cm2_per_m / Asw_s_act_cm2_per_m if Asw_s_act_cm2_per_m > 0 else float("inf")

        overall_ok = ok_VRdmax and ok_spacing and ok_Asw and rho_l_ok

        return {
            "d_cm": d_cm,
            "d_mm": d_mm,
            "z_cm": z_cm,
            "rho_l": rho_l,
            "rho_l_ok": rho_l_ok,
            "sigma_cp_MPa": sigma_cp,
            "k": k,
            "VRd_max_kN": VRd_max_kN,
            "VRd_c_kN": VRd_c_kN,
            "req_type": req_type,
            "Asw_s_req_cm2_per_m": Asw_s_req_cm2_per_m,
            "sl_max_cm": sl_max_cm,
            "Asw1_cm2": Asw1_cm2,
            "Asw_s_act_cm2_per_m": Asw_s_act_cm2_per_m,
            "utilization": utilization,
            "ok_VRdmax": ok_VRdmax,
            "ok_spacing": ok_spacing,
            "ok_Asw": ok_Asw,
            "overall_ok": overall_ok,
        }

    def summarize_status(self, results: Dict[str, Any]) -> str:
        return "OK" if results.get("overall_ok") else "NI OK"

    # ---- Reporting (ReportLab flowables)
    def report_chapter(self, task_title: str, elements: List[Dict[str, Any]]) -> List[Any]:
        from reportlab.platypus import Paragraph, Spacer, Table, TableStyle
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib import colors

        styles = getSampleStyleSheet()
        flow = []
        flow.append(Paragraph(task_title, styles["Heading2"]))
        flow.append(Paragraph(self.meta.description, styles["BodyText"]))
        flow.append(Spacer(1, 8))

        header = [
            "Element",
            "VEd [kN]",
            "VRd,c [kN]",
            "VRd,max [kN]",
            "Asw/s req [cm²/m]",
            "Asw/s dej [cm²/m]",
            "s [cm]",
            "Status",
        ]
        rows = [header]
        for e in elements:
            inp = e.get("inputs", {})
            ch = e.get("chosen_reinf", {})
            res = e.get("results", {})
            rows.append([
                e.get("name", ""),
                f'{inp.get("VEd_kN", ""):.2f}',
                f'{res.get("VRd_c_kN", float("nan")):.2f}',
                f'{res.get("VRd_max_kN", float("nan")):.2f}',
                f'{res.get("Asw_s_req_cm2_per_m", float("nan")):.2f}',
                f'{res.get("Asw_s_act_cm2_per_m", float("nan")):.2f}',
                f'{ch.get("s_cm", ""):.2f}',
                e.get("status", ""),
            ])

        t = Table(rows, hAlign="LEFT")
        t.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), colors.lightgrey),
            ("GRID", (0,0), (-1,-1), 0.5, colors.grey),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
            ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.whitesmoke, colors.white]),
        ]))
        flow.append(t)
        flow.append(Spacer(1, 10))
        return flow
