from math import ceil, cos, radians, sin, sqrt

from .base import TaskMeta
from .concrete_checks import MATERIAL, STEEL, ConcreteCheck, Field, check, concrete_strength, step
from .service_checks import bar_area


EC2_SI = "SIST EN 1992-1-1:2005 in A101:2006 (slovenski nacionalni dodatek, prva generacija)."
EXPOSURES = ("X0", "XC1", "XC2/XC3", "XC4", "XD1/XS1", "XD2/XS2", "XD3/XS3")
DURABILITY = (
    (10, 10, 10, 15, 20, 25, 30),
    (10, 10, 15, 20, 25, 30, 35),
    (10, 10, 20, 25, 30, 35, 40),
    (10, 15, 25, 30, 35, 40, 45),
    (15, 20, 30, 35, 40, 45, 50),
    (20, 25, 35, 40, 45, 50, 55),
)


def cover(values):
    exposure = int(values["exposure"])
    structure = int(values["class"])
    bond = values["phi"] + (5 if values["dg"] > 32 else 0)
    durability = DURABILITY[structure - 1][exposure - 1]
    min_cover = max(bond, durability, 10)
    cnom = max(min_cover + values["dc"], values["surface_min"])
    round_step = 5 * ceil(cnom / 5)
    return [check("Zahtevani nazivni krovni sloj", cnom, values["chosen"], "mm")], (
        f"Razred konstrukcije S{structure}, izpostavljenost {EXPOSURES[exposure - 1]}. "
        "Vnesite končni razred konstrukcije po prilagoditvah in dodatni minimum zaradi pogojev izvedbe, če je potreben."
    ), [
        step("Minimum glede na sprijemnost", "cmin,b = φ za posamezno palico; + 5 mm pri dg > 32 mm", bond, "mm"),
        step("Minimum glede na trajnost", f"cmin,dur = preglednica 4.4N, S{structure}, {EXPOSURES[exposure - 1]}", durability, "mm"),
        step("Najmanjši krovni sloj", "cmin = max(cmin,b; cmin,dur; 10 mm), brez posebnih trajnostnih dodatkov ali zmanjšanj", min_cover, "mm"),
        step("Nazivni krovni sloj", "cnom = max(cmin + Δcdev; dodatni izvedbeni minimum)", cnom, "mm"),
        step("Zaokrožena izbira", "cnom,5 = 5 × ceil(cnom / 5)", round_step, "mm"),
    ]


def anchorage(values):
    phi, sigma, gamma_c = (values[key] for key in ("phi", "sigma", "gamma_c"))
    if sigma > values["fyk"] / values["gamma_s"]:
        raise ValueError("Projektna napetost v palici presega fyd. Preverite armaturo in uporabljeno kombinacijo.")
    fctd = 0.7 * values["fctm"] / gamma_c
    eta1 = (1, 0.7)[int(values["bond"]) - 1]
    eta2 = 1 if phi <= 32 else (132 - phi) / 100
    fbd = 2.25 * eta1 * eta2 * fctd
    lb = phi * sigma / (4 * fbd)
    mode = int(values["mode"])
    if mode == 3:
        alpha6 = min(1.5, max(1.0, sqrt(values["lap_pct"] / 25)))
        lower = max(0.3 * alpha6 * lb, 15 * phi, 200)
        length = max(alpha6 * lb, lower)
        label = "Dolžina preklopa l0"
        formula = "l0 = max(alpha6 × lb,rqd; 0,3 × alpha6 × lb,rqd; 15φ; 200 mm)"
    else:
        alpha6 = 1
        lower = max((0.3 if mode == 1 else 0.6) * lb, 10 * phi, 100)
        length = max(lb, lower)
        label = "Projektna sidrna dolžina lbd"
        formula = "lbd = max(lb,rqd; lb,min), faktorji alpha1–alpha5 = 1"
    return [check(label, length, values["available"], "mm")], (
        "Ravne rebraste palice v običajnem betonu. Izračun dolžine uporablja alpha1–alpha5 = 1. "
        "Pri preklopih posebej preverite razporeditev, prečno armaturo in razdalje med palicami."
    ), [
        step("Projektna natezna trdnost betona", "fctd = 0,7 × fctm / gamma_c", fctd, "MPa"),
        step("Koeficient pogoja sprijemnosti", "eta1 = 1,0 pri dobrih pogojih; sicer 0,7", eta1),
        step("Koeficient premera", "eta2 = 1 za φ ≤ 32 mm; sicer (132 − φ)/100", eta2),
        step("Mejna sprijemna napetost", "fbd = 2,25 × eta1 × eta2 × fctd", fbd, "MPa"),
        step("Osnovna sidrna dolžina", "lb,rqd = φ × sigma_sd / (4 × fbd)", lb, "mm"),
        step("Faktor deleža sočasno preklopljene armature", "alpha6 = omeji(sqrt(delež % / 25), 1; 1,5), pri sidranju 1", alpha6),
        step("Predpisani minimum", "Upoštevana spodnja meja iz 8.4.4 oziroma 8.7.3", lower, "mm"),
        step(label, formula, length, "mm"),
    ]


def wall_rebar(values):
    t = values["t"]
    if values["length"] < 4 * t:
        raise ValueError("Kontrola po 9.6 velja za steno z razmerjem dolžine proti debelini najmanj 4.")
    ac = 1000 * t
    one_v = bar_area(values["vphi"]) * 1000 / values["vs"]
    one_h = bar_area(values["hphi"]) * 1000 / values["hs"]
    v_total, h_total = 2 * one_v, 2 * one_h
    h_min = max(0.25 * v_total, 0.001 * ac)
    checks = [
        check("Najmanjša navpična armatura", 0.002 * ac, v_total, "mm²/m"),
        check("Največja navpična armatura izven preklopov", v_total, 0.04 * ac, "mm²/m"),
        check("Najmanjša vodoravna armatura", h_min, h_total, "mm²/m"),
        check("Največji razmik navpičnih palic", values["vs"], min(3 * t, 400), "mm"),
        check("Največji razmik vodoravnih palic", values["hs"], 400, "mm"),
    ]
    extra = (
        "Navpična armatura presega 2 % Ac; uporabljajo se tudi pravila za stremena stebrov po 9.5.3."
        if v_total > 0.02 * ac else
        "Kjer je zahtevana prečna povezovalna armatura, preverite 9.6.4 in pogoje za opustitev pri varjenih mrežah."
    )
    return checks, "Simetrična armatura na obeh površinah stene. " + extra, [
        step("Ploščina betona na meter stene", "Ac = 1000 mm × t", ac, "mm²/m"),
        step("Navpična armatura na eni strani", "As,v,1 = π × φv² × 1000 / (4 × sv)", one_v, "mm²/m"),
        step("Navpična armatura na obeh straneh", "As,v = 2 × As,v,1", v_total, "mm²/m"),
        step("Vodoravna armatura na eni strani", "As,h,1 = π × φh² × 1000 / (4 × sh)", one_h, "mm²/m"),
        step("Zahtevana vodoravna armatura", "As,h,min = max(0,25 As,v; 0,001 Ac)", h_min, "mm²/m"),
        step("Delež navpične armature", "100 × As,v / Ac", 100 * v_total / ac, "%"),
    ]


def local_bearing(values):
    area0, area1, n = (values[key] for key in ("ac0", "ac1", "force"))
    if area1 < area0:
        raise ValueError("Projektna ploskev raznosa Ac1 ne sme biti manjša od obtežene ploskve Ac0.")
    if values["a"] > values["h"]:
        raise ValueError("Model z neomejeno razširitvijo po sliki 6.25b zahteva a ≤ h.")
    fcd = concrete_strength(values)
    fyd = values["fyk"] / values["gamma_s"]
    bearing = area0 * fcd * min(sqrt(area1 / area0), 3) / 1000
    tie = 0.25 * (1 - 0.7 * values["a"] / values["h"]) * n
    tie_strength = values["as_tie"] * fyd / 1000
    return [
        check("Lokalni tlak FEd / FRdu", n, bearing, "kN"),
        check("Prečna natezna vez T / TRd", tie, tie_strength, "kN"),
    ], (
        "Enakomerno razporejena koncentrična sila. Ac1 mora biti podobne oblike kot Ac0, z istim težiščem "
        "in zadostno globino raznosa. Ena natezna vez velja za obravnavano smer raznosa brez omejitve."
    ), [
        step("Faktor povečanja zaradi raznosa", "k = min(sqrt(Ac1/Ac0); 3)", min(sqrt(area1 / area0), 3)),
        step("Lokalna tlačna odpornost", "FRdu = Ac0 × fcd × k (6.63)", bearing, "kN"),
        step("Prečna natezna sila", "T = 0,25 × (1 − 0,7 × a/h) × FEd (6.59)", tie, "kN"),
        step("Učinkovita širina tlačnega območja", "beff = h + 0,65 × a, pri H = 2h", values["h"] + 0.65 * values["a"], "mm"),
        step("Zahtevana armatura natezne vezi", "As,req = T / fyd", tie * 1000 / fyd, "mm²"),
        step("Nosilnost zasidrane natezne vezi", "TRd = As,dej × fyd", tie_strength, "kN"),
    ]


DETAILING_CHECKS = (
    ConcreteCheck(
        TaskMeta("ec2_cover", "Detajliranje · Krovni sloj betona",
                 "Posamezna običajna armaturna palica. Izberite končni razred konstrukcije in razred izpostavljenosti, ki določa trajnostni minimum."),
        (Field("class", "Razred konstrukcije", "", 5, 1, 6, choices=tuple(f"S{i}" for i in range(1, 7))),
         Field("exposure", "Razred izpostavljenosti", "", 7, 1, 7, choices=EXPOSURES),
         Field("phi", "Premer najbližje palice (tudi streme)", "mm", 20, 4, 50),
         Field("dg", "Največje zrno agregata", "mm", 16, 4, 64),
         Field("dc", "Δcdev · dodatek za odstopanje", "mm", 10, 0, 100),
         Field("surface_min", "Dodatni minimum zaradi izvedbe ali površine", "mm", 0, 0, 250),
         Field("chosen", "Izbrani nazivni krovni sloj", "mm", 60, 1, 300)),
        cover, EC2_SI, "EC2 4.4.1.2–4.4.1.3, preglednica 4.4N. Določitev krovnega sloja, F23:F27 in D28; Krovni_sloj, B18:B30.",
        examples=(("Excel · XD3, S5", {}), ("Excel · XC3, S3", {"class": 3, "exposure": 3, "phi": 16, "chosen": 30})),
    ),
    ConcreteCheck(
        TaskMeta("ec2_anchorage", "Detajliranje · Sidranje in preklopi",
                 "Potrebna dolžina ravne rebraste palice. Projektno napetost določite v obravnavanem prerezu."),
        (Field("mode", "Vrsta kontrole", "", 1, 1, 3, choices=("Sidranje v nategu", "Sidranje v tlaku", "Preklop")),
         Field("bond", "Pogoji sprijemnosti", "", 1, 1, 2, choices=("Dobri", "Drugi")),
         Field("phi", "Premer palice", "mm", 16, 6, 50),
         Field("sigma", "σsd · absolutna projektna napetost palice", "MPa", 430, 0, 600),
         Field("fctm", "fctm · srednja natezna trdnost betona", "MPa", 2.9, 0.5, 4.1),
         MATERIAL[1], *STEEL,
         Field("lap_pct", "Delež palic znotraj območja preklopa", "%", 50, 1, 100),
         Field("available", "Razpoložljiva dolžina", "mm", 800, 1, 20000)),
        anchorage, EC2_SI, "EC2 3.1.6, 8.4 in 8.7.3. Računska primera sidranja v gradivu JRC89037, poglavje 4.",
    ),
    ConcreteCheck(
        TaskMeta("ec2_wall_detail", "Detajliranje · Najmanjša armatura stene",
                 "Pravokotna AB stena. Vnos armature in razmikov velja na vsaki od dveh ploskev. "
                 "Kontrola velja za območje izven preklopov in uporablja pravila 9.6."),
        (Field("t", "Debelina stene", "mm", 250, 100, 2000),
         Field("length", "Dolžina stene", "mm", 3000, 400, 50000),
         Field("vphi", "Premer navpične palice", "mm", 12, 6, 40),
         Field("vs", "Razmik navpičnih palic", "mm", 200, 20, 1000),
         Field("hphi", "Premer vodoravne palice", "mm", 10, 6, 40),
         Field("hs", "Razmik vodoravnih palic", "mm", 200, 20, 1000)),
        wall_rebar, EC2_SI, "EC2 9.6.2 in 9.6.3. Določitev minimalne armature, Sheet1, del za stene. Potresno detajliranje preverite po EC8.",
    ),
    ConcreteCheck(
        TaskMeta("ec2_local_bearing", "MSN · Lokalni tlak in natezna vez",
                 "Koncentrična obtežba, prosto razširjeno tlačno polje in ena smer natezne vezi. Vnesite projektno silo in geometrijsko preverjen raznos."),
        (Field("force", "FEd · projektna tlačna sila", "kN", 1012.5, 0, 1e5),
         Field("ac0", "Ac0 · obtežena površina", "mm²", 25132.74123, 100, 1e8),
         Field("ac1", "Ac1 · raznosna površina", "mm²", 301592.89474, 100, 1e8),
         Field("a", "a · dimenzija obtežene ploskve v smeri vezi", "mm", 240, 1, 20000),
         Field("h", "h · polovica višine nezveznega območja H", "mm", 400, 1, 20000),
         Field("as_tie", "As · zasidrana armatura vezi", "mm²", 2261.94671, 1, 1e6), *MATERIAL, *STEEL),
        local_bearing, EC2_SI, "EC2 6.5.3 in 6.7. MSN - lokalno obtežena območja, KONTROLA, C10:C31.",
        examples=(("Excel · lokalno obteženo območje", {}),),
    ),
)

