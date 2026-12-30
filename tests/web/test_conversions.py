"""The parsers of forms convert the texts by the declared types."""

from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Annotated, Any, NotRequired, ReadOnly, Required, TypedDict
from uuid import UUID

import pytest
from starlette.datastructures import FormData

from ludic.annotations import get_fields
from ludic.attrs import Attrs, GlobalAttrs, InputAttrs
from ludic.catalog.forms import FieldMeta, create_fields
from ludic.catalog.tables import ColumnMeta
from ludic.web.parsers import ListParser, Parser, ValidationError

type Number = int
MISSING: Any = object()
# Type checkers do not accept types that are made while the program runs
create_spec: Any = TypedDict
any_parser: Any = Parser
any_list_parser: Any = ListParser
ID = "12345678-1234-5678-1234-567812345678"

VALUES: list[tuple[Any, str, Any]] = [
    (int, "5", 5),
    (int, "-5", -5),
    (float, "1.5", 1.5),
    (Decimal, "1.10", Decimal("1.10")),
    (date, "2026-01-02", date(2026, 1, 2)),
    (datetime, "2026-01-02T03:04", datetime(2026, 1, 2, 3, 4)),
    (datetime, "2026-01-02T03:04Z", datetime(2026, 1, 2, 3, 4, tzinfo=UTC)),
    (time, "03:04", time(3, 4)),
    (UUID, ID, UUID(ID)),
]
CONVERTED: list[Any] = list(dict.fromkeys(type_ for type_, _, _ in VALUES))


def read(type_: Any, value: Any, is_list: bool = False) -> Any:
    """Send one value and get it from the validated form."""
    # The other key is there because a form always sends something.
    spec = create_spec("spec", {"value": type_, "other": str})
    form = {"other": "x"} | ({} if value is MISSING else {"value": value})
    if is_list:
        rows = {f"{key}:_index:0": text for key, text in form.items()}
        (attrs,) = any_list_parser[spec](FormData(rows)).validate()
    else:
        attrs = any_parser[spec](FormData(form)).validate()
    assert attrs["other"] == "x"
    return attrs.get("value", MISSING)


@pytest.mark.parametrize("is_list", [False, True])
@pytest.mark.parametrize(("type_", "text", "expected"), VALUES)
def test_text_is_converted(type_: Any, text: str, expected: Any, is_list: bool) -> None:
    for annotation in (
        type_,
        type_ | None,
        NotRequired[type_],
        NotRequired[type_ | None],
        Required[type_],
        ReadOnly[type_],
        Annotated[type_, "Not a function"],
        Annotated[type_, FieldMeta()],
        Annotated[type_, ColumnMeta()],
        Annotated[type_, ColumnMeta(kind=FieldMeta())],
        Annotated[NotRequired[type_], FieldMeta()],  # ty: ignore[invalid-type-form]
        NotRequired[Annotated[type_, FieldMeta()]],
    ):
        result = read(annotation, text, is_list)
        assert result == expected
        assert type(result) is type_


@pytest.mark.parametrize("is_list", [False, True])
@pytest.mark.parametrize("type_", CONVERTED)
def test_empty_missing_and_wrong_values(type_: Any, is_list: bool) -> None:
    assert read(type_ | None, "", is_list) is None
    assert read(type_ | None, " ", is_list) is None
    assert read(NotRequired[type_], MISSING, is_list) is MISSING
    # Browsers send an empty text for an empty field
    assert read(NotRequired[type_], "", is_list) is MISSING
    assert read(NotRequired[type_ | None], "", is_list) is None
    for annotation, value in [
        (type_, ""),
        (type_, "wrong"),
        (type_, MISSING),
        (type_ | None, "wrong"),
        (type_ | None, MISSING),
        (NotRequired[type_], "wrong"),
    ]:
        with pytest.raises(ValidationError) as error:
            read(annotation, value, is_list)
        assert error.value.status_code == 400


@pytest.mark.parametrize("type_", [float, Decimal])
@pytest.mark.parametrize("text", ["nan", "inf", "-Infinity"])
def test_number_is_finite(type_: Any, text: str) -> None:
    with pytest.raises(ValidationError, match="value: Enter a number"):
        read(type_, text)


@pytest.mark.parametrize("is_list", [False, True])
def test_checkbox(is_list: bool) -> None:
    for text in ("on", "true", "1", "yes", "anything"):
        assert read(bool, text, is_list) is True
        assert read(bool | None, text, is_list) is True
    for text in ("false", "False", "0", "off", "OFF", "no", "No", "n", "f"):
        assert read(bool, text, is_list) is False
        assert read(bool | None, text, is_list) is False
    assert read(bool, "", is_list) is False
    assert read(bool | None, "", is_list) is None

    # Browsers send nothing for a checkbox that is not ticked
    assert read(bool, MISSING, is_list) is False
    assert read(bool | None, MISSING, is_list) is None
    assert read(NotRequired[bool], MISSING, is_list) is MISSING
    assert read(Annotated[bool, FieldMeta(kind="checkbox")], MISSING, is_list) is False


def test_missing_checkbox_with_function_is_an_error() -> None:
    """The function decides, for example for conditions that must be accepted."""
    for function in (bool, FieldMeta(parser=bool), ColumnMeta(parser=bool)):
        with pytest.raises(ValidationError):
            read(Annotated[bool, function], MISSING)


class Optional(TypedDict, total=False):
    gift: bool
    wrap: Required[bool]


def test_checkbox_in_optional_attributes() -> None:
    assert Parser[Optional](FormData({})).validate() == {"wrap": False}


def test_types_that_are_not_converted() -> None:
    assert read(str, "5") == "5"
    assert read(str, "") == ""
    assert read(NotRequired[str], "") == ""
    assert read(str | int, "5") == "5"
    assert read(Any, "5") == "5"
    assert read(Number, "5") == 5
    for annotation in (list, dict[str, str], bytes, bytes | dict[str, str]):
        with pytest.raises(ValidationError):
            read(annotation, "5")


@pytest.mark.parametrize("is_list", [False, True])
def test_empty_optional_text_is_none(is_list: bool) -> None:
    for annotation in (
        str | None,
        NotRequired[str | None],
        Annotated[str, FieldMeta()] | None,
        Annotated[str | None, FieldMeta(kind="textarea")],
        Annotated[str | None, str.strip],
    ):
        assert read(annotation, "", is_list) is None
        assert read(annotation, "x", is_list) == "x"
    assert read(Annotated[str | None, str.strip], " ", is_list) is None
    assert read(str | None, " ", is_list) == " "
    assert read(str, "", is_list) == ""


def double(text: str) -> int:
    return int(text) * 2


def test_function_is_used_in_every_order() -> None:
    for annotation in (
        Annotated[int, double],
        Annotated[NotRequired[int], double],  # ty: ignore[invalid-type-form]
        NotRequired[Annotated[int, double]],
        ReadOnly[NotRequired[Annotated[int, "Text", double]]],
        Annotated[int, double] | None,
        Annotated[int, FieldMeta(parser=double)],
        NotRequired[Annotated[int, ColumnMeta(kind=FieldMeta(parser=double))]],
    ):
        assert read(annotation, "5") == 10
        with pytest.raises(ValidationError):
            read(annotation, "wrong")


def test_function_and_an_empty_field() -> None:
    for annotation in (
        Annotated[int, double] | None,
        Annotated[int | None, double],
        NotRequired[Annotated[int | None, FieldMeta(parser=double)]],
    ):
        assert read(annotation, "") is None
    for annotation in (
        NotRequired[Annotated[int, double]],
        Annotated[NotRequired[int], double],  # ty: ignore[invalid-type-form]
        NotRequired[Annotated[int, FieldMeta(parser=double)]],
    ):
        assert read(annotation, "") is MISSING
        assert read(annotation, "", is_list=True) is MISSING
    with pytest.raises(ValidationError):
        read(Annotated[int, double], "")
    # The function decides if it knows what to do with an empty text
    assert read(NotRequired[Annotated[str, lambda text: text or "-"]], "") == "-"
    assert read(Annotated[str, lambda text: text or "-"] | None, "") == "-"


def not_empty(text: str) -> str:
    if not text:
        raise ValueError
    return text


@pytest.mark.parametrize("is_list", [False, True])
def test_function_can_reject_an_empty_text(is_list: bool) -> None:
    for function in (not_empty, FieldMeta(parser=not_empty)):
        keys = {"value": Annotated[str, function]}
        optional = create_spec("optional", keys, total=False)
        for annotation in (
            Annotated[str, function],
            Annotated[NotRequired[str], function],  # ty: ignore[invalid-type-form]
            NotRequired[Annotated[str, function]],
            Annotated[str, function] | None,
            Annotated[str | None, function],
            NotRequired[Annotated[str, function] | None],
        ):
            assert read(annotation, "Ann", is_list) == "Ann"
            with pytest.raises(ValidationError):
                read(annotation, "", is_list)
        with pytest.raises(ValidationError):
            if is_list:
                any_list_parser[optional](FormData({"value:_index:0": ""})).validate()
            else:
                any_parser[optional](FormData({"value": ""})).validate()


@pytest.mark.parametrize("is_list", [False, True])
def test_message_of_the_function(is_list: bool) -> None:
    def fail(text: str) -> Any:
        raise ValidationError("Invalid email")

    for function in (fail, FieldMeta(parser=fail), ColumnMeta(parser=fail)):
        for type_ in (str, int):
            with pytest.raises(ValidationError) as error:
                read(Annotated[type_, function], "x", is_list)
            assert error.value.detail == "Invalid email"

    class RowAttrs(Attrs):
        id: Annotated[str, fail]
        name: str

    with pytest.raises(ValidationError) as error:
        ListParser[RowAttrs](FormData({"name:id:1": "Ann"})).validate()
    assert error.value.detail == "Invalid email"


def test_parse_does_not_convert() -> None:
    class OrderAttrs(Attrs):
        amount: int
        gift: bool

    parser = Parser[OrderAttrs](FormData({"amount": "5"}))
    assert parser.parse() == {"amount": "5"}
    assert parser.validate() == {"amount": 5, "gift": False}


def test_rows_with_a_number_as_identifier() -> None:
    class RowAttrs(Attrs):
        id: Annotated[int, ColumnMeta(identifier=True)]
        active: bool
        name: str

    form = FormData({"name:id:1": "Ann", "active:id:1": "on", "name:id:2": "Bob"})
    assert ListParser[RowAttrs](form).validate() == [
        {"id": 1, "name": "Ann", "active": True},
        {"id": 2, "name": "Bob", "active": False},
    ]
    with pytest.raises(ValidationError):
        ListParser[RowAttrs](FormData({"name:id:x": "Ann"})).validate()


def test_wrong_identifier_with_function() -> None:
    class RowAttrs(Attrs):
        id: Annotated[int, int]
        name: str

    with pytest.raises(ValidationError):
        ListParser[RowAttrs](FormData({"name:id:x": "Ann"})).validate()


def test_generated_form_sends_the_same_values() -> None:
    class PlanAttrs(Attrs):
        count: Annotated[int, FieldMeta()]
        start: Annotated[date, FieldMeta()]
        active: Annotated[bool, FieldMeta(kind="checkbox")]
        hidden: Annotated[bool, FieldMeta(type="hidden")]

    plan: PlanAttrs = {
        "count": 3,
        "start": date(2026, 1, 2),
        "active": False,
        "hidden": False,
    }
    form = {
        field.attrs["name"]: str(field.attrs["value"])
        for field in create_fields(plan, spec=PlanAttrs)
        if "value" in field.attrs
    }
    assert Parser[PlanAttrs](FormData(form)).validate() == plan


def test_attributes_of_ludic() -> None:
    """The type variable for ``None`` is not a part of the types."""

    class Spec(GlobalAttrs, total=False):
        name: str

    for name, field in get_fields(InputAttrs).items():
        assert "N" not in str(field.type).split(" | "), name
        assert not field.is_optional, name

    data = FormData({"tabindex": "3", "inert": "on", "name": "x"})
    assert Parser[Spec](data).validate() == {"tabindex": 3, "inert": True, "name": "x"}
    with pytest.raises(ValidationError):
        Parser[Spec](FormData({"tabindex": "wrong"})).validate()
    # It can be a ``bool``, which takes every text
    assert Parser[Spec](FormData({"hidden": "x", "name": ""})).validate()["hidden"]
