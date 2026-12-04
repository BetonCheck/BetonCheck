from math import acos, pi, sin

from betoncheck.core.circular_fibers import CircularFibers, FIBER_COUNT, strength_at_age

from .base import TaskMeta
from .concrete_checks import ConcreteCheck, Field, check, step
from .service_checks import CRACK, MODULI, ROUND_GEOMETRY, SERVICE_BASIS, STRESS_LIMITS, integer


def evaluate(values: dict) -> dict:
    diameter, offset, phi = (values[key] for key in ("D", "a", "diameter"))
    radius = diameter / 2
    count = integer(values["n"], "Število palic")
    bar_selection = integer(values["bar_selection"], "Izbira območja palic")
    stress_selection = integer(values["stress_selection"], "Izbira napetosti v palicah")
    if offset <= phi / 2 or offset >= radius or 2 * (radius - offset) * sin(pi / count) <= phi:
        raise ValueError("Palice morajo ležati znotraj prereza in se ne smejo prekrivati.")
    if values["kt"] not in (0.4, 0.6):
        raise ValueError("Za kt izberite 0,4 (dolgotrajno) ali 0,6 (kratkotrajno).")
    section = CircularFibers(
        diameter, offset, count, phi, values["fck"], values["ec"], values["es"],
        values["fyk"], values["peak"] / 1000,
    )
    if section.k <= 1:
        raise ValueError("Vneseni Ecm, fck in deformacija pri vrhu morajo dati k > 1.")
    fck_t, fct_t = strength_at_age(values["fck"], values["fct"], values["age"], values["cement"])
    if fck_t <= 0:
        raise ValueError("Izbrana starost in vrsta cementa ne dasta pozitivne trdnosti fck(t).")

    nc_limit, steel_limit = values["kc"] * fck_t, values["ks"] * section.fyk
    model = section.model()
    n, m = values["N"], values["M"]
    result = model.solve(n * 1000, m * 1e6)
    sign = 1 if result.curvature >= 0 else -1
    gradient = abs(result.curvature)
    ec_edge = result.middle + gradient * radius
    et_edge = result.middle - gradient * radius
    sigma_c = model.concrete_stress(ec_edge)
    x = max(0, min(diameter, ec_edge / gradient)) if gradient else (diameter if ec_edge > 0 else 0)
    ec_limit, envelope = model.interaction(nc_limit, steel_limit)
    residual = abs(result.normal / 1e3 - n) + abs(result.moment / 1e6 - m)
    if residual >= 0.075:
        raise ValueError("Račun ni dosegel toleranc ravnotežja referenčne preglednice.")

    steps = [
        step("Število lamel", "n_lamel = 100 enako visokih pasov, kot v listu lamele+arm", FIBER_COUNT),
        step("Višina lamele", "Δh = D / 100; b_i = 2 sqrt(R² − z_i²); A_i = b_i × Δh", diameter / FIBER_COUNT, "mm"),
        step("Prerez posamezne palice", "As,1 = π × φ² / 4; z_j = −(R − a) × cos(2πj / n)", section.bar_area, "mm²"),
        step("Povprečna tlačna trdnost pri 28 dneh", "fcm = fck + 8 MPa", section.fcm, "MPa"),
        step("Tlačna trdnost pri starosti t", "beta_cc = exp(s × (1 − sqrt(28/t))); pred 28 dnevi fck(t) = beta_cc × (fck + 8) − 8", fck_t, "MPa"),
        step("Učinkovita natezna trdnost", "fct,eff = beta_cc^p × fctm; p = 1 pred 28 dnevi, sicer 2/3", fct_t, "MPa"),
        step("Koeficient nelinearnega zakona", "k = 1,05 × Ecm × epsilon_c1 / fcm; eta = epsilon_c / epsilon_c1", section.k),
        step("Tlačna napetost betona na robu", "sigma_c = fcm × (k × eta − eta²) / (1 + (k − 2) × eta); natezni beton je izločen", sigma_c, "MPa"),
        step("Mejna tlačna napetost", "sigma_c,mej = delež fck × fck(t)", nc_limit, "MPa"),
        step("Mejna deformacija tlačnega roba", "epsilon_c,mej se določi iz sigma_c(epsilon_c,mej) = sigma_c,mej", ec_limit * 1000, "‰"),
        step("Mejna natezna deformacija jekla", "epsilon_s,mej = sigma_s,mej / Es", steel_limit / section.es * 1000, "‰"),
        step("Deformacija tlačnega roba", "epsilon(z) = epsilon_0 + kappa × z", ec_edge * 1000, "‰"),
        step("Deformacija nasprotnega roba", "epsilon_n = epsilon_0 − abs(kappa) × R", et_edge * 1000, "‰"),
        step("Ukrivljenost", "kappa iz sočasnega ravnotežja N in M", result.curvature * 1e6, "1/km"),
        step("Višina tlačne cone", "x = epsilon_c / abs(kappa), omejeno na [0; D]", x, "mm"),
        step("Rezultanta betona", "Nc = suma(A_i × sigma_c,i); polna površina lamel kot v Excelu", result.concrete_force / 1e3, "kN"),
        step("Prispevek betona k momentu", "Mc = suma(A_i × sigma_c,i × z_i)", result.concrete_moment / 1e6, "kNm"),
        step("Rezultanta armature", "Ns = suma(As,1 × sigma_s,j); sigma_s = Es × epsilon_s, omejeno na ±fyk", result.steel_force / 1e3, "kN"),
        step("Prispevek armature k momentu", "Ms = suma(As,1 × sigma_s,j × z_j)", result.steel_moment / 1e6, "kNm"),
        step("Osna sila ravnotežja", "N_R = Nc + Ns", result.normal / 1e3, "kN"),
        step("Moment ravnotežja", "M_R = Mc + Ms", result.moment / 1e6, "kNm"),
        step("Odstopanje ravnotežja", "|N_R − N| [kN] + |M_R − M| [kNm]; Excelov kriterij manj od 0,075", residual),
    ]
    peak_tension = max(0, -min(result.bar_stresses))
    sigma_s = width = 0.0
    if peak_tension:
        h_eff = min(2.5 * offset, (diameter - x) / 3, radius)
        threshold = radius - h_eff if bar_selection == 1 else h_eff
        selected = [
            stress for z, stress in zip(model.bars, result.bar_stresses)
            if -sign * z > threshold + 1e-8
        ]
        if not selected:
            raise ValueError("Izbrano pravilo ne zajame nobene palice. Preverite geometrijo ali izbor območja.")
        angle = 2 * acos((radius - h_eff) / radius)
        area_eff = radius**2 * (angle - sin(angle)) / 2
        rho = len(selected) * section.bar_area / area_eff
        sigma_s = max(0, -sum(selected) / len(selected) if stress_selection == 1 else -min(selected))
        cover = offset - phi / 2
        spacing = pi * (diameter - 2 * offset) / count
        k2 = 0.5 if ec_edge >= 0 else (abs(et_edge) + abs(ec_edge)) / (2 * abs(et_edge))
        tight = spacing <= 5 * (cover + phi / 2)
        sr = 3.4 * cover + 0.8 * k2 * 0.425 * phi / rho if tight else 1.3 * (diameter - x)
        delta = max(0.6 * sigma_s / section.es,
                    (sigma_s - values["kt"] * fct_t / rho * (1 + section.es / section.ec * rho)) / section.es)
        width = sr * delta
        steps.extend([
            step("Največja natezna napetost vseh palic", "max(0; −min(sigma_s,j))", peak_tension, "MPa"),
            step("Višina učinkovitega območja", "hc,eff = min(2,5a; (D − x)/3; D/2)", h_eff, "mm"),
            step("Površina krožnega odseka", "Ac,eff = R² × (theta − sin(theta))/2; theta = 2 arccos((R − hc,eff)/R)", area_eff, "mm²"),
            step("Palice v uporabljenem območju",
                 "z_nateg > R − hc,eff" if bar_selection == 1 else "z_nateg > hc,eff (celice X23:X72 predloge MSU_krožni prerez)", len(selected)),
            step("Delež učinkovite armature", "rho_p,eff = n_eff × As,1 / Ac,eff", rho),
            step("Izbrana natezna napetost jekla",
                 "sigma_s = povprečje napetosti izbranih palic" if stress_selection == 1 else "sigma_s = največja natezna napetost izbranih palic", sigma_s, "MPa"),
            step("Največji razmik razpok",
                 "sr,max = 3,4 × c + 0,8 × k2 × 0,425 × φ / rho_p,eff" if tight else "sr,max = 1,3 × (D − x)", sr, "mm"),
            step("Razlika srednjih deformacij", "Δepsilon = max(0,6 × sigma_s / Es; (sigma_s − kt × fct,eff × (1 + Es/Ecm × rho) / rho) / Es)", delta * 1000, "‰"),
            step("Širina razpoke", "wk = sr,max × Δepsilon", width, "mm"),
        ])
    else:
        steps.append(step("Širina razpoke", "wk = 0, ker v tej kombinaciji jeklo ni v nategu", width, "mm"))
    steps.append(step(
        "Interakcijska ovojnica MSU",
        "Po 15 deformacijskih stanj za vsako smer M. Premik od mejnega nateznega raztezka jekla "
        "do mejne tlačne deformacije betona; vsaka točka je par (Mc + Ms, Nc + Ns).",
        len(envelope),
    ))

    method = (
        "Izbor 2 reproducira prag predloge MSU_krožni prerez in lahko zajame tudi palice zunaj geometrijskega Ac,eff. "
        if bar_selection == 2 else "Palice so izbrane po geometrijskem območju Ac,eff. "
    )
    return {
        "checks": [
            check("Tlačna napetost betona", sigma_c, nc_limit, "MPa"),
            check("Natezna napetost jekla (izbrane palice)", sigma_s, steel_limit, "MPa"),
            check("Računska širina razpoke wk", width, values["wmax"], "mm"),
        ],
        "details": "Razpokan lamelni model po Excelu. N je pozitiven v tlaku; M je pozitiven za nateg spodaj. "
                   "Diagram prikazuje meje napetosti v MSU. Širina razpoke se preveri za vneseno kombinacijo. " + method,
        "steps": steps,
        "interaction": {"curve": envelope, "load": [m, n]},
    }


CIRCULAR_NONLINEAR = ConcreteCheck(
    TaskMeta(
        "sls_round_nonlinear", "MSU · Krožni prerez – nelinearni lamelni račun",
        "Krožni, enakomerno armiran prerez. Ravnotežje N–M, napetosti, razpoke in interakcijski diagram MSU. "
        "Privzeti vnosi so referenčni primer MSU_krožni prerez. Pri izboru palic uporabite 1 za geometrijski Ac,eff "
        "ali 2 za točno ponovitev pravila iz te preglednice.",
    ),
    (
        Field("N", "N · osna sila (+ tlak)", "kN", 855, -100000, 100000),
        Field("M", "M · upogibni moment (+ nateg spodaj)", "kNm", 1400, -100000, 100000),
        *ROUND_GEOMETRY, *MODULI, *STRESS_LIMITS,
        Field("peak", "epsilon_c1 · deformacija pri vrhu napetosti", "‰", 2.2, 1, 3.5),
        Field("age", "t · starost betona", "dni", 28, 3, 50000),
        Field("cement", "s · koeficient cementa", "", 0.25, 0.2, 0.38),
        *CRACK[:2],
        Field("bar_selection", "Palice (1 Ac,eff, 2 predloga MSU_krožni prerez)", "", 2, 1, 2),
        Field("stress_selection", "Napetost izbranih palic (1 povprečna, 2 največja)", "", 1, 1, 2),
    ),
    evaluate, SERVICE_BASIS,
    "EN 1992-1-1:2004, členi 3.1.2, 3.1.5 (3.14), 7.2 in 7.3.4. "
    "MSU_krožni prerez in Krožni prerez_MSU+MSUinterakcijski (nap.in def.stanje, lamele+arm; "
    "pri diagramu še int.diagrami, palice-MSU in lamele-MSU). Dopolnilni vir JRC89037, poglavje 3.3.",
    examples=(
        ("Excel · MSU_krožni prerez", {}),
        ("Excel · Krožni prerez z interakcijo", {
            "N": 900, "M": (210**2 + 130**2)**0.5, "a": 120, "n": 25,
            "diameter": 20, "bar_selection": 1,
        }),
    ),
)

