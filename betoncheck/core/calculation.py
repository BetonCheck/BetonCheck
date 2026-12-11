"""Publish results only for the inputs and method that produced them."""

from copy import deepcopy
from dataclasses import replace
from datetime import datetime
from hashlib import sha256
from json import dumps
from math import isfinite

from betoncheck.core.models import Element, INVALID, PENDING, STALE, UNSUPPORTED, result_status
from betoncheck.tasks.base import TaskDefinition


# Bump the relevant method revision whenever its numerical behaviour changes.
METHOD_REVISIONS = {"shear_slab": 2, "uls_shear_detail": 2}
IDENTITY_VERSION = 1


def _digest(value, *, allow_nan=False):
    payload = dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=allow_nan, separators=(",", ":"))
    return sha256(payload.encode("utf-8")).hexdigest()


def _identity(definition, inputs, reinforcement):
    values = definition.default_element_inputs() | inputs
    steel = definition.default_chosen_reinf() | reinforcement
    normalize = getattr(definition, "normalized_inputs", None)
    design_inputs = normalize(values, steel) if normalize else (values, steel)
    return {
        "schema": IDENTITY_VERSION,
        "method": definition.meta.id,
        "revision": METHOD_REVISIONS.get(definition.meta.id, 1),
        "inputs_sha256": _digest(design_inputs),
    }


def _current_status(definition, inputs, reinforcement, results, status, identity):
    if definition is None:
        return UNSUPPORTED
    if not results:
        return result_status(status, results)
    try:
        expected = _identity(definition, inputs, reinforcement)
    except (ValueError, TypeError, ArithmeticError, KeyError):
        return INVALID
    if not isinstance(identity, dict) or any(identity.get(key) != value for key, value in expected.items()):
        return STALE
    try:
        if identity.get("result_sha256") != _digest(results, allow_nan=True):
            return STALE
        # A nonfinite demand/limit cannot support a status. An infinite ratio for
        # a finite demand and zero resistance remains a legitimate failure.
        if any(not (isfinite(row["demand"]) and isfinite(row["limit"]) and row["ratio"] >= 0)
               for row in results.get("checks", ())):
            return INVALID
        return result_status(definition.summarize_status(results), results)
    except (ValueError, TypeError, ArithmeticError, KeyError, AttributeError):
        return INVALID


def retire_calculation(element: Element, status: str = PENDING) -> None:
    if element.results:
        element.previous_calculation = deepcopy({
            "results": element.results, "status": element.status, "calculation": element.calculation,
        })
    element.results, element.status, element.calculation = {}, status, {}


def current_status(definition, element: Element) -> str:
    return _current_status(definition, element.inputs, element.chosen_reinf,
                           element.results, element.status, element.calculation)


def restore_calculation(definition, element: Element) -> None:
    if definition is None:
        return  # Keep the original record usable by a version that knows this module.
    status = current_status(definition, element)
    if status in (STALE, INVALID, UNSUPPORTED):
        retire_calculation(element, status)
    else:
        element.status = status


def visible_element(definition, element: Element | None) -> Element | None:
    if element is None:
        return None
    status = current_status(definition, element)
    if status in (STALE, INVALID, UNSUPPORTED):
        return replace(element, results={}, status=status)
    return element if status == element.status else replace(element, status=status)


def publish_record(definition, record: dict) -> dict:
    results = record.get("results") or {}
    status = _current_status(definition, record.get("inputs") or {}, record.get("chosen_reinf") or {},
                             results, record.get("status", PENDING), record.get("calculation"))
    if status in (STALE, INVALID, UNSUPPORTED):
        results = {}
    published = {**record, "results": results, "status": status}
    published.pop("previous_calculation", None)
    return published


def calculate_element(definition: TaskDefinition, element: Element) -> None:
    identity = _identity(definition, element.inputs, element.chosen_reinf)
    result = definition.run(element.inputs, element.chosen_reinf)
    identity["result_sha256"] = _digest(result, allow_nan=True)
    status = _current_status(definition, element.inputs, element.chosen_reinf, result, PENDING, identity)
    if status == INVALID:
        raise ValueError("Izračun nima veljavnega številskega rezultata.")
    if element.results and current_status(definition, element) in (STALE, INVALID):
        retire_calculation(element)
    identity["calculated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    element.results, element.status, element.calculation = result, status, identity
