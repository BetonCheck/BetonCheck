from dataclasses import replace
from math import hypot, pi, sqrt

from .base import TaskMeta
from .concrete_checks import PUNCHING, STEEL, ConcreteCheck, Field, check, concrete_strength, punching, step
from .detailing_checks import EC2_SI
from .service_checks import bar_area


def reinforced_punching(values):
    if values["max_factor"] not in (0.4, 0.5):
        raise ValueError("Izberite faktor 0,4 ali 0,5 po izdaji standarda, uporabljeni za projekt.")
    d = (values["dx"] + values["dy"]) / 2
    ex = values["My"] * 1000 / values["VEd"]
    ey = values["Mx"] * 1000 / values["VEd"]
    bx = values["cx"] + 4 * d
    by = values["cy"] + 4 * d
    beta_calc = 1 + 1.8 * hypot(ex / by, ey / bx)
    beta = max(beta_calc, values["beta_min"])
    base, _, steps = punching({**values, "beta": beta})
    u0 = 2 * (values["cx"] + values["cy"])
    u1 = u0 + 4 * pi * d
    v_ed, vrd_c = base[1]["demand"], base[1]["limit"]
    vrd_max = values["max_factor"] * 0.6 * (1 - values["fck"] / 250) * concrete_strength(values)
    checks = [check("Preboj ob stebru vEd,0 / vRd,max", base[0]["demand"], vrd_max, "MPa")]
    steps = [item for item in steps if item["label"] != "Mejna napetost ob stebru"]
    steps.extend([
        step("Faktor ekscentričnosti", "beta = max(beta_min; 1 + 1,8 × sqrt((ex/by)² + (ey/bx)²)), enačba 6.43", beta),
        step("Mejna napetost ob stebru", "vRd,max = izbrani faktor × 0,6 × (1 − fck/250) × fcd", vrd_max, "MPa"),
    ])
    if v_ed <= vrd_c:
        checks.append(base[1])
        return checks, "Pri u1 je nosilnost betona zadostna za vneseno kombinacijo.", steps

    fywd = min(250 + 0.25 * d, values["fyk"] / values["gamma_s"])
    uniform_spacing = values["sr"]
    diameter = values["phi"]
    area_leg = bar_area(diameter)
    count = int(values["legs"])
    rings = int(values["rings"])
    if count != values["legs"] or rings != values["rings"]:
        raise ValueError("Število krakov in število obsegov morata biti celi števili.")
    area = count * area_leg
    steel_contribution = 1.5 * (d / uniform_spacing) * area * fywd / (u1 * d)
    required = (v_ed - 0.75 * vrd_c) * u1 * uniform_spacing / (1.5 * fywd)
    uout = beta * values["VEd"] * 1000 / (d * vrd_c)
    distance_out = (uout - u0) / (2 * pi)
    if values["edge_gap"] <= distance_out or (values["opening_gap"] is not None and values["opening_gap"] <= distance_out):
        raise ValueError("Izračunani obseg uout seka rob ali odprtino. Uporabite model z zmanjšanim obsegom.")
    last = values["first"] + (rings - 1) * uniform_spacing
    last_required = max(0, distance_out - values["k_out"] * d)
    st = max(values["st_in"], values["st_out"] if last > 2 * d else 0)
    min_leg = 0.08 * sqrt(values["fck"]) * uniform_spacing * st / (1.5 * values["fyk"])
    if values["first"] <= 2 * d:
        last_in = min(rings - 1, int((2 * d - values["first"]) / uniform_spacing))
        average_in = (u0 + 2 * pi * (values["first"] + last_in * uniform_spacing)) / count
    else:
        average_in = 0
    checks.extend([
        check("Preboj pri u1 z armaturo", v_ed, 0.75 * vrd_c + steel_contribution, "MPa"),
        check("Najmanjši prerez posameznega kraka", min_leg, area_leg, "mm²"),
        check("Radialni razmik obsegov", uniform_spacing, 0.75 * d, "mm"),
        check("Prva vrsta od roba podpore", values["first"], 0.5 * d, "mm"),
        check("Tangencialni razmik znotraj u1", max(average_in, values["st_in"]), 1.5 * d, "mm"),
        check("Skladnost vnesenega razmika in števila krakov znotraj u1", average_in, values["st_in"], "mm"),
        check("Doseg zadnje vrste", last_required, last, "mm"),
        check("Zadnja vrsta je znotraj uout", last, distance_out, "mm"),
    ])
    if last > 2 * d:
        average_out = (u0 + 2 * pi * last) / count
        checks.extend([
            check("Tangencialni razmik zunaj u1", max(average_out, values["st_out"]), 2 * d, "mm"),
            check("Skladnost vnesenega razmika in števila krakov zunaj u1", average_out, values["st_out"], "mm"),
        ])
    steps.extend([
        step("Učinkovita projektna napetost jekla", "fywd,ef = min(fywd; 250 + 0,25 × d)", fywd, "MPa"),
        step("Zahtevana armatura na obseg", "Asw,req = (vEd,1 − 0,75 × vRd,c) × u1 × sr / (1,5 × fywd,ef)", required, "mm²"),
        step("Dejanska armatura na obseg", "Asw = število krakov × π × φ² / 4", area, "mm²"),
        step("Nosilnost na u1 z armaturo", "vRd,cs = 0,75vRd,c + 1,5 × (d/sr) × Asw × fywd,ef / (u1 × d)", 0.75 * vrd_c + steel_contribution, "MPa"),
        step("Zunanji obseg brez zahtevane armature", "uout = beta × VEd / (d × vRd,c)", uout, "mm"),
        step("Oddaljenost zunanjega obsega od roba stebra", "r_out = (uout − u0)/(2π)", distance_out, "mm"),
        step("Izračunana oddaljenost zadnje vrste", "r_zadnja = r_prva + (število vrst − 1) × sr", last, "mm"),
    ])
    return checks, (
        "Polni obsegi notranjega stebra, navpični kraki z enakim številom na vsakem obsegu. "
        "Vnesite največje dejanske tangencialne razmike iz detajla ter posebej preverite sidranje in pogoje izbranega sistema."
    ), steps


PUNCHING_REINFORCEMENT = ConcreteCheck(
    TaskMeta("ec2_punching_links", "MSN · Ekscentrični preboj in prebojna armatura",
             "Notranji pravokotni steber brez bližnjih robov, odprtin ali membranskih sil. "
             "Uporabljen je poenostavljeni faktor β za prenos momentov okoli obeh osi."),
    (
        *(replace(field, default={"h": 250, "dx": 213, "dy": 199, "rho_x": 0.3286385, "rho_y": 0.3768844}.get(field.key, field.default))
          for field in PUNCHING.fields if field.key not in ("beta", "VEd")),
        Field("VEd", "VEd · projektna prebojna sila", "kN", 638.5, 0.01, 1e6),
        Field("Mx", "Mx · moment okoli osi x", "kNm", 13.5, -1e5, 1e5),
        Field("My", "My · moment okoli osi y", "kNm", 9.4, -1e5, 1e5),
        Field("beta_min", "β · morebitna projektna spodnja meja", "", 1, 1, 10),
        Field("max_factor", "Faktor pred νfcd ob stebru (0,4 ali 0,5 po projektu)", "", 0.4, 0.4, 0.5),
        Field("k_out", "k · največji odmik zadnje vrste od uout", "", 1.5, 0.5, 2),
        Field("sr", "Radialni razmik obsegov", "mm", 103, 1, 1000),
        Field("first", "Oddaljenost prvega obsega od roba stebra", "mm", 85, 1, 1000),
        Field("rings", "Število obsegov", "", 4, 2, 50),
        Field("legs", "Krakov ali navpičnih sider na obseg", "", 14, 4, 1000),
        Field("phi", "Premer navpičnega kraka", "mm", 10, 4, 40),
        Field("st_in", "Največji dejanski tangencialni razmik znotraj u1", "mm", 300, 1, 2000),
        Field("st_out", "Največji dejanski tangencialni razmik zunaj u1", "mm", 400, 1, 2000),
        *STEEL,
    ),
    reinforced_punching, EC2_SI,
    "EC2 6.4.3–6.4.5 in 9.4.3. preboj_pravokotni steber, C28 in C58:I62. "
    "Besedilo iz knjižnice in Excel uporabljata 0,5 pri stebru; privzeta vrednost 0,4 sledi popravku EN 1992-1-1:2004/AC:2010.",
    examples=(("Excel · notranji ekscentrični steber", {"max_factor": 0.5}),),
)

