"""Finds functions in the types of a form that would never run, or never be right.

What a function returns is finished: only its type is checked, and no function in that
type runs. So ``Annotated[list[Row], json.loads]`` would skip a check in ``Row`` without
a word. And if a function for a ``str`` returns an ``int``, the form refuses everything,
with a message for the visitor. Both are errors when the class is read. For a handler,
that is when its route is added, if all names are known then.
"""

from abc import ABCMeta
from annotationlib import Format, ForwardRef
from collections.abc import Collection, Generator, Mapping
from contextlib import contextmanager
from functools import lru_cache
from inspect import signature
from types import NoneType, UnionType
from typing import Annotated, Any, Literal, Self, get_args, get_origin

from ludic.annotations import (
    _ACCEPTED,
    Field,
    FunctionError,
    evaluate,
    get_fields,
    has_type,
    is_starting,
    read_field,
)
from ludic.checks import FunctionResultWarning, warn_caller

from .conversions import can_convert, get_item, is_file


@contextmanager
def reading_at_start(handler: Any, name: str = "") -> Generator[None]:
    """Read types when a route is added, and let only a ``FunctionError`` through.

    What was read is remembered for the requests. Everything else that fails, such as a
    name that is defined later, can work with the first request, so it is read then.
    """
    token = is_starting.set(True)
    try:
        yield
    except FunctionError as err:
        err.add_note(f"It is for {name!r} of {_get_name(handler)}()")
        raise
    except Exception:
        return
    finally:
        is_starting.reset(token)


@lru_cache(1024)
def get_form_fields(spec: Any) -> Mapping[str, Field]:
    """Read the class for a form, and check that all of its functions make sense."""
    fields = get_fields(spec)
    for name, field in fields.items():
        _check(field)
        _check_result(name, field)
    return fields


def _check(field: Field) -> None:
    if field.takes.collection or (field.collection and not field.functions):
        _check(item := get_item(field))
        if item is field.item and (item.functions or not field.functions):
            return
    for part in field.union.fields if field.union else ():
        _check(part)
        if not _can_be_text(part):
            raise FunctionError(
                "A union with functions reads one text, which cannot be a "
                f"{_get_name(part.type)}. Write a function for this type too, or "
                "list[A | B] for all values with the name."
            )
    if field.union or not (inside := _find_inside(field, "the union", [])):
        return
    steps = [*zip(field.functions, field.parameters, strict=True)]
    for function, parameter in reversed(steps):
        if function is not field.type and not _says_result(function, field.type):
            raise FunctionError(
                f"{_get_name(function)} does not say that it returns the type of the "
                f"field, and {inside} does not run for it. Write a function that "
                "checks the value and says it, such as: "
                "def read_lines(text: str) -> list[Line]"
            )
        if not _find_inside(parameter, "", []):
            return  # It makes the value, and does not get it from the one before


def _can_be_text(field: Field) -> bool:
    """Check if one text can be a value of the type, also after a conversion."""
    if field.functions:
        return not field.takes.collection
    if isinstance(field.type, UnionType):
        return all(map(_can_be_text, field.parts))
    if field.type is NoneType or is_file(field.type) or can_convert(field.type):
        return True
    return not field.collection and has_type("", field.type)


def _check_result(name: str, field: Field) -> None:
    """Check that the last function can return a value of the field."""
    place = "{}"
    if field.collection and not field.functions:
        place = f"{field.collection.__name__}[{{}}]"
        field = field.item
    result = _read_result(field.functions[-1]) if field.functions else None
    if result is None or _can_be(result, field):
        return
    names = [_show(function) for function in field.functions]
    returned = _show(result.type) + " | None" * result.is_optional
    advice = "Return the value."
    if result.origin is not NoneType:
        type_ = f"Annotated[{returned}, {', '.join(names)}]"
        advice = f"Write {name}: {place.format(type_)}"
    raise FunctionError(
        f"{names[-1]}() returns {returned}, and the field {name!r} is "
        f"{place.format(_show(field.type))}. {advice}"
    )


def warn_about_result(name: str, field: Field, value: Any) -> None:
    """Warn if a function returned another type than the one of the field.

    It is silent for ``None``, and for a value of the right type which is only not one
    of the allowed ones: the function can leave that to the type.
    """
    values: Collection[Any] = [value]
    if field.collection and not field.functions:
        field, values = field.item, value if isinstance(value, Collection) else []
    for item in values if field.functions else []:
        if item is None or _can_be(Field(type(item), ()), field, is_value=True):
            continue
        function, type_ = _show(field.functions[-1]), _show(field.type)
        message = (
            f"{function}() returned {_show(type(item))}, and the field {name!r} is "
            f"{type_}, so the visitor gets an error. Return {type_}, or change the "
            "type of the field."
        )
        return warn_caller(message, FunctionResultWarning)


def _show(item: Any) -> str:
    """Write a type or a function as in the code."""
    is_named = isinstance(item, type) or not get_args(item)
    return getattr(item, "__name__", repr(item)) if is_named else repr(item)


def _can_be(result: Field, field: Field, is_value: bool = False) -> bool:
    """Check if a result of this type can be right for the field. In doubt, it can.

    Args:
        result: What the function says that it returns, or the type of a real value.
        field: The field, which converts a text by itself.
        is_value: It is the type of a value, so it does not stand for its subclasses.
    """
    one, other = result.origin, field.origin
    if all(x.is_optional or x.origin is NoneType for x in (result, field)):
        return True
    if one is UnionType or one is Literal:
        parts = result.parts if one is UnionType else _get_options(result)
        return any(_can_be(part, field) for part in parts)
    if isinstance(one, type) and issubclass(one, str) and can_convert(field.type):
        return True
    if other is UnionType or other is Literal:
        parts = field.parts if other is UnionType else _get_options(field)
        return any(_can_be(result, part, is_value) for part in parts)
    return _can_be_class(one, other, is_value)


def _get_options(field: Field) -> list[Field]:
    """Get the types of the options of a ``Literal``."""
    return [Field(type(option), ()) for option in field.args]


def _can_be_class(one: Any, other: Any, is_value: bool) -> bool:
    if any(not isinstance(x, type) or x.__module__ == "typing" for x in (one, other)):
        return True  # ``Any``, or a name that only type checkers know
    one, other = (dict if hasattr(x, "__required_keys__") else x for x in (one, other))
    accepted = _ACCEPTED.get(other, (other,))
    try:
        if is_value:
            return issubclass(one, accepted)
        # Many classes can be a ``Sequence``, and an ``int`` is right for ``-> float``
        return ABCMeta in (type(one), type(other)) or any(
            issubclass(x, y) or issubclass(y, x)
            for x in _ACCEPTED.get(one, (one,))
            for y in accepted
        )
    except TypeError:  # A protocol
        return True


def _read_result(function: Any) -> Field | None:
    """Read the return type, ``None`` for a name that only type checkers know."""
    if isinstance(function, type):
        return Field(function, ())
    try:
        result = signature(function, annotation_format=Format.FORWARDREF)
        return read_field(evaluate(result.return_annotation, function))
    except ValueError:
        return Field(Any, ())  # Some functions of Python do not say it
    except Exception:
        if is_starting.get():
            raise
        return None


def _says_result(function: Any, type_: Any) -> bool:
    """Check if the author of the function knows about the functions in the type.

    Its return type has one too, or it is the same type without them. ``dict[str, Any]``
    of a function around ``json.loads`` says as little as no type.
    """
    if isinstance(function, type):
        return False  # ``list`` does not say what is in it
    if (field := _read_result(function)) is None:
        return True
    seen: list[Any] = []
    if _find_inside(field, "", seen) or _is_same(field.type, type_):
        return True
    # Such a name in the brackets, or the class of the method
    return any(x is Self or isinstance(x, str | ForwardRef) for x, _ in seen)


def _is_same(one: Any, other: Any) -> bool:
    """Compare two types without their metadata, as type checkers do."""
    if get_origin(one) is Annotated:
        return _is_same(one.__origin__, other)
    if get_origin(other) is Annotated:
        return _is_same(one, other.__origin__)
    items, others = get_args(one), get_args(other)
    if not items or get_origin(one) is not get_origin(other):
        return bool(one == other)
    return len(items) == len(others) and all(map(_is_same, items, others))


def _get_name(item: Any) -> str:
    name = getattr(item, "__qualname__", None)
    module = getattr(item, "__module__", None) or "builtins"
    return f"{module}.{name}".removeprefix("builtins.") if name else repr(item)


def _get_inside(field: Field) -> list[tuple[str, Field]]:
    """Get the keys of a class and the types in square brackets, with their places."""
    origin = field.origin
    if origin is Literal:
        return []
    if field.union or origin is UnionType:
        return [("", x) for x in (field.union.fields if field.union else field.parts)]
    name = _get_name(origin)
    parts = [(f"{name}[...]", part) for part in field.parts]
    marks = ("__required_keys__", "__dataclass_fields__", "_fields")
    if any(hasattr(origin, mark) for mark in marks):
        try:
            keys = get_fields(field.type).items()
            return [*((f"{key!r} of {name}", item) for key, item in keys), *parts]
        except Exception:  # A name that only type checkers know
            if is_starting.get():
                raise
    return parts


def _find_inside(field: Field, place: str, seen: list[Any]) -> str | None:
    """Say which function is in the type of what a value contains, at any depth."""
    if (key := (field.type, field.union is None)) in seen:
        return None  # The type contains itself
    seen.append(key)
    for name, part in _get_inside(field):
        functions = [x for x in part.functions if x is not part.union]
        if functions:
            return f"{_get_name(functions[0])} in {name or place}"
        if found := _find_inside(part, name or place, seen):
            return found
    return None
