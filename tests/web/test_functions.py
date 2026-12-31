"""A function in an annotation gets what its first parameter says."""

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from enum import StrEnum
from functools import partial, wraps
from inspect import signature
from io import BytesIO
from typing import (
    TYPE_CHECKING,
    Annotated,
    Any,
    Literal,
    NewType,
    NotRequired,
    TypedDict,
    override,
)
from unittest.mock import patch

import pytest
from starlette.datastructures import FormData, UploadFile
from starlette.testclient import TestClient

from ludic.catalog.forms import FieldMeta
from ludic.catalog.tables import ColumnMeta
from ludic.html import p
from ludic.web import LudicApp
from ludic.web.parsers import ListParser, Parser, ValidationError

if TYPE_CHECKING:
    type Unknown = Any

MISSING: Any = object()
WHOLE = "Enter a whole number."
ABOVE = "Enter a number above 0."
VALID = "Enter a valid value."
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


def positive(value: int) -> int:
    if value < 1:
        raise ValidationError(ABOVE)
    return value


def positive_text(value: int) -> int:
    return positive(value)


# As with ``from __future__ import annotations``
positive_text.__annotations__ = {"value": "int", "return": "int"}


def positive_float(value: float) -> float:
    if value <= 0:
        raise ValidationError(ABOVE)
    return value


def positive_optional(value: int | None) -> int | None:
    return value and positive(value)


def any_number(value: int | Decimal) -> int | Decimal:
    if value <= 0:
        raise ValidationError(ABOVE)
    return value


def number[T: (int, float)](value: T) -> T:
    if value <= 0:
        raise ValidationError(ABOVE)
    return value


def at_least(minimum: int, value: int) -> int:
    if value < minimum:
        raise ValidationError(ABOVE)
    return value


def logged(function: Callable[..., Any]) -> Any:
    @wraps(function)
    def run(*args: Any) -> Any:
        return function(*args)

    return run


class Limits:
    def check(self, value: int) -> int:
        return positive(value)

    @classmethod
    def check_class(cls, value: int) -> int:
        return positive(value)

    @staticmethod
    def check_static(value: int) -> int:
        return positive(value)

    def __call__(self, value: int) -> int:
        return positive(value)


class WithoutHash(Limits):
    __hash__ = None  # type: ignore[assignment]


class PositiveMeta(FieldMeta):
    @override
    def parse(self, value: int) -> int:
        return positive(value)


type Count = int
Places = NewType("Places", int)


def positive_alias(value: Count) -> int:
    return positive(value)


def positive_new(value: Places) -> int:
    return positive(value)


@pytest.mark.parametrize("is_list", [False, True])
@pytest.mark.parametrize(
    "function",
    [
        positive,
        positive_text,
        positive_float,
        positive_optional,
        any_number,
        number,
        positive_alias,
        positive_new,
        logged(positive),
        logged(logged(positive_text)),
        partial(at_least, 1),
        partial(positive),
        partial(logged(positive_text)),
        logged(partial(positive_text)),
        Limits().check,
        Limits().check_class,
        Limits.check_static,
        Limits(),
        WithoutHash(),
        PositiveMeta(),
        FieldMeta(parser=positive),
        ColumnMeta(parser=positive),
        ColumnMeta(kind=FieldMeta(parser=positive)),
        ColumnMeta(kind=PositiveMeta()),
        ColumnMeta(kind=FieldMeta(), parser=positive),
    ],
)
def test_check_of_a_number(function: Any, is_list: bool) -> None:
    for annotation in (
        Annotated[int, function],
        Annotated[int, function] | None,
        NotRequired[Annotated[int, function]],
        Annotated[int, str.strip, function],
        Annotated[int, function, FieldMeta(label="Places")],
        Annotated[int, function] | Annotated[date, "A day"],
    ):
        assert read(annotation, "3", is_list=is_list) == 3
        assert type(read(annotation, "3", is_list=is_list)) is int
        assert get_error(annotation, "-3", is_list=is_list) == ABOVE
    for text in ("x", "3.5", ""):
        assert get_error(Annotated[int, function], text, is_list=is_list) == WHOLE
    assert read(Annotated[int, function] | None, "", is_list=is_list) is None
    assert read(NotRequired[Annotated[int, function]], "", is_list=is_list) is MISSING
    if not is_list:
        assert read(list[Annotated[int, function]], "1", "2") == [1, 2]
        assert get_error(list[Annotated[int, function]], "1", "-2") == ABOVE


def test_function_does_not_run_for_a_wrong_text() -> None:
    values: list[int] = []

    def remember(value: int) -> int:
        values.append(value)
        return value

    for text in ("x", "", " "):
        assert get_error(Annotated[int, remember], text) == WHOLE
        assert get_error(Annotated[int, remember] | None, "x") == WHOLE
        assert read(Annotated[int, remember] | None, "") is None
    assert values == []
    assert read(Annotated[int, remember, remember], "5") == 5
    assert values == [5, 5]


def get_text(value: str) -> int:
    return len(value)


def get_any(value: Any) -> int:
    return len(value)


def get_object(value: object) -> int:
    return len(str(value)) if isinstance(value, str) else -1


def get_union(value: str | int) -> int:
    return len(value) if isinstance(value, str) else -1


def get_type[T](value: T) -> int:
    return len(value) if isinstance(value, str) else -1


def get_unknown(value: Unknown) -> int:
    return len(value)


def get_wrong_text(value: Any) -> int:
    return len(value)


get_wrong_text.__annotations__["value"] = "1 +"


def get_all(*values: Any) -> int:
    return len(values[0])


def get_keyword(value: Any = "", *, other: int = 0) -> int:
    return len(value)


def test_text_for_everything_that_accepts_it() -> None:
    functions: tuple[Any, ...] = (
        *(get_text, get_any, get_object, get_union, get_type, get_unknown, len),
        *(get_wrong_text, get_all, get_keyword),
        *(lambda value: len(value), partial(get_text), logged(get_unknown)),
    )
    for function in functions:
        assert read(Annotated[int, function], "0123") == 4
        assert read(Annotated[int, FieldMeta(parser=function)], "0123") == 4
    assert read(Annotated[int, int], "5") == 5
    assert read(Annotated[str, str.strip], " a ") == "a"
    assert read(Annotated[date, date.fromisoformat], "2026-01-02") == date(2026, 1, 2)


class Price:
    def __init__(self, amount: Decimal) -> None:
        self.amount = amount


class Color(StrEnum):
    RED = "red"


def test_type_of_the_parameter_if_the_field_has_another() -> None:
    def make_price(value: Decimal) -> Price:
        return Price(value)

    def is_red(value: Color) -> bool:
        return value is Color.RED

    def read_switch(value: Literal["on", "off"]) -> bool:
        return value == "on"

    def read_wrong(value: Price) -> int:
        return len(value) if isinstance(value, str) else -1

    for function in (make_price, Price):
        assert read(Annotated[Price, function], "1.50").amount == Decimal("1.50")
        assert get_error(Annotated[Price, function], "x") == VALID
        assert read(Annotated[Price, function] | None, "") is None
        assert read(NotRequired[Annotated[Price, function]], "") is MISSING
    assert read(Annotated[bool, is_red], "red") is True
    assert get_error(Annotated[bool, is_red], "blue") == VALID
    assert read(Annotated[bool, read_switch], "off") is False
    assert get_error(Annotated[bool, read_switch], "x") == VALID
    # Nobody knows how to make a price here, so it is the text as before
    assert read(Annotated[int, read_wrong], "12") == 2


def test_value_that_is_not_a_text_any_more() -> None:
    def add(value: str) -> int:
        raise AssertionError(value)

    # The function before returned a number, and this one says that it takes a text
    assert get_error(Annotated[int, int, add], "5") == VALID

    def check_size(value: UploadFile) -> UploadFile:
        assert isinstance(value, UploadFile)
        return value

    file = UploadFile(BytesIO(), filename="a.txt")
    assert read(Annotated[UploadFile, check_size], file) is file

    def wrong(value: int) -> UploadFile:
        raise AssertionError(value)

    assert get_error(Annotated[UploadFile, wrong], file) == "Choose a file."


def must_agree(value: bool) -> bool:
    if not value:
        raise ValidationError("You have to agree.")
    return value


@pytest.mark.parametrize("is_list", [False, True])
def test_box_that_is_not_ticked(is_list: bool) -> None:
    def to_word(value: bool) -> str:
        return "yes" if value else "no"

    for meta in (must_agree, FieldMeta(kind="checkbox", parser=must_agree)):
        annotation = Annotated[bool, meta]
        assert read(annotation, "on", is_list=is_list) is True
        for values in ((), ("",), ("off",)):
            assert get_error(annotation, *values, is_list=is_list) == (
                "You have to agree."
            )
        assert read(annotation | None, is_list=is_list) is None
        assert read(annotation | None, "", is_list=is_list) is None
        assert read(NotRequired[annotation], is_list=is_list) is MISSING
    assert read(Annotated[str, to_word], is_list=is_list) == "no"
    assert read(Annotated[str, to_word], "on", is_list=is_list) == "yes"
    # A function that takes anything still says nothing about a missing box
    assert get_error(Annotated[bool, bool], is_list=is_list)


def test_all_values_of_a_list() -> None:
    calls: list[Any] = []

    def at_least_one(value: list[str]) -> list[str]:
        calls.append(value)
        if not value:
            raise ValidationError("Choose at least one.")
        return value

    def bare(value: list) -> list[str]:  # type: ignore[type-arg]
        return at_least_one(value)

    for function in (at_least_one, bare, FieldMeta(parser=at_least_one)):
        annotation = Annotated[list[str], function]
        calls.clear()
        assert read(annotation, "a", "b") == ["a", "b"]
        assert calls == [["a", "b"]]
        assert get_error(annotation) == "Choose at least one."
        calls.clear()
        assert read(annotation | None) is None
        assert read(NotRequired[annotation]) is MISSING
        assert calls == []
        spec: Any = create_spec("spec", {"x": annotation})
        form = FormData([("x", "a"), ("x", "b")])
        assert Parser[spec](form).parse() == {"x": ["a", "b"]}
    assert read(Annotated[list[str], at_least_one], "a", is_list=True) == ["a"]


def test_types_of_a_list() -> None:
    def total(value: list[int]) -> int:
        return sum(value)

    def unique(value: list[str]) -> set[str]:
        return {*value}

    def small(value: list[int]) -> list[int]:
        if sum(value) > 9:
            raise ValidationError("Too many.")
        return value

    def names(value: list[UploadFile]) -> list[str]:
        return [file.filename or "" for file in value]

    def split(value: list[str]) -> list[int]:
        return [int(x) for text in value for x in text.split(",")]

    assert read(Annotated[list[int], split], "1,2", "3") == [1, 2, 3]
    assert read(Annotated[int, total], "1", "2") == 3
    assert read(Annotated[int, total]) == 0
    assert read(Annotated[set[str], unique], "a", "b", "a") == {"a", "b"}
    assert read(Annotated[list[int], small, sorted], "2", "1") == [1, 2]
    assert get_error(Annotated[list[int], small], "9", "1") == "Too many."
    assert get_error(Annotated[list[int], small], "9", "x") == WHOLE
    items = Annotated[list[Annotated[int, positive]], small]
    assert read(items, "2", "1") == [2, 1]
    assert get_error(items, "2", "-1") == ABOVE
    files = [UploadFile(BytesIO(), filename=name) for name in ("a", "", "b")]
    assert read(Annotated[list[str], names], *files) == ["a", "b"]
    # A function that takes a text gets only one, as before
    assert read(Annotated[list[str], str.split], "a b") == ["a", "b"]


def at_least_one(value: list[str]) -> list[str]:
    if not value:
        raise ValidationError("Choose at least one.")
    return value


def test_values_from_the_address() -> None:
    app = LudicApp()

    @app.get("/default")
    def default(page: Annotated[int, positive] = 1) -> p:
        return p(repr(page))

    @app.get("/required")
    def required(page: Annotated[int, FieldMeta(parser=positive)]) -> p:
        return p(repr(page))

    @app.get("/union")
    def union(page: Annotated[int, positive] | Annotated[date, "A day"]) -> p:
        return p(repr(page))

    @app.get("/tags")
    def tags(tag: Annotated[list[str], at_least_one]) -> p:
        return p("-".join(tag))

    @app.get("/maybe")
    def maybe(tag: Annotated[list[str], at_least_one] | None = None) -> p:
        return p(repr(tag))

    @app.get("/agree")
    def agree(agree: Annotated[bool, must_agree]) -> p:
        return p(repr(agree))

    client = TestClient(app)
    for path in ("/default", "/required", "/union"):
        assert client.get(f"{path}?page=3").text == "<p>3</p>"
        response = client.get(f"{path}?page=-3")
        assert (response.status_code, response.text) == (400, f"page: {ABOVE}")
    assert client.get("/default").text == client.get("/default?page=").text
    assert client.get("/default").text == "<p>1</p>"
    assert client.get("/default?page=x").text == f"page: {WHOLE}"
    assert client.get("/required").text == f"page: {WHOLE}"
    assert client.get("/tags?tag=a&tag=b").text == "<p>a-b</p>"
    assert client.get("/tags").text == "tag: Choose at least one."
    assert client.get("/maybe").text == "<p>None</p>"
    assert client.get("/agree?agree=on").text == "<p>True</p>"
    assert client.get("/agree").text == "agree: You have to agree."


def test_function_is_read_once() -> None:
    def check(value: int) -> int:
        return positive(value)

    metas = (check, Limits(), PositiveMeta(), Limits().check, FieldMeta(parser=check))
    for meta in metas:
        for annotation in (
            Annotated[int, meta],
            list[Annotated[int, meta]],
            Annotated[int, meta] | Annotated[date, "A day"],
        ):
            spec: Any = create_spec("spec", {"x": annotation})
            parser: Any = Parser[spec]
            parser(FormData({"x": "3"})).validate()
            with patch("ludic.annotations.signature", wraps=signature) as reading:
                parser(FormData({"x": "3"})).validate()
            assert reading.call_count == 0
