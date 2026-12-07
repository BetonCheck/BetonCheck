"""Parse engineering input in the target unit without evaluating Python code."""

import ast
from math import isfinite
from operator import add, mul, neg, pos, sub, truediv
import re


_UNITS = (
    {"mm": 1, "cm": 10, "m": 1000},
    {"mm2": 1, "cm2": 100, "m2": 1_000_000},
    {"mm3": 1, "cm3": 1000, "m3": 1_000_000_000},
    {"mm4": 1, "cm4": 10_000, "m4": 10**12},
    {"n": 1, "kn": 1000, "mn": 1_000_000},
    {"nmm": 0.001, "nm": 1, "knm": 1000, "mnm": 1_000_000},
    {"n/m": 1, "kn/m": 1000, "mn/m": 1_000_000},
    {"pa": 1, "kpa": 1000, "mpa": 1_000_000, "gpa": 10**9, "n/mm2": 1_000_000},
)
_BINARY = {ast.Add: add, ast.Sub: sub, ast.Mult: mul, ast.Div: truediv}
_UNARY = {ast.UAdd: pos, ast.USub: neg}
_SUFFIX = re.compile(r"(?<=[\d)])\s*((?![eE][+-]?\d)[a-zA-Z%‰][a-zA-Z0-9²³⁴%‰/·* ]*)$")
_EXPRESSION = re.compile(r"[\dEe.\s()+*/-]+", re.ASCII)


def _unit(text: str) -> str:
    return text.casefold().translate(str.maketrans("²³⁴", "234")).replace("·", "").replace("*", "").replace(" ", "")


def _number(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and type(node.value) in (float, int):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_number(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
        return _BINARY[type(node.op)](_number(node.left), _number(node.right))
    raise ValueError


def parse_number(raw: str, target_unit: str) -> float:
    raw = raw.strip().replace(",", ".").replace("−", "-").replace("×", "*").replace("÷", "/")
    if len(raw) > 128:
        raise ValueError
    try:
        return float(raw)
    except ValueError:
        pass
    factor = 1.0
    if match := _SUFFIX.search(raw):
        source, target = _unit(match[1]), _unit(target_unit)
        if source != target:
            group = next((group for group in _UNITS if source in group and target in group), None)
            if group is None:
                raise ValueError
            factor = group[source] / group[target]
        raw = raw[:match.start()].strip()
    if not _EXPRESSION.fullmatch(raw) or "**" in raw or "//" in raw:
        raise ValueError
    try:
        value = _number(ast.parse(raw, mode="eval").body) * factor
    except (SyntaxError, ArithmeticError, RecursionError):
        raise ValueError from None
    if not isfinite(value):
        raise ValueError
    return value
