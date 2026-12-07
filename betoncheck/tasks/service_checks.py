from functools import partial
from math import pi, sin, sqrt

from betoncheck.core.service_section import (
    Section,
    rectangular_inertia,
    round_section,
    solve_stress,
    stress_limited_moment,
)

from .base import TaskMeta
from .concrete_checks import ConcreteCheck, Field, FieldInputError, check, display_value, step


SERVICE_BASIS = "MSU · EN 1992-1-1:2004 + AC:2010, poglavje 7 (prva generacija)."
FCK = Field("fck", "fck · tlačna trdnost betona", "MPa", 30, 12, 50)
FYK = Field("fyk", "fyk · meja tečenja jekla", "MPa", 500, 400, 600)
ECT = Field("fct", "fct,eff · natezna trdnost betona", "MPa", 2.9, 0.1, 10)
MODULI = (
    Field("ec", "Ecm · modul betona", "MPa", 33000, 10000, 50000),
    Field("es", "Es · modul jekla", "MPa", 200000, 150000, 230000),
    ECT,
)
RECT_GEOMETRY = (
    Field("b", "b · širina prereza", "mm", 300, 50, 10000),
    Field("h", "h · višina prereza", "mm", 600, 50, 10000),
    Field("a", "a spodaj · od roba do težišča armature", "mm", 48, 5, 5000),
    Field("at", "a zgoraj · od roba do težišča armature", "mm", 48, 5, 5000),
)
RECT_BARS = (
    Field("n", "Število vzdolžnih palic spodaj", "", 4, 1, 100),
    Field("diameter", "Premer spodnjih palic", "mm", 20, 6, 50),
    Field("nt", "Število vzdolžnih palic zgoraj", "", 2, 0, 100),
    Field("diameter_top", "Premer zgornjih palic", "mm", 16, 6, 50),
)
ROUND_GEOMETRY = (
    Field("D", "D · premer prereza", "mm", 1200, 150, 10000),
    Field("a", "a · radialni odmik osi palic", "mm", 100, 10, 5000),
    Field("n", "Število enakomerno razporejenih palic", "", 30, 4, 200),
    Field("diameter", "Premer vzdolžne palice", "mm", 32, 6, 50),
)
LOADS = (
    Field("N", "N · osna sila (+ tlak)", "kN", 0, -100000, 100000),
    Field("M", "M · moment o težišču betona (+ nateg spodaj)", "kNm", 160, -100000, 100000),
)
STRESS_LIMITS = (
    FCK, FYK,
    Field("kc", "Delež fck (npr. 0,45 za linearno lezenje)", "", 0.45, 0.1, 1),
    Field("ks", "Delež fyk pri natezni napetosti", "", 0.8, 0.1, 1),
)
CRACK = (
    Field("kt", "kt · trajanje (0,4 dolgotrajno, 0,6 kratkotrajno)", "", 0.4, 0.4, 0.6),
    Field("wmax", "Mejna širina razpoke", "mm", 0.3, 0.01, 2),
    Field("prior", "Predhodno razpokan (0 ne, 1 da)", "", 0, 0, 1),
)


def integer(value: float, title: str) -> int:
    if int(value) != value:
        raise ValueError(f"{title} mora biti celo število.")
    return int(value)


def bar_area(diameter: float) -> float:
    return pi * diameter**2 / 4


def rect_section(v: dict) -> Section:
    h, b, a, at = (v[key] for key in ("h", "b", "a", "at"))
    if max(a, at) >= h / 2:
        raise ValueError("Odmika težišč armature morata biti manjša od polovice višine.")
    n = integer(v["n"], "Število palic spodaj")
    nt = integer(v["nt"], "Število palic zgoraj")
    for count, diameter, offset in ((n, v["diameter"], a), (nt, v["diameter_top"], at)):
        if count and (diameter >= 2 * offset or count * diameter > b):
            raise ValueError("Geometrija in premeri ne omogočajo vnesene razporeditve palic.")
    bars = [(h - a, n * bar_area(v["diameter"]))]
    if nt:
        bars.append((at, nt * bar_area(v["diameter_top"])))
    return Section(h, b, tuple(bars))


def circular_section(v: dict) -> Section:
    radius = v["D"] / 2 - v["a"]
    count = integer(v["n"], "Število palic")
    if radius <= 0 or v["a"] <= v["diameter"] / 2 or 2 * radius * sin(pi / count) <= v["diameter"]:
        raise ValueError("Preverite radialni odmik, premer in število palic. Palice morajo ležati znotraj prereza brez prekrivanja.")
    return round_section(v["D"], radius, count, bar_area(v["diameter"]))


def validate_rectangular_rows(v: dict) -> None:
    """Check that the two layers fit the section and do not touch."""
    for count, diameter, offset in (("n", "diameter", "a"), ("nt", "diameter_top", "at")):
        if not v[count]:
            continue
        if v[diameter] >= 2 * v[offset]:
            raise FieldInputError(offset, "Odmik osi mora biti večji od polmera palice.")
        if v[count] == 1:
            if v[diameter] >= v["b"]:
                raise FieldInputError("b", "Sredinska palica mora ležati znotraj prereza.")
            continue
        side_axis = v["side_axis"]
        if side_axis <= v[diameter] / 2 or 2 * side_axis >= v["b"]:
            raise FieldInputError("side_axis", "Osi skrajnih palic morajo ležati znotraj prereza za najmanj polmer palice.")
        if (v["b"] - 2 * side_axis) / (v[count] - 1) <= v[diameter]:
            raise FieldInputError(count, "Med palicami v tem sloju mora ostati pozitivna svetla razdalja.")
    if v["nt"] and v["h"] - v["at"] - v["a"] <= (v["diameter"] + v["diameter_top"]) / 2:
        raise FieldInputError("at", "Zgornji in spodnji sloj zasedata isti del višine prereza.")


def stress_and_crack(v: dict, circular: bool = False):
    if not circular:
        validate_rectangular_rows(v)
    section = circular_section(v) if circular else rect_section(v)
    ec, es, h = v["ec"], v["es"], section.height
    normal, moment = v["N"] * 1000, v["M"] * 1e6
    precracked = integer(v["prior"], "Podatek o predhodnem razpokanju")
    if v["kt"] not in (0.4, 0.6):
        raise ValueError("Za kt izberite 0,4 (dolgotrajno) ali 0,6 (kratkotrajno).")
    uncracked = solve_stress(section, ec, es, normal, moment, False)
    concrete_tension = max(0.0, -uncracked.stress_top, -uncracked.stress_bottom)
    cracked = bool(precracked or concrete_tension > v["fct"])
    result = solve_stress(section, ec, es, normal, moment, True) if cracked else uncracked
    oriented = section.reversed() if result.reversed_axes else section
    if circular:
        count = int(v["n"])
        diameter = v["diameter"]
        spacing = (v["D"] - 2 * v["a"]) * sin(pi / count)
        cover = v["a"] - diameter / 2
    else:
        n, diameter, a = (
            (int(v["nt"]), v["diameter_top"], v["at"]) if result.reversed_axes
            else (int(v["n"]), v["diameter"], v["a"])
        )
        cover = a - diameter / 2
        # The entered side distance is measured to the axis of the outer bars.
        side_axis = v["side_axis"]
        spacing = (section.width - 2 * side_axis) / (n - 1) if n > 1 else float("inf")

    checks = [
        check("Tlačna napetost betona", result.compression, v["kc"] * v["fck"], "MPa"),
        check("Natezna napetost jekla", result.steel_tension, v["ks"] * v["fyk"], "MPa"),
    ]
    steps = [
        step("Skupna vzdolžna armatura", "As = suma(n × π × φ² / 4)", sum(area for _, area in section.bars), "mm²"),
        step("Razmerje modulov", "alpha_e = Es / Ecm", es / ec),
        step("Nateg betona pred razpokanjem", "sigma_ct = največja natezna napetost v nerazpokanem prerezu", concrete_tension, "MPa"),
        step("Ravnotežje osne sile", "N_R = integral(sigma_c × dA) + suma(F_s,neto)", result.normal / 1000, "kN"),
        step("Ravnotežje momenta", "M_R = integral(sigma_c × (h/2 − y) × dA) + suma(F_s,neto × (h/2 − y))",
             result.moment / 1e6 * (-1 if result.reversed_axes else 1), "kNm"),
        step("Višina tlačne cone", "x = epsilon_c / kappa, omejeno na [0, h]", result.depth, "mm"),
        step("Ukrivljenost", "kappa iz ravnotežja N in M ob hipotezi ravnih prerezov",
             result.curvature * 1e6 * (-1 if result.reversed_axes else 1), "1/km"),
        step("Robna tlačna napetost", "sigma_c = Ecm × epsilon_c", result.compression, "MPa"),
        step("Mejna tlačna napetost", "sigma_c,mej = delež fck × fck", v["kc"] * v["fck"], "MPa"),
        step("Natezna napetost jekla", "sigma_s = Es × največja natezna deformacija palice", result.steel_tension, "MPa"),
        step("Mejna natezna napetost", "sigma_s,mej = delež fyk × fyk", v["ks"] * v["fyk"], "MPa"),
    ]
    width = 0.0
    if cracked and result.steel_tension > 0:
        if result.depth >= h:
            raise ValueError("Iz podanih podatkov ni mogoče določiti nateznega območja za razpoke.")
        tension_bars = [y for y, _ in oriented.bars if y > result.depth]
        if not tension_bars or (not circular and not n):
            raise ValueError("Na natezni strani je za račun razpok potrebna vzdolžna armatura.")
        a_tension = h - max(tension_bars)
        if result.depth > 0:
            effective_depth = min(2.5 * a_tension, (h - result.depth) / 3, h / 2)
            depth_formula = "hc,eff = min(2,5 × a, (h − x) / 3, h / 2)"
            k2 = 0.5
        else:
            effective_depth = min(2.5 * a_tension, h / 2)
            depth_formula = "hc,eff = min(2,5 × a, h / 2) pri prerezu v nategu"
            epsilon_1 = abs(result.strain_mid - result.curvature * h / 2)
            epsilon_2 = abs(result.strain_mid + result.curvature * h / 2)
            k2 = (epsilon_1 + epsilon_2) / (2 * epsilon_1)
        area_effective = oriented.integrals(h)[0] - oriented.integrals(h - effective_depth)[0]
        area_steel = sum(area for y, area in oriented.bars if y >= h - effective_depth)
        if not area_steel:
            raise ValueError("V učinkovitem nateznem območju ni vzdolžne armature za račun razpok.")
        rho = area_steel / area_effective
        if spacing <= 5 * (cover + diameter / 2):
            sr = 3.4 * cover + 0.8 * k2 * 0.425 * diameter / rho
            sr_formula = "sr,max = 3,4 × c + 0,8 × k2 × 0,425 × φ / rho_p,eff (7.11)"
        else:
            sr = 1.3 * (h - result.depth)
            sr_formula = "sr,max = 1,3 × (h − x), pri večjih razmikih (7.14)"
        sigma = result.steel_tension
        delta = max((sigma - v["kt"] * v["fct"] * (1 + es / ec * rho) / rho) / es, 0.6 * sigma / es)
        width = sr * delta
        steps.extend([
            step("Krovni sloj vzdolžne armature", "c = a − φ / 2 (EC2 7.3.4)", cover, "mm"),
            step("Višina učinkovitega območja", depth_formula, effective_depth, "mm"),
            step("Učinkovita površina betona", "Ac,eff = integral širine prereza čez hc,eff", area_effective, "mm²"),
            step("Delež armature v učinkovitem območju", "rho_p,eff = As,eff / Ac,eff", rho),
            step("Razporeditev deformacije", "k2 = 0,5 pri upogibu, do 1 pri nategu", k2),
            step("Največji razmik razpok", sr_formula, sr, "mm"),
            step("Razlika srednjih deformacij", "Delta epsilon = max((sigma_s − kt × fct,eff × (1 + alpha_e × rho) / rho) / Es, 0,6 × sigma_s / Es) (7.9)", delta),
            step("Računska širina razpoke", "wk = sr,max × Delta epsilon (7.8)", width, "mm"),
        ])
    else:
        reason = "wk = 0, ker natezna napetost betona ne presega fct,eff in ni predhodnih razpok."
        if cracked:
            reason = "wk = 0, ker v tej kombinaciji ni natezne napetosti armature."
        steps.append(step("Širina razpoke za to kombinacijo", reason, 0, "mm"))
    checks.append(check("Računska širina razpoke wk", width, v["wmax"], "mm"))
    if circular:
        limits = (v["kc"] * v["fck"], v["ks"] * v["fyk"])
        for side, geometry in ((1, section), (-1, section.reversed())):
            capacity = stress_limited_moment(geometry, ec, es, normal, *limits)
            if capacity is not None:
                title = "pozitivni M" if side > 0 else "negativni M"
                steps.append(step(
                    f"Meja interakcije pri podani N, {title}",
                    "Ravnotežje N pri doseženi meji sigma_c ali sigma_s. Razpokan linearno elastični prerez.",
                    side * capacity / 1e6, "kNm",
                ))
    condition = "Razpokan prerez" if cracked else "Nerazpokan prerez"
    if result.reversed_axes:
        condition += ", lokalne koordinate so obrnjene glede na vnos prereza"
    details = condition + ". Jeklo in tlačeni beton sta modelirana linearno elastično."
    if circular:
        return checks, details, steps
    ordinate = (lambda depth: h - depth) if result.reversed_axes else (lambda depth: depth)
    concrete = [[0, result.stress_top], [h, result.stress_bottom]]
    if 0 < result.depth < h:
        concrete.insert(1, [result.depth, 0])
    return {
        "checks": checks, "details": details, "steps": steps,
        "section_profile": {
            "concrete": sorted([ordinate(y), stress] for y, stress in concrete),
            "steel": sorted([ordinate(y), stress] for (y, _), stress in zip(oriented.bars, result.stresses_steel)),
            "axis": ordinate(result.depth) if 0 < result.depth < h else None,
        },
    }


def slenderness(v: dict):
    fck, length, b, d = (v[key] for key in ("fck", "span", "b", "d"))
    rho = v["as_req"] / (b * d)
    rho_top = v["as_top_req"] / (b * d)
    rho0 = sqrt(fck) / 1000
    if rho <= rho0:
        base = 11 + 1.5 * sqrt(fck) * rho0 / rho + 3.2 * sqrt(fck) * (rho0 / rho - 1)**1.5
        formula = "11 + 1,5 √fck × rho0/rho + 3,2 √fck × (rho0/rho − 1)^1,5 (7.16a)"
    else:
        if rho_top >= rho:
            raise ValueError("Pri rho > rho0 mora biti delež tlačne armature manjši od natezne.")
        base = 11 + 1.5 * sqrt(fck) * rho0 / (rho - rho_top) + sqrt(fck) * sqrt(rho_top / rho0) / 12
        formula = "11 + 1,5 √fck × rho0/(rho − rho') + √fck × √(rho'/rho0) / 12 (7.16b)"
    span_factor = min(1.0, v["span_cap"] / length) if v["span_cap"] else 1
    steel_factor = 310 / v["sigma"]
    maximum = v["K"] * base * span_factor * steel_factor * v["shape_factor"]
    ratio = length * 1000 / d
    return [check("Vitkost prereza l/d", ratio, maximum)], "Posredna kontrola povesov po EC2 7.4.2.", [
        step("Delež zahtevane natezne armature", "rho = As,req / (b × d)", rho),
        step("Delež zahtevane tlačne armature", "rho' = As',req / (b × d)", rho_top),
        step("Referenčni delež", "rho0 = √fck / 1000", rho0),
        step("Osnovno mejno razmerje", formula, base),
        step("Popravek glede na razpon", "min(1, l_mejni / l); 1 za prazen vnos", span_factor),
        step("Popravek za napetost v jeklu", "310 / sigma_s", steel_factor),
        step("Mejno razmerje", "(l/d)mej = K × osnovno razmerje × faktor razpona × faktor jekla × faktor oblike", maximum),
        step("Dejansko razmerje", "l/d = razpon v mm / statična višina v mm", ratio),
    ]


MSU_POVESI_INPUTS = {
    "span": 6.4, "q": 32.06, "MA": 0, "MB": 0, "b": 300, "h": 600, "a": 48, "at": 48,
    "n": 7, "nt": 2, "diameter": 16, "diameter_top": 16, "ec": 34000, "es": 200000,
    "fct": 3.2, "creep": 2.1, "shrinkage": 0.42887460542975353, "beta": 0.5,
    "limit_divisor": 300,
}
# MSU_Povesi!H43 (cm); J44 = OK.
MSU_POVESI_REFERENCE_MM = 18.076162885391032


def deflection(v: dict):
    if v["beta"] not in (0.5, 1):
        raise ValueError("Za beta izberite 0,5 (trajna ali ponavljajoča se) ali 1 (kratkotrajna obtežba).")
    section = rect_section(v)
    length = v["span"] * 1000
    q, ma, mb = (v[key] for key in ("q", "MA", "MB"))
    ec_eff = v["ec"] / (1 + v["creep"])
    alpha = v["es"] / ec_eff
    frames = []
    for oriented in (section, section.reversed()):
        x1, i1, s1 = rectangular_inertia(oriented, alpha, False)
        x2, i2, s2 = rectangular_inertia(oriented, alpha, True)
        mcr = v["fct"] * i1 / (section.height - x1)
        frames.append((x1, i1, s1, x2, i2, s2, mcr))

    intervals = 400
    dx = length / intervals
    maximum_moment = 0.0
    bending = [0.0, 0.0]
    slopes = [0.0, 0.0]
    previous = None
    samples = []
    moments = []
    for index in range(intervals + 1):
        x = index * dx
        position = index / intervals
        m = (ma * (1 - position) + mb * position) * 1e6 + q * x * (length - x) / 2
        maximum_moment = max(maximum_moment, abs(m))
        moments.append(m / 1e6)
        sign = -1 if m < 0 else 1
        _, i1, s1, _, i2, s2, mcr = frames[m < 0]
        zeta = 1 - v["beta"] * (mcr / m)**2 if abs(m) > mcr else 0
        if zeta and m < 0 and not v["nt"]:
            raise ValueError("Negativni moment povzroča razpoke na zgornji strani. Vnesite zgornjo armaturo.")
        load = m / ec_eff * ((1 - zeta) / i1 + zeta / i2)
        shrinkage = sign * v["shrinkage"] / 1000 * alpha * ((1 - zeta) * s1 / i1 + zeta * s2 / i2)
        current = (load, shrinkage)
        if previous is not None:
            for j in range(2):
                bending[j] += slopes[j] * dx + dx**2 * (2 * previous[j] + current[j]) / 6
                slopes[j] += (previous[j] + current[j]) * dx / 2
        samples.append(tuple(bending))
        previous = current

    # Integrate w'' = -kappa and subtract the chord between supports, w(0)=w(L)=0.
    positions = [tuple((index / intervals) * end - sample for end, sample in zip(bending, values))
                 for index, values in enumerate(samples)]
    midspan_loading, midspan_shrinkage = positions[intervals // 2]
    governing = max(range(len(positions)), key=lambda index: abs(sum(positions[index])))
    deflected = sum(positions[governing])
    limit = length / v["limit_divisor"]
    steps = [
        step("Učinkoviti modul betona", "Ec,eff = Ecm / (1 + phi_lezenja)", ec_eff, "MPa"),
        step("Največji absolutni moment v razponu", "M(x) = MA(1 − x/l) + MB(x/l) + q × x(l − x)/2", maximum_moment / 1e6, "kNm"),
    ]
    for title, (x1, i1, _, x2, i2, _, mcr) in zip(("nateg spodaj", "nateg zgoraj"), frames):
        steps.extend([
            step(f"Nerazpokan vztrajnostni moment, {title}", "I_I = integral(transformiranega prereza × (y − x_I)²)", i1 / 1e4, "cm⁴"),
            step(f"Nevtralna os razpokanega prereza, {title}", "x_II iz ravnotežja tlačenega betona in armature", x2, "mm"),
            step(f"Razpokan vztrajnostni moment, {title}", "I_II = integral(tlačenega transformiranega prereza × (y − x_II)²)", i2 / 1e4, "cm⁴"),
            step(f"Moment prve razpoke, {title}", "Mcr = fct,eff × I_I / (h − x_I)", mcr / 1e6, "kNm"),
        ])
    steps.extend([
        step("Pomik v sredini zaradi obtežbe", "kappa = (1 − zeta) × M/(Ec,eff × I_I) + zeta × M/(Ec,eff × I_II); zeta = 1 − beta(Mcr/M)² po razpoki", midspan_loading, "mm"),
        step("Pomik v sredini zaradi krčenja", "kappa_cs = epsilon_cs × alpha_e × S/I za stanji I in II, interpolirano z istim zeta", midspan_shrinkage, "mm"),
        step("Največji pomik glede na tetivo podpor", "w'' = −(kappa + kappa_cs), w(0) = w(l) = 0. Odsek je razdeljen na 400 intervalov.", deflected, "mm"),
        step("Lega največjega absolutnega pomika", "x = indeks × l / 400", governing * dx / 1000, "m"),
        step("Mejni pomik", "w_mej = razpon / vneseni delitelj", limit, "mm"),
    ])
    if v == MSU_POVESI_INPUTS:
        steps.extend([
            step("Referenčni pomik v Excelu",
                 "MSU_Povesi!H43 (cm × 10); H43 = F40 + M37, status v J44 = OK",
                 MSU_POVESI_REFERENCE_MM, "mm"),
            step("Razlika glede na Excel",
                 "w_BetonCheck − w_Excel. Excel interpolira izračunana pomika; BetonCheck integrira lokalno ukrivljenost.",
                 deflected - MSU_POVESI_REFERENCE_MM, "mm"),
        ])

    minimum_moment = min(range(len(moments)), key=moments.__getitem__)
    peak_moment = max(range(len(moments)), key=moments.__getitem__)
    chart_indices = sorted({*range(0, intervals + 1, 4), governing, minimum_moment, peak_moment})
    return {
        "checks": [check("Največji absolutni pomik", abs(deflected), limit, "mm")],
        "details": (
            "Prizmatičen razpon med podporama, enakomerno porazdeljena obtežba in podana krajna momenta. "
            f"Pomik v sredini {display_value(midspan_loading + midspan_shrinkage, 'mm')}; pozitivno navzdol."
        ),
        "steps": steps,
        "span_profile": {
            "samples": [[i * dx / 1000, moments[i], *positions[i]] for i in chart_indices],
            "governing": [governing * dx / 1000, deflected],
            "limit": limit,
        },
    }


def stress_limits(v: dict):
    sigma_c, sigma_s = max(0, -v["sc"]), max(0, v["ss"])
    concrete_limit, steel_limit = v["kc"] * v["fck"], v["ks"] * v["fyk"]
    return [
        check("Največja tlačna napetost betona", sigma_c, concrete_limit, "MPa"),
        check("Največja natezna napetost jekla", sigma_s, steel_limit, "MPa"),
    ], "Kontrola ovojnice iz zunanje analize. Tlak betona vnesite z negativnim predznakom.", [
        step("Tlačna napetost ovojnice", "sigma_c = max(0, −sigma_c,min)", sigma_c, "MPa"),
        step("Mejna napetost betona", "sigma_c,mej = delež fck × fck", concrete_limit, "MPa"),
        step("Natezna napetost ovojnice", "sigma_s = max(0, sigma_s,max)", sigma_s, "MPa"),
        step("Mejna napetost armature", "sigma_s,mej = delež fyk × fyk", steel_limit, "MPa"),
    ]


SERVICE_CHECKS = (
    ConcreteCheck(
        TaskMeta("sls_rect", "MSU · Pravokotni prerez – napetosti in razpoke",
                 "Osna sila in enoosni upogib, z eno efektivno plastjo armature ob vsaki ploskvi. "
                 "Novi element uporabite za drugo kombinacijo ali druge mejne napetosti."),
        (*LOADS, *RECT_GEOMETRY, *RECT_BARS, Field("side_axis", "Bočni odmik osi skrajnih palic", "mm", 38, 5, 5000),
         *MODULI, *STRESS_LIMITS, *CRACK),
        stress_and_crack, SERVICE_BASIS,
        "EC2 7.2 in 7.3.4. Primeri iz MSU_Napetosti, MSU_Razpoke, Kontrola_razpok_napetosti, "
        "pravokotni_MSN+MSU(napetosti,razpoke,l_d), kontrola_napetosti_razpok_v2 in obeh paviljonskih preglednic. "
        "Račun napetosti in deformacij 2023 uporablja enak tip ravnotežja; tam je moment podan glede na natezno armaturo. "
        "Pri primeru MSU_Razpoke je v Excelu c = 30 mm. Po SIST EN 1992-1-1, 7.3.4, je za vzdolžno palico c = 40 mm.",
        (("MSU_Razpoke · AB prerez 300 × 600", {
            "M": 162.1, "N": 0, "b": 300, "h": 600, "a": 48, "n": 7, "diameter": 16,
            "nt": 0, "side_axis": 48, "fck": 35, "fct": 3.2, "ec": 34000, "es": 200000,
            "kt": 0.4, "wmax": 0.3,
        }),),
    ),
    ConcreteCheck(
        TaskMeta("sls_round", "MSU · Krožni prerez – napetosti in razpoke",
                 "Osna sila in enoosni upogib. Armatura je enakomerno razporejena po krogu, "
                 "z eno palico na osi upogiba pri zgornjem robu. Postopek poda tudi mejna momenta pri vneseni N."),
        (Field("N", LOADS[0].label, "kN", 855, -100000, 100000),
         Field("M", LOADS[1].label, "kNm", 1400, -100000, 100000),
         *ROUND_GEOMETRY, *MODULI, *STRESS_LIMITS, *CRACK),
        partial(stress_and_crack, circular=True), SERVICE_BASIS,
        "EC2 7.2 in 7.3.4. MSU_krožni prerez in Krožni prerez_MSU+MSUinterakcijski, list nap.in def.stanje. "
        "Mejna momenta pri dani N sta prerez interakcijskega diagrama. Linearni zakon tlačenega betona "
        "lahko da drugačen rezultat kot nelinearni lamelni račun.",
    ),
    ConcreteCheck(
        TaskMeta("sls_slenderness", "MSU · Poves po vitkosti l/d",
                 "Posredna kontrola. K izberite glede na statični sistem. "
                 "Za občutljive predelne stene uporabite l_mejni 7 m oziroma 8,5 m pri ravnih ploščah. "
                 "Če popravek ne velja, polje pustite prazno."),
        (Field("span", "l · efektivni razpon", "m", 8.8, 0.1, 100),
         Field("b", "b · širina prereza", "mm", 1000, 50, 10000), Field("d", "d · statična višina", "mm", 260, 25, 10000), FCK,
         Field("as_req", "As,req · potrebna natezna armatura", "mm²", 800, 1, 100000),
         Field("as_top_req", "As',req · potrebna tlačna armatura", "mm²", 0, 0, 100000),
         Field("K", "K · faktor statičnega sistema", "", 1.2, 0.1, 2),
         Field("span_cap", "l_mejni · prag za občutljive predelne stene", "m", 7, 0.1, 100, optional=True),
         Field("sigma", "sigma_s · natezna napetost jekla v MSU", "MPa", 310, 10, 600),
         Field("shape_factor", "Faktor oblike prereza (1 za pravokotnega)", "", 1, 0.8, 1)),
        slenderness, SERVICE_BASIS,
        "EC2 7.4.2 in tabela 7.4N. MSU - kontrola povesov (H33:H34), Kontrola_povesov (G33:G34) in lista MSU-omejitev povesov (l_d).",
    ),
    ConcreteCheck(
        TaskMeta("sls_deflection", "MSU · Račun povesov in pomikov",
                 "Pravokotni AB prerez s konstantno geometrijo in armaturo. "
                 "Krajna momenta podajte iz statične analize. Pozitiven moment pomeni nateg spodaj."),
        (Field("span", "l · razpon med podporama", "m", 6.4, 0.1, 100),
         Field("q", "q · enakomerno porazdeljena obtežba", "kN/m", 32.06, -10000, 10000),
         Field("MA", "MA · moment na levi podpori", "kNm", 0, -100000, 100000),
         Field("MB", "MB · moment na desni podpori", "kNm", 0, -100000, 100000),
         *RECT_GEOMETRY, *RECT_BARS, *MODULI,
         Field("creep", "phi · količnik lezenja", "", 2.1, 0, 10),
         Field("shrinkage", "epsilon_cs · velikost deformacije krčenja", "‰", 0.429, 0, 3),
         Field("beta", "beta · 0,5 trajna ali 1 kratkotrajna", "", 0.5, 0.5, 1),
         Field("limit_divisor", "Delitelj razpona za mejni pomik", "", 300, 50, 2000)),
        deflection, SERVICE_BASIS,
        "EC2 7.4.3. MSU_Povesi, MSU_Račun pomikov 2023 in MSU-račun povesov v paviljonski preglednici. "
        "Količnik lezenja in deformacija krčenja sta projektna vnosa. "
        "Primer MSU_Povesi uporablja geometrijo in obtežbo preglednice. Pri primerjavi H43 in L43 "
        "upoštevajte, da preglednica interpolira pomik s faktorjem iz F21 pri momentu iz F23, "
        "BetonCheck pa interpolira in integrira ukrivljenost po celotnem razponu.",
        examples=(("Excel · MSU_Povesi", MSU_POVESI_INPUTS),),
    ),
    ConcreteCheck(
        TaskMeta("sls_stress_limits", "MSU · Mejne napetosti iz analize",
                 "Vnesite skrajni napetosti iz ovojnice izbrane kombinacije. "
                 "Beton v tlaku ima negativen predznak, natezna napetost armature pa pozitiven."),
        (Field("sc", "Najmanjša napetost betona (− tlak)", "MPa", -14.22, -1000, 1000),
         Field("ss", "Največja napetost jekla (+ nateg)", "MPa", 25.5, -2000, 2000),
         FCK, FYK, Field("kc", "Delež fck za mejno tlačno napetost", "", 0.6, 0.1, 1),
         Field("ks", "Delež fyk za mejno natezno napetost", "", 0.8, 0.1, 1)),
        stress_limits, SERVICE_BASIS,
        "EC2 7.2. Kontrola_napetosti_v_prerezu, Prerez1, celice E33:E34 in E86:E87.",
    ),
)

