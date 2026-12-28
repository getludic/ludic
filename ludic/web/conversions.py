"""Converts texts from forms by the types that a ``TypedDict`` declares."""

import math
from collections.abc import Callable, Mapping
from datetime import date, datetime, time
from decimal import Decimal
from types import NoneType, UnionType
from typing import (
    Annotated,
    Any,
    Final,
    NamedTuple,
    NotRequired,
    ReadOnly,
    Required,
    TypeAliasType,
    get_args,
    get_origin,
)
from uuid import UUID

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


class Field(NamedTuple):
    """What the annotation of one key says."""

    type: Any
    """The type without ``None``, or the whole annotation if it is something else."""

    metadata: tuple[Any, ...]
    is_optional: bool = False
    """The annotation is ``X | None``."""

    is_not_required: bool = False

    @property
    def function(self) -> Callable[[Any], Any] | None:
        """The function in the metadata that gets the value."""
        return next((item for item in self.metadata if callable(item)), None)

    def convert(self, value: Any) -> Any:
        """Convert a text if the type is not a text, and leave other values."""
        converter = CONVERTERS.get(self.type)
        if converter is None or not isinstance(value, str):
            return value
        if self.is_optional and not value.strip():
            return None
        return converter(value)


def _or_none(function: Any) -> Callable[[Any], Any]:
    def convert(value: Any) -> Any:
        is_empty = isinstance(value, str) and not value.strip()
        return None if is_empty else function(value)

    return convert


def read_field(annotation: Any) -> Field:
    """Get the type and the metadata, in any order of the qualifiers around them."""
    metadata: tuple[Any, ...] = ()
    is_not_required = False
    while True:
        origin = get_origin(annotation)
        if origin is Annotated:
            metadata = (*annotation.__metadata__, *metadata)
            annotation = annotation.__origin__
        elif origin in (NotRequired, Required, ReadOnly):
            is_not_required |= origin is NotRequired
            (annotation,) = get_args(annotation)
        elif isinstance(annotation, TypeAliasType):
            annotation = annotation.__value__
        else:
            break

    if origin is UnionType:
        types = [arg for arg in get_args(annotation) if arg is not NoneType]
        if len(types) == 1 and len(get_args(annotation)) == 2:
            field = read_field(types[0])
            inner = field.metadata
            if field.type in CONVERTERS and not is_plain(field.function):
                # The function belongs to the type next to ``None``
                inner = (_or_none(field.function),)
            return Field(field.type, (*inner, *metadata), True, is_not_required)
    return Field(annotation, metadata, False, is_not_required)


def is_plain(function: Any) -> bool:
    """Check if it is metadata of a field or a column without its own function.

    ``FieldMeta`` and ``ColumnMeta`` can be called, but without a ``parser`` they only
    describe how the value is shown.
    """
    if function is None:
        return True
    if not hasattr(function, "parser") or function.parser is not None:
        return False
    kind = getattr(function, "kind", None)
    return is_plain(kind) if callable(kind) else True
