"""A function in a type runs with what it asks for, or the developer gets an error."""

import json
import sys
import warnings
from collections import deque
from collections.abc import (
    Callable,
    Collection,
    Hashable,
    Iterable,
    Iterator,
    MutableSet,
    Sequence,
    Set,
)
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum, IntEnum
from functools import partial, wraps
from io import BytesIO
from typing import (
    TYPE_CHECKING,
    Annotated,
    Any,
    Literal,
    NamedTuple,
    Never,
    NotRequired,
    Protocol,
    Self,
    TypedDict,
    override,
)

import pytest
from fastapi import UploadFile as FastAPIUploadFile
from starlette.datastructures import FormData, UploadFile
from starlette.testclient import TestClient

from ludic.annotations import FunctionError, has_type, read_field
from ludic.base import BaseElement
from ludic.catalog.forms import FieldMeta, create_fields
from ludic.catalog.tables import ColumnMeta
from ludic.checks import FunctionResultWarning, check_attributes
from ludic.html import p
from ludic.web import LudicApp
from ludic.web.parsers import ListParser, Parser, ValidationError, not_empty

if TYPE_CHECKING:
    type Session = Any

ABOVE = "Enter a number above 0."
VALID = "Enter a valid value."
WHOLE = "Enter a whole number."
MISSING: Any = object()
create_spec: Any = TypedDict


def read(annotation: Any, *values: Any, is_list: bool = False) -> Any:
    """Send a field with values and get it from the validated form."""
    spec: Any = create_spec("spec", {"x": annotation, "other": str})
    if is_list:
        items = [("x:_index:0", value) for value in values]
        form = FormData([("other:_index:0", ""), *items])
        return ListParser[spec](form).validate()[0].get("x", MISSING)
    form = FormData([("other", ""), *(("x", value) for value in values)])
    return Parser[spec](form).validate().get("x", MISSING)


def get_error(annotation: Any, *values: Any, is_list: bool = False) -> str:
    with pytest.raises(ValidationError) as error:
        read(annotation, *values, is_list=is_list)
    return error.value.errors.get("x", error.value.detail)


def ask(annotation: Any, query: str) -> str:
    """Get what a handler with the parameter answers, without the element."""

    def show(x: Any) -> p:
        return p(repr(x))

    show.__annotations__["x"] = annotation
    app = LudicApp()
    app.get("/")(show)
    text: str = TestClient(app).get(f"/?{query}").text
    return text.removeprefix("<p>").removesuffix("</p>")


calls: list[Any] = []


@pytest.fixture(autouse=True)
def forget_calls() -> None:
    calls.clear()


def positive(value: int) -> int:
    calls.append(value)
    if value < 1:
        raise ValidationError(ABOVE)
    return value


def double(value: int) -> int:
    calls.append(value)
    return value * 2


# 1. What a function returns is finished


class Line(TypedDict):
    name: str
    price: Annotated[int, double]


class Node(TypedDict):
    nodes: NotRequired[list[Node]]
    line: NotRequired[Line]


class Pair(NamedTuple):
    first: Annotated[int, double]


@dataclass
class Page[T]:
    items: list[T]


class Box[T](TypedDict):
    value: T


LINE = {"name": "Bread", "price": 490}
NUMBER: Any = Annotated[int, double]
META: Any = Annotated[int, FieldMeta(parser=double)]
"""It has no hash."""


@pytest.mark.parametrize("is_list", [False, True])
def test_returned_value_is_finished(is_list: bool) -> None:
    def cents(text: str) -> int:
        calls.append(text)
        return round(float(text) * 100)

    class Row(TypedDict):
        name: str
        price: Annotated[int, cents]

    def read_lines(text: str) -> list[Row]:
        return [
            {"name": row["name"], "price": cents(row["price"])}
            for row in json.loads(text)
        ]

    text = '[{"name": "Bread", "price": "4.90"}]'
    for annotation in (
        Annotated[list[Row], read_lines],
        Annotated[list[Row], FieldMeta(parser=read_lines)],
        Annotated[list[Row] | None, read_lines],
    ):
        calls.clear()
        assert read(annotation, text, is_list=is_list) == [LINE]
        assert calls == ["4.90"]


RETURNED: list[tuple[Any, Any, Any]] = [
    (list[Line], [LINE], [{**LINE, "price": "490"}]),
    (Line, LINE, {**LINE, "is_admin": 1}),
    (list[NUMBER], [1], ["1"]),
    (dict[str, NUMBER | list[int]], {"a": [1], "b": 1}, {"a": "1"}),
    (dict[str, META], {"a": 1}, {"a": "x"}),
    (tuple[META, META], (1, 2), (1, 2, 3)),
    (Iterable[Annotated[str, str.lower]], ["A"], [1]),
    (deque[NUMBER], deque([1]), deque(["1"])),
    (Box[META], {"value": 1}, {"value": "x"}),
    (list[NUMBER | None], [1, None], [""]),
    (Line | list[Line], [LINE], [[LINE]]),
]


@pytest.mark.parametrize(("type_", "right", "wrong"), RETURNED)
def test_only_the_type_of_a_returned_value_is_checked(
    type_: Any, right: Any, wrong: Any
) -> None:
    for value in (right, wrong):

        def make(text: str, value: Any = value) -> Any:
            return value

        make.__annotations__["return"] = type_
        for annotation in (
            Annotated[type_, make],
            NotRequired[Annotated[type_, make]],
            Annotated[type_, make] | None,
        ):
            if value is right:
                assert read(annotation, "x") is right
            else:
                assert get_error(annotation, "x") in (VALID, WHOLE)
    assert not [call for call in calls if call != "x"]


def test_items_of_a_form_run_before_the_function() -> None:
    def few(value: list[int]) -> list[int]:
        assert value == [2, 4]
        return value

    def bare(value: list) -> Any:  # type: ignore[type-arg]
        return few(value)

    def split(value: list[str]) -> list[int]:
        return [int(x) for text in value for x in text.split(",")]

    def total(value: list[int]) -> int:
        return sum(value)

    for function in (few, bare):
        calls.clear()
        assert read(Annotated[list[NUMBER], function], "1", "2") == [2, 4]
        assert calls == [1, 2]
    calls.clear()
    assert read(Annotated[int, total], "1", "2") == 3
    # This one takes the texts and says what it returns, so nothing runs after it
    assert read(Annotated[list[NUMBER], split], "1,2", "3") == [1, 2, 3]
    assert calls == []


def loads(text: str) -> Any:
    return json.loads(text)


def loads_late(text: Any) -> Any:
    return json.loads(text)


loads_late.__annotations__ = {"text": "str", "return": "Any"}


def many_texts(value: list[str]) -> Any:
    return value


@pytest.mark.parametrize(
    ("annotation", "function", "place"),
    [
        (Annotated[list[Line], json.loads], "json.loads", "'price' of "),
        (Annotated[Line, loads], ".loads", "'price' of "),
        (Annotated[Line, loads_late], ".loads_late", "'price' of "),
        (Annotated[Line, lambda text: text], "<lambda>", "'price' of "),
        (Annotated[Line, FieldMeta(parser=json.loads)], "json.loads", "'price' of "),
        (Annotated[Line, json.loads] | None, "json.loads", "'price' of "),
        (NotRequired[Annotated[Line, json.loads]], "json.loads", "'price' of "),
        (Annotated[Line, json.loads] | str, "json.loads", "'price' of "),
        (list[Annotated[Line, json.loads]], "json.loads", "'price' of "),
        (Annotated[Node, json.loads], "json.loads", "'price' of "),
        (Annotated[Line | dict[str, int], json.loads], "json.loads", "'price' of "),
        (Annotated[Pair, lambda text: Pair(1)], "<lambda>", "'first' of "),
        (Annotated[Page[NUMBER], Page], "Page", "Page[...]"),
        (Annotated[Box[META], json.loads], "json.loads", "'value' of "),
        (Annotated[list[NUMBER], sorted], "sorted", "double in list[...]"),
        (Annotated[list[NUMBER], many_texts], "many_texts", "double in list[...]"),
        (Annotated[dict[str, META], json.loads], "json.loads", "double in dict[...]"),
        (Annotated[tuple[META, META], json.loads], "json.loads", "in tuple[...]"),
        (Annotated[dict[str, list[META]], json.loads], "json.loads", "in list[...]"),
        (
            Annotated[dict[str, NUMBER | list[int]], json.loads],
            "json.loads",
            "double in dict[...]",
        ),
        (Annotated[list[NUMBER | Line], json.loads], "json.loads", "in list[...]"),
    ],
)
def test_function_that_would_not_run(
    annotation: Any, function: str, place: str
) -> None:
    for text in ("", "5", '[{"name": "a", "price": 1}]'):
        with pytest.raises(FunctionError) as error:
            read(annotation, text)
        before, after = str(error.value).split(
            " does not say that it returns the type of the field, and "
        )
        assert before.endswith(function)
        assert place in after.partition(" does not run for it.")[0]
        assert "def read_lines(text: str) -> list[Line]" in after
    spec: Any = create_spec("spec", {"x": annotation, "other": str})
    with pytest.raises(FunctionError):  # Also if nobody sent the field
        Parser[spec](FormData([("other", "")])).validate()


class Plain(TypedDict):
    name: str
    price: int


type AnyJson = dict[str, AnyJson] | list[AnyJson] | str | int
type Tree = dict[str, Tree] | list[Tree] | Annotated[int, double]
LINES: Any = list[Line]
NUMBERS: Any = list[NUMBER]


def returns(annotation: Any) -> Any:
    def load(text: str) -> Any:
        return json.loads(text)

    load.__annotations__["return"] = annotation
    return load


def test_return_type_that_does_not_know_the_functions() -> None:
    def generic[T](text: str, default: T | None = None) -> T:
        result: T = json.loads(text)
        return result

    general: list[Any] = [dict, list, object, dict[str, Any], list[dict[str, Any]]]
    general += [Any | None, list[Plain], Plain | None, AnyJson, Sequence[object]]
    general += [dict[Literal["name"], Any], "dict[str, Any]", "list[Plain]", None]
    for function in (generic, *map(returns, general)):
        for annotation in (
            Annotated[Line, function],
            Annotated[list[Line], function],
            Annotated[Line | None, FieldMeta(parser=function)],
            Annotated[list[Tree], function],
        ):
            with pytest.raises(FunctionError, match=r"-> list\[Line\]"):
                read(annotation, "[]")
    for type_ in (list[str], list[int | str], tuple[int], Sequence[int], list):
        with pytest.raises(FunctionError):
            read(Annotated[NUMBERS, returns(type_)], "[]")


def test_return_type_that_knows_the_functions() -> None:
    result = [LINE]
    text = json.dumps(result)
    known: list[Any] = [LINES, LINES | None, Sequence[Line], "list[Line]"]
    known += [list["Line"], list[Annotated[Line, "One"]]]
    for type_ in known:
        assert read(Annotated[LINES, returns(type_)], text) == result
    # The same type for type checkers, for which the functions are only comments
    for type_, other, value in (
        (NUMBERS, list[int], [1]),
        (NUMBERS, list[int] | None, [1]),
        (dict[str, NUMBER | list[META]], dict[str, int | list[int]], {"a": [1]}),
        (Box[META], Box[int], {"value": 1}),
        (list[Tree], list[Tree], [{"a": [1]}]),
    ):
        assert read(Annotated[type_, returns(other)], json.dumps(value)) == value
    assert calls == []


def test_method_that_returns_its_class() -> None:
    @dataclass
    class Order:
        price: Annotated[int, double]

        @classmethod
        def load(cls, text: str) -> Self:
            return cls(**json.loads(text))

    assert read(Annotated[Order, Order.load], '{"price": 1}') == Order(1)


class Color(Enum):
    RED = "red"


class Level(IntEnum):
    LOW = 1


class Shape(Protocol):
    name: str


@dataclass
class Circle:
    name: str


INT = "returns int, and the field 'x' is"


@pytest.mark.parametrize(
    ("type_", "result", "message"),
    [
        (str, int, f"{INT} str. Write x: Annotated[int, load]"),
        (str | None, int, f"{INT} str. Write x: Annotated[int, load]"),
        (NotRequired[str], int, f"{INT} str. Write x: Annotated[int, load]"),
        (Decimal, int, f"{INT} Decimal. Write x: Annotated[int, load]"),
        (Color, int, f"{INT} Color. Write x: Annotated[int, load]"),
        (
            Literal["a"],
            int,
            f"{INT} typing.Literal['a']. Write x: Annotated[int, load]",
        ),
        (date | str, int, f"{INT} datetime.date | str. Write x: Annotated[int, load]"),
        (str, bool, "returns bool, and the field 'x' is str. Write x: "),
        (str, None, "returns None, and the field 'x' is str. Return the value."),
        (str, int | None, "returns int | None, and the field 'x' is str. Write x: "),
        (str, "int", f"{INT} str. Write x: Annotated[int, load]"),
        (
            list[int],
            dict[str, int],
            "returns dict[str, int], and the field 'x' is list",
        ),
        (list[str], str, "returns str, and the field 'x' is list[str]. Write x: "),
        (dict[str, int], list[int], "returns list[int], and the field 'x' is dict"),
        (Plain, str, "returns str, and the field 'x' is Plain. Write x: "),
        (UploadFile, str, "returns str, and the field 'x' is UploadFile. Write x: "),
        (int, date, "returns date, and the field 'x' is int. Write x: "),
    ],
)
def test_return_type_that_the_field_can_never_be(
    type_: Any, result: Any, message: str
) -> None:
    for function in (returns(result), FieldMeta(parser=returns(result))):
        for value in ("", "1"):
            with pytest.raises(FunctionError) as error:
                read(Annotated[type_, function], value)
            assert str(error.value).startswith(f"load() {message}")


def test_other_functions_that_never_fit() -> None:
    for annotation, message in (
        (
            Annotated[int, double, str.strip, returns(date)],
            "[date, double, strip, load]",
        ),
        (list[Annotated[str, double]], "x: list[Annotated[int, double]]"),
        (Sequence[Annotated[str, double]], "x: list[Annotated[int, double]]"),
        (Annotated[str, int], "int() returns int, and the field 'x' is str."),
        (Annotated[str, Free], "Free() returns Free, and the field 'x' is str."),
    ):
        with pytest.raises(FunctionError) as error:
            read(annotation, "1")
        assert message in str(error.value)
    with pytest.raises(FunctionError, match="and the field 'x' is str"):
        ask(Annotated[str, double], "x=1")


@pytest.mark.parametrize(
    ("type_", "result", "value"),
    [
        *((float, int, 1), (int, float, 1), (int, bool, True), (bool, int, True)),
        *((date, str, "2027-01-02"), (Decimal, str, "1"), (int, str, "1")),
        *((Literal["a"], str, "a"), (Literal[1], str, "1"), (Color, str, "red")),
        *((Level, int, "1"), (Literal[1], int, 1), (Color, Color, Color.RED)),
        *((date, datetime, datetime(2027, 1, 2)), (datetime, date, datetime.max)),
        *((Plain, dict, {"name": "a", "price": 1}), (Plain, dict[str, Any], LINE)),
        *((list[int], list, [1]), (list[int], Sequence[int], [1])),
        *((str, object, "a"), (str, Any, "a"), (str, int | str, "a")),
        *(
            (int | str, int, 1),
            (int | None, None, None),
            (int | None, str | None, None),
        ),
        *(
            (str, "Missing", "a"),
            (str, Iterable[str], "a"),
            (Circle, Shape, Circle("a")),
        ),
        *((bytes, bytearray, b"a"), (str, Hashable, "a"), (int, "int", 1)),
    ],
)
def test_return_type_that_can_fit(type_: Any, result: Any, value: Any) -> None:
    def load(text: str) -> Any:
        return value

    load.__annotations__["return"] = result
    read(Annotated[type_, load], "x")


def test_union_reads_the_next_type() -> None:
    assert read(Annotated[str, double] | str, "1") == "1"


@pytest.fixture
def checks() -> Iterator[None]:
    was_enabled = BaseElement._init_element.__name__ == "_init_checked"
    check_attributes()
    yield
    check_attributes(was_enabled)


def test_warning_about_another_type_than_the_field(checks: None) -> None:
    def make(value: Any) -> Any:
        return lambda text: value

    wrong: list[Any] = [
        *(
            (str, 5, "int"),
            (int, 1.0, "float"),
            (bool, 1, "int"),
            (list[str], (), "tuple"),
        ),
        *(
            (datetime, date(2027, 1, 2), "date"),
            (Literal["a"], 5, "int"),
            (Plain, [], "list"),
        ),
        *((list[int], "1", "str"), (int | None, 1.5, "float"), (Level, 1, "int")),
    ]
    for type_, value, name in wrong:
        with pytest.warns(FunctionResultWarning) as caught:
            get_error(Annotated[type_, make(value)], "x")
        text = str(caught[0].message)
        assert text.startswith(f"<lambda>() returned {name}, and the field 'x' is ")
        assert caught[0].filename == __file__
    with pytest.warns(FunctionResultWarning, match="<lambda>"):
        get_error(list[Annotated[str, make(5)]], "a")
    with pytest.warns(FunctionResultWarning, match="<lambda>"):
        get_error(Annotated[str, make(5)], "a", is_list=True)


def test_no_warning_for_a_mistake_of_the_visitor(checks: None) -> None:
    for annotation, value in (
        (Annotated[Literal["a", "b"], str.strip], " c "),
        (Annotated[int, str.strip], " x "),
        (Annotated[Color, str.strip], "blue"),
        (Annotated[Literal[1, 2], int], "3"),
        (Annotated[str, lambda text: None], "x"),
        (Annotated[list[int], json.loads], '["x"]'),
        (Annotated[Plain, json.loads], "{}"),
        (Annotated[int, double], "x"),
        (Annotated[int, positive], "-1"),
        (int, "x"),
    ):
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            assert get_error(annotation, value)
    check_attributes(False)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert get_error(Annotated[str, lambda text: 5], "x") == VALID


def test_parameter_with_a_function_that_would_not_run() -> None:
    for annotation in (Annotated[list[NUMBER], sorted], Annotated[int, double] | Line):
        with pytest.raises(FunctionError):
            ask(annotation, "x=5")


def test_function_after_one_that_says_nothing() -> None:
    def few(value: list[Line]) -> list[Line]:
        return value[:1]

    def make(value: Any) -> list[Line]:
        return [{"name": x["name"], "price": double(x["price"])} for x in value]

    # Nobody ran the functions for the rows that ``few`` gets
    with pytest.raises(FunctionError, match="json.loads does not say"):
        read(Annotated[list[Line], json.loads, few], "[]")
    text = json.dumps([LINE])
    result = [{**LINE, "price": 980}]
    assert read(Annotated[list[Line], json.loads, make], text) == result
    assert read(Annotated[list[Line], json.loads, make, few], text) == result


def test_types_that_only_type_checkers_know() -> None:
    def make(text: str) -> Session:
        return [LINE]

    def make_many(text: str) -> list[Session]:
        return [LINE]

    @dataclass
    class Unknown:
        session: Session

    for function in (make, make_many):
        assert read(Annotated[list[Line], function], "x") == [LINE]
    assert read(Annotated[Unknown, Unknown], "x").session == "x"


def test_class_that_makes_itself() -> None:
    @dataclass
    class Price:
        amount: Annotated[str, double]

    assert read(Annotated[Price, Price], "x").amount == "x"
    with pytest.raises(FunctionError, match="Price does not say that it returns"):
        read(Annotated[Line | Price, Price], "x")


def test_second_function_does_not_get_another_type() -> None:
    def label(value: int) -> str:
        return f"No. {value}"

    for annotation in (Annotated[str, json.loads, label], Annotated[Any, loads, label]):
        assert read(annotation, "1") == "No. 1"
        assert read(annotation, '"1"') == "No. 1"
        for text in ("[1]", '{"a": 1}', "1.5", "null", '"x"'):
            assert get_error(annotation, text) == VALID


# An empty field


def test_function_that_takes_none_for_an_empty_field() -> None:
    today = date(2026, 12, 30)

    def or_today(value: date | None) -> date:
        calls.append(value)
        return value or today

    select = FieldMeta(kind="select", options=["2026-01-05"], parser=or_today)
    for function in (or_today, FieldMeta(parser=or_today), select):
        for annotation in (
            Annotated[date, function],
            Annotated[date | None, function],
            Annotated[date, function] | None,
            NotRequired[Annotated[date, function]],
            Annotated[date, function] | int,
        ):
            for is_list in (False, True):
                calls.clear()
                assert read(annotation, "", is_list=is_list) == today
                assert calls == [None]
                assert read(annotation, "2026-01-05", is_list=is_list).month == 1
                assert get_error(annotation, "x", is_list=is_list)
    assert read(list[Annotated[date, or_today]], "", "2026-01-05")[0] == today
    # A field that is missing is still an error
    assert get_error(Annotated[date | None, or_today]) == "Enter a date."
    assert ask(Annotated[date, or_today], "x=2026-01-05") == repr(date(2026, 1, 5))


def test_none_for_the_other_types() -> None:
    def show(value: Any) -> str:
        return repr(value)

    file = UploadFile(BytesIO(), filename="")
    for type_, sent, expected in (
        (str | None, "", "None"),
        (str | None, " ", "' '"),
        (bool | None, "", "None"),
        (UploadFile | None, file, "None"),
        (int | str | None, "", "''"),
        (Literal["", "a"] | None, "", "''"),
        (Any, "", "''"),
        (Any | None, "", "''"),
        (int | None, " ", "None"),
    ):
        show.__annotations__["value"] = type_
        assert read(Annotated[str, show], sent) == expected
    show.__annotations__["value"] = list[int] | None
    assert read(Annotated[str | None, show]) == "None"
    assert read(Annotated[str, show]) == "[]"


def test_empty_item_does_not_empty_the_list() -> None:
    def few(value: list[int | None]) -> list[int | None]:
        return value

    item: Any = Annotated[int, positive] | None
    for annotation in (list[item], Annotated[list[item], few]):
        for outer in (annotation, NotRequired[annotation], annotation | None):
            assert get_error(outer, "", "1") == WHOLE


# Files


@pytest.mark.parametrize("is_list", [False, True])
def test_file_is_not_a_text(is_list: bool) -> None:
    file = UploadFile(BytesIO(b"x"), filename="a.txt")
    for annotation in (
        *(str, str | None, NotRequired[str], int, bool, int | str),
        *(Annotated[str, FieldMeta()], Annotated[str, FieldMeta(kind="textarea")]),
        *(Annotated[str, ColumnMeta()], Annotated[str, ColumnMeta(kind=FieldMeta())]),
        *(Annotated[bool, FieldMeta(kind="checkbox")], Annotated[str, str.strip]),
        *(Annotated[Any, not_empty], Annotated[int, positive]),
        *(Annotated[str, not_empty] | str, Annotated[int, positive] | str),
        *(list[str], Annotated[list[str], many_texts], Annotated[Any, many_texts]),
    ):
        assert get_error(annotation, file, is_list=is_list)
    assert calls == []


def test_file_in_a_union() -> None:
    file = UploadFile(BytesIO(b"x"), filename="a.txt")
    empty = UploadFile(BytesIO(), filename="")
    union: Any
    for union in (UploadFile | str, str | UploadFile, FastAPIUploadFile | str):
        assert read(union, file) is file
        assert read(union, "a") == "a"
        assert read(union | None, empty) is None
        assert read(NotRequired[union], empty) is MISSING
        assert get_error(union, empty)
        assert read(list[union], file, "a", empty) == [file, "a"]


# Values that take long, or were an error 500


class And(TypedDict):
    op: Literal["and"]
    parts: list[Condition]


class Or(TypedDict):
    op: Literal["or"]
    parts: list[Condition]


class LateAnd(TypedDict):
    parts: list[Late]
    op: Literal["and"]


class LateOr(TypedDict):
    parts: list[Late]
    op: Literal["or"]


class Same(TypedDict):
    op: str
    parts: list[Alike]


class AlsoSame(TypedDict):
    op: str
    parts: list[Alike]


type Condition = And | Or | int
type Late = LateAnd | LateOr | int
type Alike = Same | AlsoSame | int


@pytest.mark.parametrize("type_", [Condition, Late, Alike])
def test_unions_that_contain_themselves(type_: Any) -> None:
    checked: list[Any] = []

    class Counted(int):
        @property  # type: ignore[misc]
        def __class__(self) -> Any:
            checked.append(self)
            return int

    for leaf, is_right in ((Counted(1), True), ("x", False)):
        value: Any = leaf
        for _ in range(40):
            value = {"op": "or", "parts": [value]}
        annotation = Annotated[type_, lambda text, value=value: value]
        if is_right:
            assert read(annotation, "x") is value
        else:
            assert get_error(annotation, "x") == VALID
    assert len(checked) < 10


def test_same_value_for_two_unions() -> None:
    numbers: Any = [1]
    value = {"a": numbers, "b": numbers}
    for a, b, is_right in (
        (list[int] | None, list[int] | str, True),
        (list[int] | str, list[str] | str, False),
        (list[int | str], list[str | bytes], False),
    ):
        spec: Any = create_spec("spec", {"a": a, "b": b})
        annotation = Annotated[spec, lambda text: value]
        if is_right:
            assert read(annotation, "x") == value
        else:
            assert get_error(annotation, "x") == VALID


def test_message_for_metadata_without_a_hash() -> None:
    label = FieldMeta(label="x")
    for type_, wrong in (
        (dict[str, Annotated[int, label]], '{"a": "x"}'),
        (tuple[Annotated[int, label], Annotated[int, label]], "[1, 2]"),
        (Box[Annotated[int, label]], '{"value": "x"}'),
        (list[dict[str, Annotated[int, label]]], '[{"a": "x"}]'),
        (dict[str, Annotated[int, label]] | int, '{"a": "x"}'),
    ):
        annotation: Any = Annotated[type_, json.loads]
        for text in (wrong, "no json"):
            assert get_error(annotation, text) == VALID
            assert get_error(annotation, text, is_list=True) == VALID
        assert get_error(annotation, "") == "Fill in this field."
        assert read(annotation | None, "null") is None
    assert read(Annotated[Box[Annotated[int, label]], json.loads], '{"value": 1}')


def test_function_of_the_identifier_runs_once_for_a_row() -> None:
    spec: Any = create_spec("spec", {"id": NUMBER, "a": str, "b": str})
    rows = [("a:id:1", "x"), ("id:id:1", "1"), ("b:id:1", "y"), ("a:id:2", "x")]
    result = ListParser[spec](FormData([*rows, ("b:id:2", "y")])).validate()
    assert [row["id"] for row in result] == [2, 4]
    assert calls == [1, 2]
    # Another number than the one in the name
    result = ListParser[spec](FormData([*rows[::2], ("id:id:1", "5")])).validate()
    assert [row["id"] for row in result] == [10]
    # The row is there already, but not with this name
    form = FormData([("a:_index:1", "x"), ("b:_index:1", "y"), ("id:id:1", "1")])
    result = ListParser[spec](form).validate()
    assert [row["id"] for row in result] == [2]


# 2. One rule for every union

TEXT = str | int


@pytest.mark.parametrize(
    ("annotation", "values"),
    [
        (int | str, {"5": 5, "a": "a", "": ""}),
        (TEXT, {"5": "5", "a": "a"}),
        (Literal["all"] | int, {"all": "all", "5": 5}),
        (int | float, {"5": 5, "5.5": 5.5}),
        (date | int, {"2027-01-02": date(2027, 1, 2), "5": 5}),
        (dict[str, int] | int, {"5": 5}),
        (Annotated[int, "A number"] | str, {"5": 5, "a": "a"}),
        (Annotated[int | str, str.strip], {" 5 ": 5, " a ": "a"}),
        (Annotated[int | str, FieldMeta()], {"5": 5}),
    ],
)
def test_first_type_that_takes_the_text(
    annotation: Any, values: dict[str, Any]
) -> None:
    for text, expected in values.items():
        for result in (
            read(annotation, text),
            read(annotation, text, is_list=True),
            read(annotation | None, text),
            # ``typing`` has one object for both orders of the types in a union
            read(NotRequired[annotation], text) if annotation is not TEXT else text,
            *read(list[annotation], text),
        ):
            assert (result, type(result)) == (expected, type(expected))
        if text:
            assert ask(annotation, f"x={text}") == p(repr(expected)).to_html()[3:-4]


def test_union_and_an_empty_text() -> None:
    union = int | date
    assert get_error(union, "x") == VALID
    assert get_error(union, "") == "Fill in this field."
    assert read(union | None, "") is None
    assert read(NotRequired[union], "") is MISSING
    assert get_error(union | None, "x") == VALID


# 3. Every collection has all values


@pytest.mark.parametrize(
    ("type_", "expected"),
    [
        (Sequence[int], [1, 2]),
        (Collection[int], [1, 2]),
        (Iterable[int], [1, 2]),
        (list[int], [1, 2]),
        (set[int], {1, 2}),
        (Set[int], {1, 2}),
        (MutableSet[int], {1, 2}),
        (frozenset[int], frozenset((1, 2))),
        (tuple[int, ...], (1, 2)),
        (Sequence[str], ["1", "2"]),
        (set[Annotated[int, double]], {2, 4}),
    ],
)
def test_all_values_of_a_collection(type_: Any, expected: Any) -> None:
    def keep(value: Any) -> Any:
        return value

    keep.__annotations__["value"] = type_
    empty = type(expected)()
    for annotation in (type_, Annotated[type_, FieldMeta(kind="select")]):
        assert read(annotation, "1", "2") == expected
        assert read(annotation) == empty
        assert ask(annotation, "x=1&x=2") == repr(expected)
        assert ask(annotation, "") == repr(empty)
    if "double" not in repr(type_):
        assert read(Annotated[type_, keep], "1", "2") == expected
        assert ask(Annotated[type_, keep], "x=1&x=2") == repr(expected)
    # Such a form has only one value with each name
    assert get_error(type_, "1", is_list=True)


def test_function_that_takes_a_collection_of_any_items() -> None:
    def count(value: Any) -> int:
        return len(value) if isinstance(value, list | tuple | set) else -1

    for type_ in (Sequence, Iterable, set, tuple, list, "Sequence[str]"):
        count.__annotations__["value"] = type_
        assert read(Annotated[int, count], "ab", "c") == 2


def test_wrong_value_in_a_collection() -> None:
    for type_ in (Sequence[int], set[int], tuple[int, ...]):
        assert get_error(type_, "1", "x") == "Enter a whole number."


@pytest.mark.parametrize("type_", [UploadFile, FastAPIUploadFile])
def test_files_in_a_collection(type_: Any) -> None:
    files = [UploadFile(BytesIO(), filename=name) for name in ("a", "", "b")]
    assert read(Sequence[type_], *files) == [files[0], files[2]]
    assert read(tuple[type_, ...], *files) == (files[0], files[2])
    assert read(set[type_], *files) == {files[0], files[2]}


def test_select_with_more_values() -> None:
    for type_ in (Sequence[str], set[str], tuple[str, ...]):
        meta = FieldMeta(kind="select", options=["a", "b", "c"])
        spec: Any = create_spec("spec", {"x": Annotated[type_, meta]})
        form = FormData([("x", "a"), ("x", "c")])
        (field,) = create_fields(form, spec=spec)
        assert field.to_html().count(' selected="') == 2


# 4. Only the first parameter matters


def free(room: int, session: Session | None = None) -> bool:
    return room == 13


def free_text(room: Any, session: Any = None) -> Any:
    return room == 13


free_text.__annotations__ = {"room": "int", "session": "Session", "return": "Session"}


class Free:
    def __init__(self, room: int = 0, session: Session | None = None) -> None:
        self.room = room

    def check(self, room: int, session: Session | None = None) -> bool:
        return room == 13

    def __call__(self, room: Any, session: Any = None) -> Any:
        return room == 13


Free.__call__.__annotations__ = free_text.__annotations__


def logged(function: Callable[..., Any]) -> Any:
    @wraps(function)
    def run(*args: Any) -> Any:
        return function(*args)

    return run


@pytest.mark.parametrize(
    "function",
    [
        *(free, free_text, Free(), Free().check, logged(free), logged(free_text)),
        *(partial(free, session=1), partial(free_text), partial(logged(free_text))),
    ],
)
def test_other_parameters_do_not_matter(function: Any) -> None:
    assert read(Annotated[bool, function], "13") is True
    assert read(Annotated[bool, function], "14") is False


def test_class_whose_parameter_is_a_number() -> None:
    assert read(Annotated[Free, Free], "13").room == 13


# 5. A column with two functions


def test_both_functions_of_a_column() -> None:
    def shorten(value: str) -> int:
        return len(value)

    class Own(FieldMeta):
        @override
        def parse(self, value: str) -> int:
            return len(value)

    for kind in (FieldMeta(parser=shorten), Own()):
        meta = ColumnMeta(kind=kind, parser=double)
        for is_list in (False, True):
            assert read(Annotated[int, meta], "0123", is_list=is_list) == 8
        assert meta("0123") == 8


# 6. A list in a union with functions


def test_type_that_a_text_cannot_be_in_a_union_with_functions() -> None:
    def few(value: list[int]) -> list[int]:
        return value[:3]

    strip: Any = Annotated[str, str.strip]
    type_: Any
    for type_, name in (
        (list[int], "list"),
        (Annotated[list[int], few], "list"),
        (Sequence[str], "Sequence"),
        (dict[str, int], "dict"),
        (tuple[int, int], "tuple"),
        (Line, "Line"),
        (Free, "Free"),
    ):
        for annotation in (
            type_ | strip,
            strip | type_,
            strip | type_ | None,
            Annotated[type_ | strip, json.loads],
            list[strip | type_],
        ):
            with pytest.raises(FunctionError, match=rf"cannot be a [\w.]*{name}\."):
                read(annotation, "1", "2")
    for type_ in (str, int, bool, Any, UploadFile, Literal["a"], date, int | str):
        assert read(strip | type_, " a ") == "a"
    # A type with its own function is fine, and so is one function for all of them
    assert read(Annotated[list[int], json.loads] | strip, "[1]") == [1]
    assert read(Annotated[list[int], json.loads] | strip, " a ") == "a"

    def keep(value: list[str]) -> list[str]:
        return value

    assert read(Annotated[list[str] | str, keep], "1", "2") == ["1", "2"]


# 7. and 8. Types that accepted too much

type Json = dict[str, Json] | list[Json] | int


@pytest.mark.parametrize("depth", [300, 900, 20_000])
def test_deep_json(depth: int, request: pytest.FixtureRequest) -> None:
    request.addfinalizer(partial(sys.setrecursionlimit, sys.getrecursionlimit()))
    sys.setrecursionlimit(1000)  # The usual one, which a library can change
    text = "[" * depth + "]" * depth
    assert get_error(Annotated[Json, json.loads], text) == VALID
    assert ask(Annotated[Json, json.loads], f"x={text[:4000]}") == f"x: {VALID}"


class One(TypedDict):
    items: list[One | Two]
    one: int


class Two(TypedDict):
    items: list[One | Two]
    two: int


def test_time_for_json_grows_with_the_text_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    count = 0

    def read_and_count(annotation: Any) -> Any:
        nonlocal count
        count += 1
        return read_field(annotation)

    monkeypatch.setattr("ludic.annotations.read_field", read_and_count)
    deep: Any = {"items": [], "two": 1}
    for _ in range(100):
        deep = {"items": [deep], "two": 1}
    for type_, value in (
        (Json, [1] * 1000),
        (Json, [[]] * 1000),
        (list[int | str | None], [1, "a", None, 2.5] * 300),
        (list[One | Two], [{"items": [], "two": 1}] * 1000),
        (list[One | Two], [deep, {**deep, "two": "x"}]),
    ):
        count = 0
        has_type(value, type_)
        assert count < 20, type_
        known: dict[Any, Any] = {}
        has_type(value, type_, known)
        assert len(known) < 500, type_
    assert has_type([deep], list[One | Two])
    assert not has_type([deep, {**deep, "two": "x"}], list[One | Two])


def test_types_that_accepted_everything() -> None:
    assert read(Annotated[Iterable[int], json.loads], "[1]") == [1]
    wrong = get_error(Annotated[Iterable[int], json.loads], '["b"]')
    assert wrong == "Enter a whole number."
    assert get_error(Never, "a") == VALID
    # Nobody can look into it without taking its items away
    numbers = iter([1])
    assert read(Annotated[Iterable[int], lambda _: numbers], "x") is numbers


# 9. Parameters


type Itself[T] = T
type Maybe[T] = Itself[T] | None


def test_parameters_that_got_the_text() -> None:
    def show(value: Decimal | date) -> str:
        return type(value).__name__

    assert read(Annotated[str, show], "1.5") == "Decimal"
    assert read(Annotated[str, show], "2027-01-02") == "date"
    assert get_error(Annotated[str, show], "x") == VALID

    def same(value: Itself[int]) -> int:
        return double(value)

    def maybe(value: Maybe[int]) -> int:
        return double(value or 0)

    class Own(ColumnMeta):
        @override
        def __call__(self, value: int) -> int:
            return double(value)

    for function in (same, maybe, Own(), Own(parser=str.strip)):
        assert read(Annotated[int, function], "5") == 10
    assert read(Itself[Itself[int]], "5") == 5

    def to_minutes(value: float) -> int:
        return round(value * 60)

    assert read(Annotated[int, to_minutes], "1.5") == 90
    assert read(Annotated[int, to_minutes], "2") == 120
    assert get_error(Annotated[int, to_minutes], "x") == "Enter a whole number."


# 10. Functions that cannot run


async def slow(value: int) -> int:
    return value


def only_by_name(*, value: int) -> int:
    return value


def two(first: int, value: int) -> int:
    return value


class Slow:
    async def __call__(self, value: int) -> int:
        return value


@pytest.mark.parametrize(
    "function", [slow, Slow(), partial(slow), only_by_name, two, lambda: 1]
)
def test_function_that_cannot_run(function: Any) -> None:
    for annotation in (
        Annotated[int, function],
        Annotated[int, function] | None,
        Annotated[int, function] | str,
        Annotated[int, FieldMeta(parser=function)],
        list[Annotated[int, function]],
    ):
        for is_list in (False, True)[: 1 + (annotation is Annotated[int, function])]:
            with pytest.raises(TypeError, match=r"asynchronous|cannot get the value"):
                read(annotation, "5", is_list=is_list)
        with pytest.raises(TypeError, match=r"asynchronous|cannot get the value"):
            ask(annotation, "x=5")


def test_class_whose_objects_are_asynchronous() -> None:
    class Task(Slow):
        def __init__(self, number: int) -> None:
            self.number = number

    assert read(Annotated[Task, Task], "5").number == 5


def test_decorator_that_calls_by_name() -> None:
    @wraps(only_by_name)
    def by_name(value: str) -> int:
        return only_by_name(value=int(value))

    assert read(Annotated[int, by_name], "5") == 5


def test_own_method_of_the_field_reads_a_list() -> None:
    class Total(FieldMeta):
        @override
        def parse(self, value: list[int]) -> list[int]:
            return [sum(value)]

    assert read(Annotated[list[int], Total()], "1", "2") == [3]
