"""Translate display strings without changing saved data or calculation identifiers."""

from contextlib import contextmanager
from contextvars import ContextVar
from string import Formatter
import re

from betoncheck.translations_en import ENGLISH
from betoncheck.translations_engineering import ENGINEERING


LANGUAGES = (("sl", "Slovenščina"), ("en", "English"))
_ui_language = "sl"
_report_language = ContextVar("report_language", default="sl")
_english = ENGLISH | ENGINEERING


def _pattern(template):
    return re.compile("".join(
        re.escape(text) + (f"(?P<{key}>.+?)" if key else "")
        for text, key, _, _ in Formatter().parse(template)
    ), re.DOTALL)


_templates = [(_pattern(source), translation)
              for source, translation in _english.items() if "{" in source]


def language_code(value) -> str:
    return "en" if value == "en" else "sl"


def set_ui_language(language: str) -> None:
    global _ui_language
    _ui_language = language_code(language)


def tr(message: str, **values) -> str:
    return _translate(message, _ui_language, values)


def report_tr(message: str, **values) -> str:
    return _translate(message, _report_language.get(), values)


def _translate(message, language, values):
    if language != "en":
        return message.format_map(values) if values else message
    template = _english.get(message)
    if values:
        return (template or message).format_map(values)
    if template is not None:
        return template
    for pattern, translation in _templates:
        if match := pattern.fullmatch(message):
            fields = match.groupdict()
            if "bounds" in fields:
                fields["bounds"] = fields["bounds"].replace(" do ", " to ", 1)
            return translation.format_map({key: _translate(value, "en", {}) for key, value in fields.items()})
    return message


@contextmanager
def report_language(language: str):
    token = _report_language.set(language_code(language))
    try:
        yield
    finally:
        _report_language.reset(token)
