from math import floor, radians, sin, sqrt, tan

from .base import TaskMeta
from .concrete_checks import MATERIAL, STEEL, ConcreteCheck, Field, check, concrete_strength, step
from .service_checks import bar_area, integer


def shear(values: dict):
    checks, details, steps, _ = shear_calculation(values)
    return checks, details, steps


def shear_calculation(values: dict):
    b, h, d = (values[key] for key in ("b", "h", "d"))
    if not 0 < d < h:
        raise ValueError("Statična višina d mora biti manjša od višine prereza h.")
    fck, fcd = values["fck"], concrete_strength(values)
    fyk, fywd = values["fyk"], values["fyk"] / values["gamma_s"]
    z = 0.9 * d
    cot = values["cot_theta"]
    angle = radians(values["alpha"])
    cot_alpha = 1 / tan(angle)
    sin_alpha = sin(angle)
    force = abs(values["V"])
    rho = min(values["as_long"] / (b * d), 0.02)
    sigma_cp = min(values["N"] * 1000 / (b * h), 0.2 * fcd)
    k = min(1 + sqrt(200 / d), 2)
    v_min = 0.035 * k**1.5 * sqrt(fck)
    concrete_stress = max(0.18 / values["gamma_c"] * k * (100 * rho * fck)**(1 / 3), v_min)
    vrd_c = max(0, concrete_stress + 0.15 * sigma_cp) * b * d / 1000

    nu = 0.6 * (1 - fck / 250)
    vrd_max = b * z * nu * fcd * (cot + cot_alpha) / (1 + cot**2) / 1000
    area = integer(values["legs"], "Število krakov stremena") * bar_area(values["phi"])
    asw_min = 0.08 * sqrt(fck) / fyk * b * sin_alpha * 1000
    required_for_shear = force * 1e6 / (z * fywd * (cot + cot_alpha) * sin_alpha)
    required = max(asw_min, required_for_shear) if force > vrd_c else asw_min
    actual = area / values["s"] * 1000
    s_max = 0.75 * d * (1 + cot_alpha)
    st_max = min(0.75 * d, 600)
    spacing_control = min(s_max, area * 1000 / required)
    extra_steel = 0.5 * force * 1000 * max(0, cot - cot_alpha) / fywd
    diagonal_clause = "6.9" if values["alpha"] == 90 else "6.14"
    checks = [
        check("Tlačna diagonala |VEd| / VRd,max", force, vrd_max, "kN"),
        check("Strižna armatura Asw/s", required, actual, "mm²/m"),
        check("Vzdolžni razmik stremen", values["s"], s_max, "mm"),
    ]
    if values["st"] is not None:
        checks.append(check("Prečni razmik krakov", values["st"], st_max, "mm"))
    return checks, (
        "Potrebna je računska strižna armatura." if force > vrd_c
        else "VEd je znotraj VRd,c. V nosilcu je preverjena najmanjša strižna armatura."
    ), [
        step("Velikost projektne prečne sile", "V = |VEd|", force, "kN"),
        step("Ročica notranjih sil", "z = 0,9 × d", z, "mm"),
        step("Delež vzdolžne armature", "rho_l = min(Asl / (b × d), 0,02)", rho),
        step("Povprečna tlačna napetost", "sigma_cp = min(NEd / Ac, 0,2 × fcd)", sigma_cp, "MPa"),
        step("Strižna nosilnost brez stremen", "VRd,c = [max(CRd,c × k × (100 × rho_l × fck)^(1/3), vmin) + 0,15 × sigma_cp] × b × d (6.2)", vrd_c, "kN"),
        step("Redukcijski faktor tlačne trdnosti", "nu = 0,6 × (1 − fck / 250) (6.6N)", nu),
        step("Meja tlačne diagonale", f"VRd,max = b × z × nu × fcd × (cot theta + cot alpha) / (1 + cot² theta) ({diagonal_clause})", vrd_max, "kN"),
        step("Računska količina stremen pri VEd > VRd,c", "(Asw/s)req = |VEd| / [z × fywd × (cot theta + cot alpha) × sin alpha]", required_for_shear, "mm²/m"),
        step("Najmanjša strižna armatura", "(Asw/s)min = 0,08 × √fck × b × sin alpha / fyk", asw_min, "mm²/m"),
        step("Vgrajena strižna armatura", "Asw/s = n × π × φ² / (4 × s)", actual, "mm²/m"),
        step("Največji vzdolžni razmik za izbrano streme", "s = min(0,75 × d × (1 + cot alpha), Asw / (Asw/s)potr)", spacing_control, "mm"),
        step("Največji prečni razmik krakov", "s_t,max = min(0,75 × d, 600 mm)", st_max, "mm"),
        step("Dodatek vzdolžne natezne armature zaradi striga", "Delta As = 0,5 × |VEd| × (cot theta − cot alpha) / fywd (6.18)", extra_steel, "mm²"),
    ], {"z": z, "rho": rho, "sigma_cp": sigma_cp, "k": k, "vrd_c": vrd_c,
        "vrd_max": vrd_max, "required": required, "actual": actual, "s_max": s_max, "area": area}


def reinforcement(values: dict):
    b, h, phi = (values[key] for key in ("b", "h", "phi"))
    n1 = integer(values["n1"], "Število palic v prvi vrsti")
    n2 = integer(values["n2"], "Število palic v drugi vrsti")
    clear_min = max(phi, values["dg"] + 5, 20)
    width = b - 2 * (values["cover"] + values["link"])
    a1 = values["cover"] + values["link"] + phi / 2
    a2 = a1 + phi + values["gap2"]
    a = (n1 * a1 + n2 * a2) / (n1 + n2)
    d = h - a
    if width < phi or d <= h / 2 or (n2 and a2 + phi / 2 >= h - values["cover"]):
        raise ValueError("V prerezu ni prostora za podano geometrijo armature.")
    n_max = floor((width + clear_min) / (phi + clear_min))
    fcd, fyd = concrete_strength(values), values["fyk"] / values["gamma_s"]
    fctm = values["fctm"]
    n_tension = values["N"] * 1000
    moment_about_steel = values["M"] * 1e6 - n_tension * (d - h / 2)
    if moment_about_steel < 0:
        raise ValueError("Kombinacija spada zunaj modela ene natezne cone. Preverite predznak in natezno stran.")
    x_limit = d * min(0.45, 0.0035 / (0.0035 + fyd / 200_000))
    a_limit = 0.8 * x_limit
    m_limit = b * fcd * a_limit * (d - a_limit / 2)
    # Stable quadratic solution of Ms = b fcd ap (d - ap/2).
    evaluated_moment = min(moment_about_steel, m_limit)
    compressed_block = 2 * evaluated_moment / (b * fcd * (d + sqrt(d**2 - 2 * evaluated_moment / (b * fcd))))
    force_concrete = b * fcd * compressed_block
    if force_concrete + n_tension < -1e-6:
        raise ValueError("Natezna armatura v tem modelu ni v nategu. Potreben je drug računski model prereza.")

    as_calculated = max(0, (force_concrete + n_tension) / fyd)
    as_min = max(0.26 * fctm / values["fyk"], 0.0013) * b * d
    as_actual = (n1 + n2) * bar_area(phi)
    checks = [
        check("Meja enojno armiranega modela", moment_about_steel / 1e6, m_limit / 1e6, "kNm"),
        check("Potrebna vzdolžna armatura", max(as_calculated, as_min), as_actual, "mm²"),
        check("Največja vzdolžna armatura", as_actual, 0.04 * b * h, "mm²"),
        check("Število palic v najbolj polni vrsti", max(n1, n2), n_max),
    ]
    if n2:
        checks.append(check("Vertikalna svetla razdalja med vrstama", clear_min, values["gap2"], "mm"))
    return checks, (
        "Pravokotni nadomestni tlačni blok in ena natezna cona v eni ali dveh vrstah. "
        "Pri preseženi meji tlačnega bloka je As izračunan pri mejni vrednosti modela."
    ), [
        step("Najmanjša svetla razdalja med palicami", "emin = max(φ, dg + 5 mm, 20 mm) (EC2 8.2)", clear_min, "mm"),
        step("Največ palic v eni vrsti", "nmax = floor((b − 2(cnom + φstreme) + emin) / (φ + emin))", n_max),
        step("Statična višina", "d = h − (n1 × a1 + n2 × a2) / (n1 + n2)", d, "mm"),
        step("Moment glede na natezno armaturo", "Ms = |MEd| − N_t × (d − h/2)", moment_about_steel / 1e6, "kNm"),
        step("Projektna trdnost betona", "fcd = alpha_cc × fck / gamma_c", fcd, "MPa"),
        step("Projektna trdnost jekla", "fyd = fyk / gamma_s", fyd, "MPa"),
        step("Tlačna sila tlačnega bloka", "C = b × 0,8x × fcd; Ms = C × (d − 0,4x)", force_concrete / 1000, "kN"),
        step("Računska natezna armatura", "As,rač = (C + N_t) / fyd", as_calculated, "mm²"),
        step("Najmanjša natezna armatura", "As,min = max(0,26 × fctm/fyk; 0,0013) × b × d (9.1)", as_min, "mm²"),
        step("Dejanska armatura", "As = (n1 + n2) × π × φ² / 4", as_actual, "mm²"),
    ]


BEAM_DESIGN = (
    ConcreteCheck(
        TaskMeta("uls_shear_detail", "MSN · Strig nosilca – stremena in razmiki",
                 "Strig pravokotnega AB prereza brez prednapetja in torzije. "
                 "Vnesite VEd in pripadajočo NEd iz iste kombinacije. Tlak ima pozitiven predznak."),
        (Field("b", "b · širina prereza", "mm", 300, 50, 10000),
         Field("h", "h · višina prereza", "mm", 400, 50, 10000),
         Field("d", "d · statična višina", "mm", 360, 20, 10000),
         Field("V", "VEd · projektna prečna sila", "kN", 100, -1e6, 1e6),
         Field("N", "NEd · osna sila (+ tlak)", "kN", 10, -1e6, 1e6),
         Field("as_long", "Asl · zasidrana natezna armatura", "mm²", 339.292, 1, 100000),
         Field("cot_theta", "cot θ · tlačna diagonala", "", 1, 1, 2.5),
         Field("alpha", "α · naklon stremen glede na os", "°", 90, 45, 90),
         Field("phi", "Premer stremena", "mm", 8, 4, 50),
         Field("legs", "Število strižnih krakov", "", 2, 1, 20),
         Field("s", "Vzdolžni razmik stremen", "mm", 100, 1, 10000),
         Field("st", "Prečni razmik krakov", "mm", 220, 1, 10000),
         *MATERIAL, *STEEL),
        shear, sources="EC2 6.2.2, 6.2.3 in 9.2.2. MSN_kontrola striga_nosilec (B29, F29, B42:B48), "
        "ter list MSN v paviljonski preglednici.",
    ),
    ConcreteCheck(
        TaskMeta("uls_reinforcement", "MSN · Potrebna armatura in razporeditev palic",
                 "Pravokotni prerez z eno natezno cono. Vnesite velikost momenta in pripadajočo osno silo. "
                 "Natezna osna sila ima tukaj pozitiven predznak."),
        (Field("b", "b · širina prereza", "mm", 300, 50, 10000),
         Field("h", "h · višina prereza", "mm", 600, 50, 10000),
         Field("M", "|MEd| · projektni moment", "kNm", 258.07, 0, 100000),
         Field("N", "NEd · osna sila (+ nateg)", "kN", 0, -100000, 100000),
         Field("phi", "Premer vzdolžne palice", "mm", 16, 6, 50),
         Field("n1", "Število palic v prvi vrsti", "", 6, 1, 100),
         Field("n2", "Število palic v drugi vrsti", "", 0, 0, 100),
         Field("gap2", "Svetla razdalja med vrstama", "mm", 21, 0.1, 10000),
         Field("cover", "cnom · nazivni krovni sloj", "mm", 30, 5, 200),
         Field("link", "Premer stremena", "mm", 10, 4, 30),
         Field("dg", "Največje zrno agregata", "mm", 16, 4, 64),
         Field("fctm", "fctm · srednja natezna trdnost", "MPa", 3.2, 0.5, 8),
         Field("fck", "fck · tlačna trdnost betona", "MPa", 35, 12, 50), *MATERIAL[1:], *STEEL),
        reinforcement, sources="EC2 3.1.7, 6.1, 8.2 in 9.2.1. MSN_Armatura (F8:F27), "
        "lista MSN v paviljonskem in pravokotnem primeru. Tlačni blok nadomesti interpolacijo tabel ks.",
    ),
)

