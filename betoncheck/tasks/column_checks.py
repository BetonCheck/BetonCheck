from dataclasses import dataclass
from math import pi, sqrt

from betoncheck.core.service_section import bisect

from .base import TaskMeta
from .concrete_checks import MATERIAL, STEEL, ConcreteCheck, Field, check, concrete_strength, display_value, step
from .detailing_checks import EC2_SI


SECTION = (
    Field("b", "b · širina pravokotnega prereza", "mm", 400, 80, 10000),
    Field("h", "h · višina v ravnini upogiba", "mm", 500, 80, 10000),
    Field("as_top", "As zgoraj", "mm²", 1256.637, 1, 200000),
    Field("as_bottom", "As spodaj", "mm²", 1256.637, 1, 200000),
    Field("a_top", "a zgoraj · od roba do težišča armature", "mm", 50, 5, 4000),
    Field("a_bottom", "a spodaj · od roba do težišča armature", "mm", 50, 5, 4000),
)
ES = Field("es", "Es · modul jekla", "MPa", 200000, 150000, 230000)


@dataclass(frozen=True)
class RectangularResistance:
    b: float
    h: float
    bars: tuple[tuple[float, float], ...]
    fcd: float
    fyd: float
    es: float

    def stress_concrete(self, strain):
        eta = min(1.0, max(0.0, strain / 0.002))
        return self.fcd * eta * (2 - eta)

    def forces(self, top, bottom):
        h = self.h
        slope = (bottom - top) / h
        bounds = [0, h]
        if slope:
            bounds.extend(y for y in (-top / slope, (0.002 - top) / slope) if 0 < y < h)
        bounds.sort()
        nc = mc = ns = ms = 0.0
        # The two-point quadrature integrates the quadratic stress and cubic moment exactly on each interval.
        for start, end in zip(bounds, bounds[1:]):
            middle = (start + end) / 2
            half = (end - start) / 2
            offset = half / sqrt(3)
            for y in (middle - offset, middle + offset):
                force = self.b * half * self.stress_concrete(top + slope * y)
                nc += force
                mc += force * (h / 2 - y)
        for y, area in self.bars:
            strain = top + slope * y
            steel_stress = max(-self.fyd, min(self.fyd, self.es * strain))
            force = area * (steel_stress - self.stress_concrete(strain))
            ns += force
            ms += force * (h / 2 - y)
        return nc, mc, ns, ms

    def branch(self, parameter):
        ecu, ec2, eud = 0.0035, 0.002, 0.045
        d = max(y for y, _ in self.bars)
        bottom_balanced = ecu + (-eud - ecu) * self.h / d
        if parameter <= 1:
            top = -eud + parameter * (ecu + eud)
            bottom = top + (-eud - top) * self.h / d
        elif parameter <= 2:
            top, bottom = ecu, bottom_balanced * (2 - parameter)
        else:
            top = ecu + (parameter - 2) * (ec2 - ecu)
            bottom = (parameter - 2) * ec2
        return top, bottom

    def reverse(self):
        return RectangularResistance(self.b, self.h, tuple((self.h - y, a) for y, a in self.bars), self.fcd, self.fyd, self.es)


def section_geometry(values):
    b, h, at, ab = (values[key] for key in ("b", "h", "a_top", "a_bottom"))
    if max(at, ab) >= h / 2:
        raise ValueError("Odmika težišč armature morata biti manjša od polovice višine.")
    bars = ((at, values["as_top"]), (h - ab, values["as_bottom"]))
    if sum(area for _, area in bars) > 0.08 * b * h:
        raise ValueError("Vnesena površina armature presega 8 % bruto prereza.")
    return b, h, bars


def section_resistance(values):
    b, h, bars = section_geometry(values)
    section = RectangularResistance(b, h, bars, concrete_strength(values),
                                    values["fyk"] / values["gamma_s"], values["es"])
    normal, moment = values["N"], values["M"]
    points, candidates = [], []
    for sign, oriented in ((1, section), (-1, section.reverse())):
        records = []
        # Densify the part where reinforcement changes sign or reaches yield.
        parameters = [i / 40 for i in range(41)]
        parameters += [2 - (i / 100)**2 for i in range(99, -1, -1)]
        parameters += [2 + i / 100 for i in range(1, 101)]
        for parameter in parameters:
            top, bottom = oriented.branch(parameter)
            nc, mc, ns, ms = oriented.forces(top, bottom)
            records.append((parameter, (nc + ns) / 1000, sign * (mc + ms) / 1e6))
        points.append([[m, n] for _, n, m in records])
        for (lo, n0, _), (hi, n1, _) in zip(records, records[1:]):
            if not min(n0, n1) <= normal <= max(n0, n1):
                continue
            if abs(n1 - n0) < 1e-8:
                continue
            orientation = 1 if n1 > n0 else -1

            def residual(parameter):
                nc, _, ns, _ = oriented.forces(*oriented.branch(parameter))
                return orientation * ((nc + ns) / 1000 - normal)

            param = bisect(residual, lo, hi, 1e-7)
            top, bottom = oriented.branch(param)
            nc, mc, ns, ms = oriented.forces(top, bottom)
            candidates.append((sign * (mc + ms) / 1e6, top, bottom, nc, sign * mc, ns, sign * ms))
    envelope = points[0] + list(reversed(points[1]))[1:]
    n_min, n_max = min(n for _, n in envelope), max(n for _, n in envelope)
    checks = [
        check("Osni tlak glede na ovojnico", max(0, normal), n_max, "kN"),
        check("Osni nateg glede na ovojnico", max(0, -normal), -n_min, "kN"),
    ]
    steps = [
        step("Projektna tlačna trdnost", "fcd = alpha_cc × fck / gamma_c", section.fcd, "MPa"),
        step("Projektna meja tečenja", "fyd = fyk / gamma_s", section.fyd, "MPa"),
        step("Skrajna natezna osna sila", "Nmin = −As × fyd", n_min, "kN"),
        step("Največja tlačna osna sila ovojnice", "Nmax = max(Nc + Ns) po mejnih deformacijskih stanjih", n_max, "kN"),
    ]
    if candidates:
        lower, upper = min(candidates), max(candidates)
        midpoint, radius = (upper[0] + lower[0]) / 2, (upper[0] - lower[0]) / 2
        checks.append(check("Odmik od sredine intervala upogiba pri NEd",
                            abs(moment - midpoint), max(radius, 1e-7), "kNm"))
        steps.extend([
            step("Spodnja meja M pri vneseni N", "Mmin iz ravnotežja predpisanih mejnih deformacij", lower[0], "kNm"),
            step("Zgornja meja M pri vneseni N", "Mmax iz ravnotežja predpisanih mejnih deformacij", upper[0], "kNm"),
            step("Vneseni M", "Preverimo Mmin ≤ MEd ≤ Mmax. Status uporablja razdaljo od sredine tega intervala.", moment, "kNm"),
        ])
        branch = upper if moment >= midpoint else lower
        _, top, bottom, nc, mc, ns, ms = branch
        steps.extend([
            step("Deformacija tlačnega roba na preverjeni veji", "Mejna deformacija po območjih, največ 3,5 promila pri delnem tlaku", top * 1000, "‰"),
            step("Deformacija nasprotnega roba na preverjeni veji", "Linearna porazdelitev deformacij v prerezu", bottom * 1000, "‰"),
            step("Tlačna rezultanta betona", "Nc = integral(sigma_c × dA); parabola do 2 promila, nato fcd", nc / 1000, "kN"),
            step("Rezultanta jekla po odbitku tlačenega betona", "Ns = suma(As × (sigma_s − sigma_c)); sigma_s omejena na ±fyd", ns / 1000, "kN"),
            step("Moment betona", "Mc = integral(sigma_c × ročica × dA)", mc / 1e6, "kNm"),
            step("Moment armature", "Ms = suma(Ns,i × ročica_i)", ms / 1e6, "kNm"),
        ])
    elif n_min <= normal <= n_max:
        raise ValueError("Za to osno silo ni mogoče zanesljivo določiti meje upogiba.")
    return {
        "checks": checks,
        "details": "Ovojnica MSN za enoosni upogib pravokotnega prereza. Vnesite projektni moment z že upoštevanimi "
                   "nepopolnostmi in učinki drugega reda, kjer so potrebni.",
        "steps": steps,
        "interaction": {
            "curve": envelope, "load": [moment, normal],
            "legend": "Nosilnost prereza v MSN",
            "caption": "Ovojnica preverja odpornost prereza. Učinke drugega reda vključite v MEd.",
        },
    }


def nominal_stiffness(values):
    b, h, bars = section_geometry(values)
    area = b * h
    l0 = values["l0"] * 1000
    force = values["N"] * 1000
    moment = abs(values["M0"])
    qp = abs(values["Mqp"])
    e_min = max(h / 30, 20)
    m_min = force * e_min / 1e6
    if moment == 0 and qp:
        raise ValueError("Količnika lezenja ni mogoče določiti pri M0Ed = 0 in neničelnem M0Eqp.")
    if moment == 0:
        moment = m_min
    n = force / (area * concrete_strength(values))
    inertia = b * h**3 / 12
    steel_i = sum(a * (h / 2 - y)**2 for y, a in bars)
    ratio = sum(a for _, a in bars) / area
    if ratio < 0.002:
        raise ValueError("Za uporabljeni model nazivne togosti mora biti As/Ac najmanj 0,002.")
    width = l0 / sqrt(inertia / area)
    phi_eff = values["creep"] * qp / moment
    omega = ratio * (values["fyk"] / values["gamma_s"]) / concrete_strength(values)
    a = 1 / (1 + 0.2 * phi_eff)
    c = 1.7 - values["rm"]
    lambda_lim = values["lambda_override"]
    if lambda_lim is None:
        lambda_lim = 20 * a * sqrt(1 + 2 * omega) * c / sqrt(n)
    kc = sqrt(values["fck"] / 20) * min(n * width / 170, 0.2) / (1 + phi_eff)
    ecd = values["ec"] / values["gamma_e"]
    ei = kc * ecd * inertia + values["es"] * steel_i
    nb = pi**2 * ei / l0**2
    beta = pi**2 / values["c0"]
    needs = width >= lambda_lim
    message = "Kriterij vitkosti zahteva učinke drugega reda." if needs else "Po kriteriju vitkosti je mogoče učinek drugega reda zanemariti."
    steps = [
        step("Vitkost", "lambda = l0 / sqrt(Ic / Ac)", width),
        step("Mejna vitkost", "lambda_lim = 20 A B C / sqrt(n), ali vnesena projektna meja", lambda_lim),
        step("Normirana osna sila", "n = NEd / (Ac × fcd)", n),
        step("Učinkoviti koeficient lezenja", "phi_ef = phi × |M0Eqp| / |M0Ed|", phi_eff),
        step("Vztrajnostni moment betona", "Ic = b × h³/12", inertia / 1e4, "cm⁴"),
        step("Vztrajnostni moment armature", "Is = suma(As,i × zi²)", steel_i / 1e4, "cm⁴"),
        step("Faktor razpokanosti in lezenja", "Kc = sqrt(fck/20) × min(n × lambda/170; 0,2) / (1 + phi_ef)", kc),
        step("Nazivna togost", "EI = Kc × (Ecm/gamma_E) × Ic + Es × Is", ei / 1e9, "kNm²"),
        step("Kritična sila", "NB = π² × EI / l0²", nb / 1000, "kN"),
        step("Faktor porazdelitve momenta", "beta = π² / c0", beta),
        step("Najmanjši moment zaradi ekscentričnosti", "NEd × max(h/30; 20 mm)", m_min, "kNm"),
    ]
    if force >= nb:
        return [check("Kritična sila nazivne togosti", force / 1000, nb * (1 - 1e-10) / 1000, "kN")], (
            "NEd dosega ali presega NB. Povečani moment ni določljiv z izbranim modelom."
        ), steps
    amplified = max(m_min, moment * (1 + beta / (nb / force - 1)) if needs else moment)
    steps.append(step("Projektni moment za kontrolo prereza",
                      "MEd = max(NEd × e_min; M0Ed × (1 + beta / (NB/NEd − 1))) pri potrebnem drugem redu", amplified, "kNm"))
    return {
        "checks": [],
        "details": message + f" MEd za ločeno kontrolo odpornosti prereza znaša {display_value(amplified, 'kNm')}.",
        "steps": steps,
    }


COLUMN_CHECKS = (
    ConcreteCheck(
        TaskMeta("ec2_rect_uls", "MSN · Pravokotni prerez – interakcija N–M",
                 "Pravokotni AB prerez z dvema plastema armature in enoosnim upogibom. Tlak v N je pozitiven, "
                 "pozitivni moment pomeni nateg spodaj."),
        (*SECTION, Field("N", "NEd · osna sila (+ tlak)", "kN", 500, -100000, 100000),
         Field("M", "MEd · projektni upogibni moment", "kNm", 100, -1e5, 1e5), *MATERIAL, *STEEL, ES),
        section_resistance, EC2_SI, "EC2 3.1.7, 3.2.7 in 6.1. Interakcijski_MSN_pravokotni, int.diagrami in lamele-MSN. "
        "Prispevek betona na mestu tlačene armature je odštet; Excel uporablja bruto integracijo.",
        examples=(("Excel · pravokotni prerez 1000 × 200 mm", {
            "b": 1000, "h": 200, "as_top": 500, "as_bottom": 500, "a_top": 40, "a_bottom": 40, "N": 500, "M": 100,
        }),),
    ),
    ConcreteCheck(
        TaskMeta("ec2_column_second_order", "MSN · Steber – učinki drugega reda",
                 "Metoda nazivne togosti za izolirani tlačni element s konstantnim pravokotnim prerezom. "
                 "Vnesite učinkovito dolžino in moment prvega reda z nepopolnostmi v obravnavani smeri."),
        (*SECTION, Field("l0", "l0 · učinkovita uklonska dolžina", "m", 5.25, 0.2, 50),
         Field("N", "NEd · tlačna osna sila", "kN", 1865, 1, 1e5),
         Field("M0", "M0Ed · moment prvega reda", "kNm", 106, -1e5, 1e5),
         Field("Mqp", "M0Eqp · navidezno stalni moment", "kNm", 41, -1e5, 1e5),
         Field("creep", "phi · končni količnik lezenja", "", 2.5, 0, 10),
         Field("rm", "rm · predznačeno razmerje krajnih momentov", "", 1, -1, 1),
         Field("c0", "c0 · potek momenta prvega reda", "", 12, 8, 12),
         Field("ec", "Ecm · modul betona", "MPa", 33000, 10000, 50000),
         Field("gamma_e", "gamma_E · faktor modula betona", "", 1.2, 1, 2),
         Field("lambda_override", "Projektna meja vitkosti (če je posebej določena)", "", None, 1, 500),
         *MATERIAL, *STEEL, ES),
        nominal_stiffness, EC2_SI, "EC2 5.8.3.1, 5.8.4 in 5.8.7. MSN - steber TDR, TDR, B26:B31 in N13:N18.",
        examples=(("Excel · TDR, šibka os", {
            "b": 1000, "h": 400, "as_top": 2827.43338823, "as_bottom": 4181.45982793,
            "a_top": 50, "a_bottom": 50, "lambda_override": 31.0668223847,
        }),),
    ),
)

