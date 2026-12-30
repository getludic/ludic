"""The parser checks the types by itself, whatever packages are installed."""

import json
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import (
    Annotated,
    Any,
    Literal,
    NamedTuple,
    NewType,
    NotRequired,
    Protocol,
    TypedDict,
    TypeVar,
    cast,
)

import pytest
from starlette.datastructures import FormData

from ludic.attrs import Attrs
from ludic.catalog.forms import FieldMeta
from ludic.web.parsers import ListParser, Parser, ValidationError


class Color(Enum):
    RED = "red"


@dataclass
class Point:
    x: int


@dataclass
class Box[T]:
    item: T


class Pair(NamedTuple):
    a: int
    b: str


class Address(TypedDict):
    city: str
    number: int | None
    zip: NotRequired[str]


class Item[T](TypedDict):
    id: T
    other: T | None


class Part(Item[int]):
    nested: Item[str]


class HasName(Protocol):
    name: str


Id = NewType("Id", int)
Ids = NewType("Ids", list[Id])
Bound = TypeVar("Bound", bound=int)
OneOf = TypeVar("OneOf", int, bytes)
type Alias = int
type Maybe[T] = T | None
type Json = dict[str, Json] | list[Json] | str | int
type Positive = Annotated[int, "positive"]

RIGHT: list[tuple[Any, Any]] = [
    (int, 1),
    (int, True),
    (float, 1),
    (bytes, bytearray(b"x")),
    (None, None),
    (Any, None),
    (object, 1),
    (int | None, None),
    (int | str, "a"),
    (Literal["a", 1], 1),
    (Color, Color.RED),
    (Point | None, Point(1)),
    (Box[int], Box("a")),  # Nobody knows what the parameter says
    (Pair, Pair(1, "a")),
    (Address, {"city": "Brno", "number": None}),
    (Address, {"city": "Brno", "number": 1, "zip": "60200"}),
    (Item[int], {"id": 1, "other": None}),
    (Item[list[int]], {"id": [1], "other": [2]}),
    (Part, {"id": 1, "other": None, "nested": {"id": "a", "other": "b"}}),
    (list, [1, "a"]),
    (list[int], []),
    (list[int | None], [1, None]),
    (list[list[int]], [[1]]),
    (Sequence[int], (1, 2)),
    (Sequence[str], "ab"),
    (set[int], {1}),
    (tuple[int, str], (1, "a")),
    (tuple[int, ...], (1, 2, 3)),
    (dict[str, Any], {"a": None}),
    (Mapping[str, int], {"a": 1}),
    (type[int], bool),
    (Callable[[int], str], str),
    (HasName, Point(1)),  # Only type checkers know protocols
    (Id, 1),
    (Ids, [1]),
    (Alias, 1),
    (Maybe[int], None),
    (Json, {"a": [{"b": 1}, "c"]}),
    (list[Positive], [1]),
    (Bound, 1),
    (OneOf, b"x"),
]
WRONG: list[tuple[Any, Any]] = [
    (int, None),
    (int, "x"),
    (int, 1.5),
    (str, 1),
    (bool, 1),
    (date, 2027),
    (None, 1),
    (int | None, "x"),
    (int | str, None),
    (int | bytes | None, "a"),
    (Literal["a", 1], True),
    (Literal["a"] | None, "b"),
    (Color, 1),
    (Point, {"x": 1}),
    (Box[int], 1),
    (Pair, (1, "a")),
    (Address, []),
    (Address, {}),
    (Address, {"city": "Brno"}),
    (Address, {"city": 1, "number": 1}),
    (Address, {"city": "Brno", "number": 1, "zip": 60200}),
    (Address, {"city": "Brno", "number": 1, "is_admin": True}),
    (list[Address], [{"city": "Brno", "number": 1, "is_admin": True}]),
    (Item[int], {"id": "a", "other": None}),
    (Item[int], {"id": 1, "other": "b"}),
    (Item[list[int]], {"id": ["a"], "other": None}),
    (Part, {"id": 1, "other": None, "nested": {"id": 1, "other": "b"}}),
    (list, "ab"),
    (list[int], (1, 2)),
    (list[int], [1, "a"]),
    (list[Color], ["red"]),
    (Sequence[int], "12"),
    (Sequence[int], 1),
    (set[int], {"a"}),
    (tuple[int, int], (1,)),
    (tuple[int, int], (1, "a")),
    (tuple[int, ...], (1, "a")),
    (dict[str, Any], {1: 1}),
    (Mapping[str, int], {"a": "b"}),
    (type[int], 1),
    (Callable[[int], str], 1),
    (Id, "x"),
    (Ids, ["1"]),
    (Alias, "x"),
    (Maybe[int], "x"),
    (Json, {"a": [None]}),
    (list[Positive], ["1"]),
    (Bound, "1"),
    (OneOf, "1"),
]


def read(annotation: Any, value: Any, parser: Any, key: str) -> Any:
    """Read a field whose function returns the value, whatever the form sent."""
    create: Any = TypedDict  # The type is known only when the test runs
    spec: Any = create("Spec", {"x": Annotated[annotation, lambda text: value]})
    return parser[spec](FormData({key: "text"})).validate()


@pytest.mark.parametrize(("annotation", "value"), RIGHT)
def test_right_type_from_a_function(annotation: Any, value: Any) -> None:
    assert read(annotation, value, Parser, "x") == {"x": value}
    assert read(annotation, value, ListParser, "x:_id:1") == [{"x": value}]


@pytest.mark.parametrize(("annotation", "value"), WRONG)
def test_wrong_type_from_a_function(annotation: Any, value: Any) -> None:
    with pytest.raises(ValidationError) as error:
        read(annotation, value, Parser, "x")
    assert error.value.errors.keys() == {"x"}
    with pytest.raises(ValidationError):
        read(annotation, value, ListParser, "x:_id:1")


class Contact(Attrs):
    name: str
    age: int
    note: NotRequired[str]


def test_missing_field() -> None:
    with pytest.raises(ValidationError) as error:
        Parser[Contact](FormData({"name": "Ann"})).validate()
    assert error.value.errors == {"age": "Enter a whole number."}
    with pytest.raises(ValidationError):
        ListParser[Contact](FormData({"name:_id:1": "Ann"})).validate()


def test_data_of_the_visitor_in_a_dictionary() -> None:
    class Order(Attrs):
        address: Annotated[Address, json.loads]

    data = FormData({"address": '{"city": "Brno", "number": 5}'})
    order = Parser[Order](data).validate()
    assert order["address"]["number"] == 5
    for text in ('{"city": "Brno", "number": "5"}', '{"city": "Brno"}', "[]"):
        with pytest.raises(ValidationError):
            Parser[Order](FormData({"address": text})).validate()


def test_keys_that_are_not_declared() -> None:
    class Settings(TypedDict):
        theme: str

    class Profile(Attrs):
        settings: Annotated[Settings, json.loads]

    def validate(settings: dict[str, Any]) -> Profile:
        form = FormData({"settings": json.dumps(settings), "is_admin": "on"})
        return Parser[Profile](form).validate()

    assert validate({"theme": "dark"}) == {"settings": {"theme": "dark"}}
    with pytest.raises(ValidationError) as error:
        validate({"theme": "dark", "is_admin": True})
    assert error.value.errors == {"settings": "Enter a valid value."}


def check_id[T](value: T) -> T:
    return value


class Row[T](Attrs):
    id: T
    note: NotRequired[Annotated[T, FieldMeta(label="Note")]]
    checked: Annotated[T, check_id] | None
    many: list[T]


class Other[A, B](Row[B], total=False):
    other: A


class IntRow(Row[int]):
    title: str


class LastRow(Other[date, int]):
    pass


class OwnRow(Row[int]):
    note: NotRequired[Annotated[int, FieldMeta(error_message="Which?")]]


@pytest.mark.parametrize("spec", [Row[int], Other[date, int], LastRow, IntRow, OwnRow])
def test_generic_class(spec: Any) -> None:
    form = [("id", "1"), ("note", "2"), ("checked", "3"), ("many", "4"), ("many", "5")]
    form += [("other", "2027-01-02")] if spec in (Other[date, int], LastRow) else []
    form += [("title", "7")] if spec is IntRow else []
    parser: Any = Parser[spec]
    result = parser(FormData(cast(Any, form))).validate()
    assert result.pop("other", None) in (None, date(2027, 1, 2))
    assert result.pop("title", "7") == "7"
    assert result == {"id": 1, "note": 2, "checked": 3, "many": [4, 5]}
    wrong = FormData({"id": "x", "note": "x", "checked": "", "title": ""})
    with pytest.raises(ValidationError) as error:
        parser(wrong).validate()
    note = "Which?" if spec is OwnRow else "Enter a whole number."
    assert error.value.errors == {"id": "Enter a whole number.", "note": note}
    with pytest.raises(ValidationError):
        parser(FormData({})).validate()


def test_value_is_not_in_the_error() -> None:
    class Login(Attrs):
        password: Annotated[bytes, lambda text: text]

    with pytest.raises(ValidationError) as error:
        Parser[Login](FormData({"password": "hunter2"})).validate()
    assert "hunter2" not in "".join([str(error.value), *error.value.errors.values()])


def test_typeguard_is_not_needed() -> None:
    code = """
import sys
from starlette.datastructures import FormData
from ludic.attrs import Attrs
from ludic.web.parsers import Parser, ValidationError

class Contact(Attrs):
    age: int

try:
    Parser[Contact](FormData()).validate()
except ValidationError:
    assert "typeguard" not in sys.modules
else:
    raise AssertionError
"""
    subprocess.run([sys.executable, "-c", code], check=True)  # noqa: S603
