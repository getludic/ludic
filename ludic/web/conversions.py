"""Converts texts from forms by the types that a ``TypedDict`` declares."""

import math
from collections.abc import Callable, Mapping
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any, Final
from uuid import UUID

from ludic.annotations import Field

_FALSE: Final = ("", "false", "0", "off")


def _finite[T: (float, Decimal)](parse: Callable[[str], T]) -> Callable[[str], T]:
    """Do not accept ``nan`` and ``inf``, which nobody expects in a form."""

    def convert(text: str) -> T:
        value = parse(text)
        if not math.isfinite(value):
            raise ValueError(f"{text!r} is not a finite number")
        return value

    return convert


CONVERTERS: Final[Mapping[Any, Callable[[str], Any]]] = {
    bool: lambda text: text.strip().lower() not in _FALSE,
    int: int,
    float: _finite(float),
    Decimal: _finite(Decimal),
    date: date.fromisoformat,
    datetime: datetime.fromisoformat,
    time: time.fromisoformat,
    UUID: UUID,
}


def can_convert(type_: Any) -> bool:
    """Check if a text can be converted to the type without a function."""
    return type_ in CONVERTERS


def convert(field: Field, value: Any) -> Any:
    """Convert a text if the type is not a text, and leave other values."""
    converter = CONVERTERS.get(field.type)
    if converter is None or not isinstance(value, str):
        return value
    if field.is_optional and field.type is bool and is_empty(value):
        return None  # The other types do not accept an empty text
    return converter(value)


def is_empty(value: Any) -> bool:
    """Check if the browser sent an empty field."""
    return isinstance(value, str) and not value.strip()
