from math import hypot, sqrt

from .base import TaskMeta
from .concrete_checks import MATERIAL, STEEL, ConcreteCheck, Field, check, concrete_strength, display_value, step
from .detailing_checks import EC2_SI
from .service_checks import bar_area


UNITS = ("kN", "kNm", "MPa", "kN/m", "kN/m²")


def action_combinations(v):
    unit = UNITS[int(v["unit"]) - 1]
    variable = [(v[f"Q{i}"], v[f"p0_{i}"], v[f"p1_{i}"], v[f"p2_{i}"]) for i in range(1, 4)]
    if any(not 0 <= psi2 <= psi1 <= psi0 <= 1 for _, psi0, psi1, psi2 in variable):
        raise ValueError("Za vsak vpliv mora veljati 0 ≤ psi2 ≤ psi1 ≤ psi0 ≤ 1.")
    if v["g_sup"] < v["g_inf"]:
        raise ValueError("γG,sup mora biti večji ali enak γG,inf.")

    permanent = (v["G1"], v["G2"])
    steps = []
    summaries = []
    for direction, title in ((1, "največ"), (-1, "najmanj")):
        upper = sum(g * (v["g_sup"] if direction * g > 0 else v["g_inf"]) for g in permanent)
        reduced = sum(g * (max(v["g_inf"], v["xi"] * v["g_sup"])
                           if direction * g > 0 else v["g_inf"]) for g in permanent)
        characteristic_g = sum(permanent)
        active = [index for index, (q, *_) in enumerate(variable) if direction * q > 0]
        all_psi = sum(variable[i][0] * variable[i][1] for i in active)
        qp = sum(variable[i][0] * variable[i][3] for i in active)
        uls, frequent, char = [], [], []
        for i in active:
            q, _, psi1, _ = variable[i]
            others = [variable[j] for j in active if j != i]
            accomp0 = sum(item[0] * item[1] for item in others)
            accomp2 = sum(item[0] * item[3] for item in others)
            uls.append((q + accomp0, i))
            char.append((characteristic_g + q + accomp0, i))
            frequent.append((characteristic_g + q * psi1 + accomp2, i))
        if not active:
            uls, char, frequent = [(0.0, -1)], [(characteristic_g, -1)], [(characteristic_g, -1)]
        pick = lambda rows: max(rows, key=lambda pair: direction * pair[0])
        uls_q, leading = pick(uls)
        if int(v["method"]) == 1:
            msn = upper + v["g_q"] * uls_q
            rule = "6.10"
        else:
            case_a = upper + v["g_q"] * all_psi
            case_b = reduced + v["g_q"] * uls_q if active else upper
            msn, rule = max([(case_a, "6.10a"), (case_b, "6.10b")], key=lambda result: direction * result[0])
            steps.extend([
                step(f"MSN 6.10a · {title}", "Vsota γG × Gk + γQ × psi0 × Qk za vse neugodne spremenljive vplive", case_a, unit),
                step(f"MSN 6.10b · {title}", "Vsota max(ξγG,sup; γG,inf) × Gk, neugodni + γG,inf × Gk, ugodni + γQ × (Qk,vodilni + Σpsi0 × Qk,i)", case_b, unit),
            ])
        ch_value, ch_index = pick(char)
        fr_value, fr_index = pick(frequent)

        def leading_text(index):
            return f"Q{index + 1}" if index >= 0 else "brez vodilnega Q"

        steps.extend([
            step(f"Merodajna osnovna kombinacija MSN · {title}",
                 f"{rule}, {leading_text(leading) if rule != '6.10a' else 'vsi neugodni Q z redukcijo psi0'}", msn, unit),
            step(f"Karakteristična MSU · {title}",
                 f"ΣGk + Qk,vodilni + Σpsi0 × Qk,i; {leading_text(ch_index)}", ch_value, unit),
            step(f"Pogosta MSU · {title}",
                 f"ΣGk + psi1 × Qk,vodilni + Σpsi2 × Qk,i; {leading_text(fr_index)}", fr_value, unit),
            step(f"Navidezno stalna MSU · {title}", "ΣGk + Σpsi2 × Qk,i", characteristic_g + qp, unit),
        ])
        summaries.append(msn)
    return {
        "checks": [],
        "details": f"Ovojnica MSN od {display_value(summaries[1], unit)} do {display_value(summaries[0], unit)}. "
                   "Postopek vsebuje tudi vse tri ovojnice MSU. Uporabite predznake iz istega prereza in smeri vpliva.",
        "steps": steps,
    }


def slab_no_shear(v):
    b, h = v["b"], v["h"]
    fck, fcd = v["fck"], concrete_strength(v)
    checks, steps = [], []
    for suffix in ("x", "y"):
        d, area, normal, force = (v[f"{key}_{suffix}"] for key in ("d", "as", "N", "V"))
        if d >= h:
            raise ValueError(f"Statična višina v smeri {suffix} mora biti manjša od debeline prereza.")
        rho = min(0.02, area / (b * d))
        sigma = min(normal * 1000 / (b * h), 0.2 * fcd)
        k = min(1 + sqrt(200 / d), 2)
        vmin = 0.035 * k**1.5 * sqrt(fck)
        shear_stress = max(0.18 / v["gamma_c"] * k * (100 * rho * fck)**(1 / 3), vmin) + 0.15 * sigma
        resistance = shear_stress * b * d / 1000
        checks.append(check(f"Pas {suffix} · VEd / VRd,c", abs(force), resistance, "kN"))
        steps.extend([
            step(f"Delež vzdolžne armature · {suffix}", "rho_l = min(Asl/(b × d); 0,02)", rho),
            step(f"Najnižja strižna trdnost · {suffix}", "vmin = 0,035 × k^1,5 × sqrt(fck), k = min(1 + sqrt(200/d); 2)", vmin, "MPa"),
            step(f"Upoštevana tlačna napetost · {suffix}", "sigma_cp = min(NEd/(b × h); 0,2 × fcd)", sigma, "MPa"),
            step(f"Nosilnost brez stremen · {suffix}", "VRd,c = (max(CRd,c × k × (100rho_l fck)^1/3; vmin) + 0,15sigma_cp) × b × d", resistance, "kN"),
        ])
    return checks, (
        "Dve ločeni kontroli pasov. Vnesite projektno prečno silo vsakega pasu in pripadajočo tlačno osno silo. "
        "Poleg striga preverite preboj, kjer je potreben."
    ), steps


def minimum_strip_steel(v):
    b, h, d = (v[key] for key in ("b", "h", "d"))
    if d >= h:
        raise ValueError("Statična višina d mora biti manjša od višine prereza h.")
    as_main = bar_area(v["phi_main"]) * b / v["s_main"]
    as_cross = bar_area(v["phi_cross"]) * b / v["s_cross"]
    minimum_ec2 = max(0.26 * v["fctm"] / v["fyk"], 0.0013) * b * d
    supplemental = v["rho_extra"] / 100 * b * d
    cross_min = v["cross_pct"] / 100 * as_main
    demand = max(minimum_ec2, supplemental)
    return [
        check("Glavna armatura", demand, as_main, "mm²"),
        check("Razdelilna armatura", cross_min, as_cross, "mm²"),
    ], "Kontrola minimuma na izbrani širini in strani plošče ali temelja. Zahtevana armatura iz MSN in podrobna pravila se preverijo ločeno.", [
        step("Minimum po EC2", "As,min = max(0,26 fctm/fyk; 0,0013) × b × d", minimum_ec2, "mm²"),
        step("Dodatna projektna zahteva", "As,dodatna = rho_dodatni × b × d", supplemental, "mm²"),
        step("Zahtevana glavna armatura", "As,zahtevani = max(As,min; As,dodatna)", demand, "mm²"),
        step("Glavna armatura iz razmika in premera", "As,dej = π × φ²/4 × b/s", as_main, "mm²"),
        step("Zahtevana razdelilna armatura", "As,razd,min = vneseni delež × As,glavna,dej", cross_min, "mm²"),
    ]


PROJECT_CHECKS = (
    ConcreteCheck(
        TaskMeta("ec0_combinations", "EN 1990 · Ovojnice kombinacij MSN in MSU",
                 "Skalarni linearno seštevni učinek v enem prerezu in smeri. Vplive iz istega vira združite pred vnosom. "
                 "Spremenljivi vplivi so neodvisni in se lahko izpustijo, kadar so ugodni."),
        (
            Field("unit", "Enota učinka", "", 1, 1, len(UNITS), choices=UNITS),
            Field("method", "Izbira izraza za osnovno kombinacijo MSN", "", 1, 1, 2, choices=("6.10", "Ovojnica 6.10a in 6.10b")),
            Field("G1", "G1 · stalni učinek prvega vira", "", 100, -1e8, 1e8),
            Field("G2", "G2 · stalni učinek drugega vira", "", 0, -1e8, 1e8),
            *(field for i, default in enumerate((40, 20, 0), 1) for field in (
                Field(f"Q{i}", f"Q{i} · spremenljivi učinek", "", default, -1e8, 1e8),
                Field(f"p0_{i}", f"psi0 za Q{i}", "", 0.7, 0, 1),
                Field(f"p1_{i}", f"psi1 za Q{i}", "", 0.5, 0, 1),
                Field(f"p2_{i}", f"psi2 za Q{i}", "", 0.3, 0, 1),
            )),
            Field("g_sup", "γG,sup · neugodni stalni vpliv", "", 1.35, 1, 3),
            Field("g_inf", "γG,inf · ugodni stalni vpliv", "", 1, 0, 2),
            Field("g_q", "γQ · neugodni spremenljivi vpliv", "", 1.5, 1, 3),
            Field("xi", "ξ · faktor neugodne stalne obtežbe za 6.10b", "", 0.85, 0.5, 1),
        ),
        action_combinations, "SIST EN 1990:2004, stalna ali začasna projektna stanja STR. Uporabnik določi faktorje in izraz za projekt.",
        "EN 1990 6.4.3.2, 6.5.3 in dodatek A1. Obtezbe_varnostni_faktorji, 1, L5:L8 in H12:J16. "
        "Vrednosti psi v tabeli projekta se vnašajo za dejansko kategorijo vpliva.",
    ),
    ConcreteCheck(
        TaskMeta("ec2_strip_shear", "MSN · Strig plošče ali stene brez stremen",
                 "Dva ločena pasova z vneseno projektno prečno silo in pripadajočo tlačno osno silo. "
                 "Vsota vnosov ni avtomatska interakcija obeh smeri."),
        (
            Field("b", "b · širina kontroliranega pasu", "mm", 1000, 50, 10000),
            Field("h", "h · debelina prereza", "mm", 400, 50, 10000),
            *(field for suffix, normal, force in (("x", 787, 215), ("y", 120, hypot(318, 10))) for field in (
                Field(f"d_{suffix}", f"d · statična višina v smeri {suffix}", "mm", 350, 25, 10000),
                Field(f"as_{suffix}", f"Asl · zasidrana armatura pasu {suffix}", "mm²", 2010, 0, 1e5),
                Field(f"V_{suffix}", f"VEd · strig pasu {suffix}", "kN", force, -1e5, 1e5),
                Field(f"N_{suffix}", f"NEd · pripadajoči tlak v pasu {suffix}", "kN", normal, 0, 1e5),
            )), *MATERIAL,
        ),
        slab_no_shear, EC2_SI, "EC2 6.2.2. Strig_stene_plosce, TEMELJNA PLOŠČA, B45:B47 in E45:E47.",
        examples=(("Excel · strig temeljne plošče v obeh smereh", {}),),
    ),
    ConcreteCheck(
        TaskMeta("ec2_strip_steel_min", "Detajliranje · Najmanjša armatura plošče ali temelja",
                 "Račun glavne in razdelilne armature iz premera in razmika. Dodatni delež vnesite le, ko ga določa projekt."),
        (
            Field("b", "b · širina kontroliranega pasu", "mm", 600, 50, 10000),
            Field("h", "h · debelina", "mm", 400, 50, 10000),
            Field("d", "d · statična višina", "mm", 350, 25, 10000),
            Field("phi_main", "Premer glavne palice", "mm", 10, 4, 50),
            Field("s_main", "Razmik glavne armature", "mm", 100, 25, 1000),
            Field("phi_cross", "Premer razdelilne palice", "mm", 8, 4, 50),
            Field("s_cross", "Razmik razdelilne armature", "mm", 200, 25, 1000),
            Field("fctm", "fctm · srednja natezna trdnost betona", "MPa", 2.9, 0.5, 4.1),
            STEEL[0],
            Field("rho_extra", "Dodatni projektni delež glavne armature", "%", 0, 0, 4),
            Field("cross_pct", "Zahtevani delež razdelilne armature", "%", 20, 0, 100),
        ),
        minimum_strip_steel, EC2_SI, "EC2 9.2.1.1 in 9.3.1.1. Določitev minimalne armature, G12 in E37. "
        "Temelji_Amin, Sheet1, D9:D10 in D23:D24. Dodatni delež je vnos, ki ga potrdi projektant.",
        examples=(("Excel · temeljni pas, 0,20 % dodatno", {
            "b": 1000, "h": 500, "d": 450, "rho_extra": 0.2, "phi_main": 12, "s_main": 125,
        }),),
    ),
)

