"""Converts texts from forms by the types that a ``TypedDict`` declares."""

import math
from collections.abc import Callable, Mapping
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from functools import lru_cache
from typing import Any, Final, Literal, get_args, get_origin
from uuid import UUID

from starlette.datastructures import UploadFile

from ludic.annotations import (
    Field,
    get_form_meta,
    get_options,
    is_plain,
    is_true,
    read_field,
)


def _finite[T: (float, Decimal)](parse: Callable[[str], T]) -> Callable[[str], T]:
    """Do not accept ``nan`` and ``inf``, which nobody expects in a form."""

    def convert(text: str) -> T:
        value = parse(text)
        if not math.isfinite(value):
            raise ValueError(f"{text!r} is not a finite number")
        return value

    return convert


CONVERTERS: Final[Mapping[Any, Callable[[str], Any]]] = {
    bool: is_true,
    int: int,
    float: _finite(float),
    Decimal: _finite(Decimal),
    date: date.fromisoformat,
    datetime: datetime.fromisoformat,
    time: time.fromisoformat,
    UUID: UUID,
}


@lru_cache
def _get_converter(type_: Any) -> Callable[[str], Any] | None:
    if get_origin(type_) is Literal:
        # The texts are the last ones, so "1" stays a text in ``Literal[1, "1"]``
        args = sorted(get_args(type_), key=lambda arg: isinstance(arg, str))
        return {str(arg): arg for arg in args}.__getitem__
    if isinstance(type_, type) and issubclass(type_, Enum):
        # Ludic writes ``Color.RED`` if the member is not from StrEnum or IntEnum
        members = {str(member.value): member for member in type_}
        members |= {str(member): member for member in type_}
        return lambda text: members[text] if text in members else type_(text)
    return CONVERTERS.get(type_)


def can_convert(type_: Any) -> bool:
    """Check if a text can be converted to the type without a function."""
    return _get_converter(type_) is not None


def convert(field: Field, value: Any) -> Any:
    """Convert a text if the type is not a text, and leave other values."""
    if not isinstance(value, str):
        return value
    if field.is_optional and (
        (field.type is str and not value) or (field.type is bool and is_empty(value))
    ):
        return None  # The other types do not accept an empty text
    converter = _get_converter(field.type)
    return converter(value) if converter else value


def is_empty(value: Any) -> bool:
    """Check if the browser sent an empty field."""
    return isinstance(value, str) and not value.strip()


def is_file(type_: Any) -> bool:
    """Check if it is ``UploadFile``, also the one of FastAPI, which is a subclass."""
    return isinstance(type_, type) and issubclass(type_, UploadFile)


_MESSAGES: Final[Mapping[Any, str]] = {
    int: "Enter a whole number.",
    float: "Enter a number.",
    Decimal: "Enter a number.",
    date: "Enter a date.",
    datetime: "Enter a date and a time.",
    time: "Enter a time.",
    UploadFile: "Choose a file.",
}


def get_message(field: Field, value: Any = None) -> str:
    """Get what a person should do with a field that is wrong or missing."""
    if (meta := get_form_meta(field)) and meta.error_message:
        return str(meta.error_message)
    if get_options(field):
        return "Choose one of the options."
    if get_origin(field.type) is list:
        field = get_item(field)
    if get_origin(field.type) is Literal or (
        isinstance(field.type, type) and issubclass(field.type, Enum)
    ):
        return "Choose one of the options."
    if is_file(field.type):
        return _MESSAGES[UploadFile]
    if value is None or is_empty(value):
        return _MESSAGES.get(field.type, "Fill in this field.")
    try:
        for item in value if isinstance(value, list) else [value]:
            convert(field, item)
    except Exception:
        return _MESSAGES.get(field.type, "Enter a valid value.")
    # It has the right type, but a function did not accept it
    return "Enter a valid value."


def is_not_chosen(field: Field, value: Any) -> bool:
    """Check if a select sent an empty text which none of its options has."""
    if not is_empty(value) or has_more_than_text(field):
        return False
    options = get_options(field)
    return bool(options) and "" not in options


def has_more_than_text(field: Field) -> bool:
    """Check if the type is a file or a list, so one text is not enough."""
    is_known = is_file(field.type) or get_origin(field.type) is list
    return is_known and is_plain(field.function)


def get_item(field: Field) -> Field:
    """Get what the type of a list says about its items, or the field of a file."""
    return field if is_file(field.type) else read_field(get_args(field.type)[0])


def read_values(field: Field, values: list[Any]) -> Any:
    """Get the file, or a list of all values with the same name."""
    # Browsers send a file without a name if nothing is chosen
    values = [
        value for value in values if not isinstance(value, UploadFile) or value.filename
    ]
    if is_file(field.type):
        return values[-1] if values else None
    item = get_item(field)
    if not is_file(item.type) and any(isinstance(v, UploadFile) for v in values):
        raise TypeError("The form sent a file instead of a text")
    if function := None if is_plain(item.function) else item.function:
        values = [function(value) for value in values]
    return [convert(item, value) for value in values]


def get_checked(field: Field, value: Any) -> Any:
    """Get the value for the check of its type.

    A form has only files of Starlette. FastAPI accepts them for its own ``UploadFile``,
    so an object of the declared class takes their place in the check.
    """
    is_known = is_file(field.type) or get_origin(field.type) is list
    type_: Any = get_item(field).type if is_known else None
    if type_ is UploadFile or not is_file(type_):
        return value
    if isinstance(value, list):
        return [get_checked(get_item(field), item) for item in value]
    return object.__new__(type_) if isinstance(value, UploadFile) else value
