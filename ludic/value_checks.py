"""Warnings about values that an ``input`` does not accept, by ``check_attributes``.

Browsers show an empty field for such a value and do not say anything. When somebody
saves the form, the empty text replaces the value.

A false alarm is worse than a missing one. So a text is only wrong if it looks like a
number, a date or a color. Others can be filled in later by a template or a script, for
example ``{{ value }}``.

An application shows a wrong value again so that the person can repair it. It is not a
mistake if the field says that it is wrong, with ``aria_invalid`` or ``error``.
"""

import re
from collections.abc import Mapping
from datetime import date
from types import FrameType
from typing import Any, Final

from .base import BaseElement
from .checks import InputValueWarning, SubmittedText, _get_caller
from .format import format_attr_value
from .page_checks import _find_place, warn_at

_DATE: Final = r"\d{4,}-\d\d-\d\d"
_TIME: Final = r"([01]\d|2[0-3]):[0-5]\d(:[0-5]\d(\.\d{1,3})?)?"
_NUMBER: Final = r"-?(\d+(\.\d+)?|\.\d+)([eE][+-]?\d+)?"
# The valid texts by the HTML standard, and an example.
_FORMATS: Final[Mapping[str, tuple[re.Pattern[str], str]]] = {
    "date": (re.compile(_DATE), "2026-01-31"),
    "time": (re.compile(_TIME), "13:45"),
    "datetime-local": (re.compile(f"{_DATE}[T ]{_TIME}"), "2026-01-31T13:45"),
    "month": (re.compile(r"\d{4,}-\d\d"), "2026-01"),
    "week": (re.compile(r"\d{4,}-W\d\d"), "2026-W05"),
    "number": (re.compile(_NUMBER), "1234.5"),
    "range": (re.compile(_NUMBER), "1234.5"),
    # Names and functions of CSS are valid too, so only wrong hexadecimal ones count.
    "color": (
        re.compile(r"(?!#[\da-f]+$|[\da-f]{6}$).*|#(.{3,4}|.{6}|.{8})", re.I),
        "#ff0000",
    ),
}
_LOOKS_LIKE_VALUE: Final = re.compile(
    r"\s*[+-]?\.?\d[^{}<>$%\[\]]*|None|True|False|-?(nan|inf|infinity)", re.I
)
_ZONE: Final = re.compile(r".*:\d\d.*(Z|[+-]\d\d(:?\d\d)*)")
_RESULTS: Final = {
    "range": "Browsers use the middle of the range instead",
    "color": "Browsers show black instead",
}


def _is_valid(type_: str, text: str) -> bool:
    pattern, _ = _FORMATS[type_]
    if not pattern.fullmatch(text):
        return False
    if type_ in ("date", "datetime-local", "month", "week") and text[4] == "-":
        day = text[:10] if "date" in type_ else text + "-01" * (type_ == "month")
        try:  # For example the 31st of April
            date.fromisoformat(day)
        except ValueError:
            return False
    return True


def _get_advice(type_: str, text: str) -> str:
    if type_ in ("time", "datetime-local"):
        if _ZONE.fullmatch(text):
            how = ": value.astimezone(zone).replace(tzinfo=None)" * ("date" in type_)
            return f"Convert it to the time zone of the user and remove the zone{how}."
        if re.search(r":\d\d\.\d{4,}$", text):
            return "Remove the microseconds: value.isoformat(timespec='milliseconds')."
    return f"Write it as {_FORMATS[type_][1]!r}."


def _says_it_is_wrong(attrs: Mapping[str, Any]) -> bool:
    """Check if the field shows an error, so the value can come from a person."""
    if attrs.get("error"):  # The fields of the catalog
        return True
    others = attrs.get("attrs")
    for source in (attrs, others if isinstance(others, Mapping) else {}):
        for key in ("aria_invalid", "aria-invalid"):
            value = source.get(key)
            if value is None or value is False:
                continue
            text = format_attr_value("aria-invalid", value).strip().lower()
            return text not in ("", "false")
    return False


def check_value(
    element: BaseElement, attrs: Mapping[str, Any], frame: FrameType | None
) -> None:
    """Warn about a value that browsers do not accept for the type of the input."""
    type_, value = attrs.get("type"), attrs.get("value")
    type_ = type_.lower() if isinstance(type_, str) else ""
    if type_ not in _FORMATS or value is None:
        return
    if isinstance(value, bool | SubmittedText):
        return
    try:
        if _says_it_is_wrong(attrs):
            return
        text = format_attr_value("value", value)
    except Exception:  # It fails again when the element is rendered
        return
    if not (type_ == "color" or _LOOKS_LIKE_VALUE.fullmatch(text)):
        return
    if _is_valid(type_, text):
        return
    advice = _get_advice(type_, text)
    if isinstance(value, str):
        advice += ' If a user sent it, show what is wrong and set aria_invalid="true".'
    if place := _find_place(element, _get_caller(element, frame)):
        name = attrs.get("name")
        field = f"name={name!r} and " if isinstance(name, str) else ""
        result = _RESULTS.get(
            type_, "Browsers show an empty field, and saving the form deletes the value"
        )
        warn_at(
            place,
            f"{place.cls.__name__} with {field}type={type_!r} got the value {text!r}. "
            f"{result}. {advice}",
            InputValueWarning,
        )
