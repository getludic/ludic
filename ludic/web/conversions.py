"""Converts texts from forms by the types that a ``TypedDict`` declares."""

import math
from collections.abc import Callable, Iterable, Mapping
from contextlib import suppress
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from functools import lru_cache
from types import NoneType, UnionType
from typing import Any, Final, Literal, get_args, get_origin
from uuid import UUID

from starlette.datastructures import UploadFile

from ludic.annotations import (
    Field,
    fits,
    get_form_meta,
    get_options,
    has_type,
    is_true,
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


def has_options(type_: Any) -> bool:
    """Check if it is a ``Literal`` or an ``Enum``."""
    is_enum = isinstance(type_, type) and issubclass(type_, Enum)
    return is_enum or get_origin(type_) is Literal


def is_option(type_: Any, text: str) -> bool:
    """Check if the text is one of the options of a ``Literal`` or an ``Enum``."""
    try:
        return has_options(type_) and convert(Field(type_, ()), text) is not None
    except Exception:
        return False


def can_convert(type_: Any) -> bool:
    """Check if a text can be converted to the type without a function."""
    if isinstance(type_, UnionType):
        types = [part.type for part in Field(type_, ()).parts]
        return all(can_convert(item) for item in types if item is not NoneType)
    # The metadata inside of a type can have no hash, but only a class has a converter
    has_converter = isinstance(type_, type) or get_origin(type_) is Literal
    return has_converter and _get_converter(type_) is not None


def convert(field: Field, value: Any) -> Any:
    """Convert a text if the type is not a text, and leave other values.

    A file is never a text, and one without a name means that nobody chose a file.
    """
    if isinstance(value, UploadFile) and not field.functions:
        if is_nothing(value) or not has_right_type(field, value):
            raise TypeError("The form sent no file, or one instead of a text")
    if not isinstance(value, str) or field.union:
        return value
    if isinstance(field.type, UnionType):
        return read_first(field.parts, value)
    if field.collection and not field.functions:
        raise ValueError("One text is not a list")
    if field.is_optional and (
        (field.type is str and not value) or (field.type is bool and is_empty(value))
    ):
        return None  # The other types do not accept an empty text
    converter = _get_converter(field.type) if can_convert(field.type) else None
    return converter(value) if converter else value


def is_empty(value: Any) -> bool:
    """Check if the browser sent an empty field."""
    return isinstance(value, str) and not value.strip()


def is_nothing(value: Any) -> bool:
    """Check if the field is empty, also one for a file.

    Browsers send a file without a name if nothing is chosen.
    """
    return is_empty(value) or (isinstance(value, UploadFile) and not value.filename)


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
    if field.collection:
        field = field.item
    if has_options(field.type):
        return "Choose one of the options."
    if is_file(field.type):
        return _MESSAGES[UploadFile]
    type_ = get_origin(field.type) or field.type
    if value is None or is_empty(value):
        return _MESSAGES.get(type_, "Fill in this field.")
    try:
        many = isinstance(value, list | tuple | set | frozenset)
        for item in value if many else [value]:
            convert(field, str(item))
    except Exception:
        return _MESSAGES.get(type_, "Enter a valid value.")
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
    return not field.functions and bool(field.collection or is_file(field.type))


class NotChosenError(ValueError):
    """The field is empty, and it does not have to be filled."""


def _prepare(field: Field, parameter: Field, value: Any) -> Any:
    """Convert a text to what a function takes. Other values stay as they are.

    A parameter with ``| None`` gets ``None`` for an empty field, as the field would.
    The type of the field goes first, so an ``int`` stays one for ``value: float``. But
    a ``bool`` is an ``int`` for Python, and it is not the number in the text.
    """
    if not isinstance(value, str | UploadFile) or parameter.type is Any:
        return value
    is_text = isinstance(value, str) and has_type(value, parameter.type)
    if parameter.is_optional and is_nothing(value):
        if not is_text or (parameter.type is str and not value):
            return None
    if is_text or has_right_type(parameter, value):
        return value
    if isinstance(value, UploadFile):
        raise TypeError("The form sent a file instead of a text")
    if is_empty(value) and field.can_be_empty:
        raise NotChosenError
    types = [parameter.type] if field.type is bool else [field.type, parameter.type]
    for type_ in filter(can_convert, types):
        with suppress(Exception):
            if fits(result := convert(Field(type_, ()), value), parameter):
                return result
    if can_convert(parameter.type):
        raise ValueError("The text is not what the function takes")
    return value


def get_item(field: Field) -> Field:
    """Get how to read each value of a list, also for a function that takes all.

    The functions of the items go first, unless the function wants the texts.
    """
    if not field.functions:
        return field.item
    item, wanted = field.item, field.takes.item
    has_own = item.functions and not (wanted.type is str is not item.type)
    return item if has_own or wanted.type is Any else wanted


def run(field: Field, value: Any) -> Any:
    """Run the functions of the field, each with what its first parameter says."""
    if field.takes.collection and value is not None:
        values = value if isinstance(value, list) else [value]
        value = field.takes.collection(read_values(get_item(field), values))
    is_sent = True
    for function, parameter in zip(field.functions, field.parameters, strict=True):
        value = _prepare(field, parameter, value)
        if not (is_sent or parameter.type is Any or has_right_type(parameter, value)):
            raise TypeError("The function before returned something else")
        value, is_sent = function(value), False
    return value


def read_value(field: Field, value: Any) -> Any:
    """Read one value of a form with the functions of its type."""
    try:
        return convert(field, run(field, value))
    except NotChosenError as error:  # It is only about this value
        raise ValueError("The value is empty") from error


def has_right_type(field: Field, value: Any) -> bool:
    """Check the type of a value, also of a very deep one."""
    try:
        return fits(value, field)
    except RecursionError:  # Somebody sent lists in lists in lists
        return False


def read_first(fields: Iterable[Field], value: Any) -> Any:
    """Read a value with the first type of a union that takes it.

    A type with a function takes what the function returns a value of the type for, and
    one without it what can be converted. If there is none, the error is the first
    ``ValidationError``, or another one, which gets the usual message.
    """
    error: Exception = ValueError("No type of the union takes the value")
    can_be_none = False
    for field in fields:
        can_be_none |= field.is_optional or field.type is NoneType
        try:
            result = read_value(field, value)
        except Exception as err:
            if not hasattr(error, "errors"):  # It is not a ``ValidationError`` yet
                error = err
            continue
        if has_right_type(field, result):
            return result
    if can_be_none and is_nothing(value):
        return None
    raise error


def get_missing(field: Field) -> Any:
    """Get what it means that the browser sent nothing, or ``None`` for an error."""
    if field.takes.type is bool or (field.type is bool and not field.functions):
        return False  # A checkbox that is not ticked
    return [] if field.takes.collection else None


def read_values(item: Field, values: list[Any]) -> list[Any]:
    """Read all values with the same name, each of them by the type of an item."""
    values = [value for value in values if is_empty(value) or not is_nothing(value)]
    return [read_value(item, value) for value in values]
