"""Numeric presentation for equations with an explicit mapping to calculation inputs."""

from betoncheck.tasks.concrete_checks import display_value


# Each rule matches the exact stored formula, including its scope where symbols differ by module.
# Results are always printed from the published calculation, never from these expressions.
INPUT_SUBSTITUTIONS = {
    "fcd = alpha_cc × fck / gamma_c": "fcd = ({alpha_cc} × {fck}) / {gamma_c}",
    "fyd = fyk / gamma_s": "fyd = {fyk} / {gamma_s}",
    "z = 0,9 × d": "z = 0,9 × {d}",
    "s_max = 0,75 × d": "s_max = 0,75 × {d}",
    "st,max = min(0,75 × d, 600 mm)": "st,max = min(0,75 × {d}; 600 mm)",
    "d = (dx + dy) / 2": "d = ({dx} + {dy}) / 2",
    "u0 = 2 × (cx + cy)": "u0 = 2 × ({cx} + {cy})",
    "alpha_e = Es / Ecm": "alpha_e = {es} / {ec}",
    "Ec,eff = Ecm / (1 + phi_lezenja)": "Ec,eff = {ec} / (1 + {creep})",
}
MODULE_SUBSTITUTIONS = {
    ("sls_round_nonlinear", "Δh = D / 100; b_i = 2 sqrt(R² − z_i²); A_i = b_i × Δh"): "Δh = {D} / 100",
    ("sls_round_nonlinear", "fcm = fck + 8 MPa"): "fcm = {fck} + 8 MPa",
}


def step_substitution(definition, element, step):
    formula = step["formula"]
    template = MODULE_SUBSTITUTIONS.get((definition.meta.id, formula)) or INPUT_SUBSTITUTIONS.get(formula)
    if not template or not hasattr(definition, "fields"):
        return None
    keys = [field.key for field in definition.fields if f"{{{field.key}}}" in template]
    units = {field.key: field.unit for field in definition.fields if field.key in keys}
    try:
        inputs = definition.normalized_inputs(element.get("inputs") or {}, element.get("chosen_reinf") or {})
        values = {key: display_value(inputs[key], units[key]).replace(" ", "\u00a0")
                  for key in keys if inputs.get(key) is not None}
        return template.format_map(values)
    except (KeyError, ValueError):
        return None
