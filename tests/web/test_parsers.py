import builtins
import sys
from typing import (
    Annotated,
    Any,
    Literal,
    NotRequired,
    Optional,
    Required,
    TypedDict,
    override,
)

import pytest
from starlette.datastructures import FormData

from ludic.catalog.forms import FieldMeta
from ludic.catalog.tables import ColumnMeta
from ludic.web.parsers import ListParser, Parser, ValidationError


def parse_bool(value: Literal["on", "off"]) -> bool:
    return True if value == "on" else False


class Example(TypedDict):
    sample_str: Annotated[str, FieldMeta()]
    sample_int: Annotated[int, FieldMeta(parser=int)]
    sample_bool: Annotated[bool, FieldMeta(parser=parse_bool)]


class ExampleOptional(TypedDict, total=False):
    sample_optional: Annotated[str, FieldMeta()]


class InvalidExample(TypedDict):
    sample_invalid: Annotated[int, FieldMeta()]  # missing parser=int


def test_parse_form_data() -> None:
    data = FormData({"sample_str": "test", "sample_int": "10", "sample_bool": "on"})
    assert Parser[Example](data).validate() == Example(
        sample_str="test",
        sample_int=10,
        sample_bool=True,
    )


class PlainExample(TypedDict):
    name: str
    tags: Annotated[str, FieldMeta()]
    count: Annotated[int, int]


def test_parse_form_data_without_annotated() -> None:
    data = FormData({"name": "test", "tags": "a,b", "count": "3", "other": "x"})
    assert Parser[PlainExample](data).validate() == PlainExample(
        name="test", tags="a,b", count=3
    )
    data = FormData(
        {"name:_index:0": "first", "tags:_index:0": "", "count:_index:0": "1"}
    )
    assert ListParser[PlainExample](data).validate() == [
        PlainExample(name="first", tags="", count=1)
    ]


def test_parse_invalid_form_data() -> None:
    data = FormData({"sample_str": "test", "sample_int": "10a", "sample_bool": "on"})
    with pytest.raises(ValidationError):
        _ = Parser[Example](data).validate()


def test_parse_invalid_example() -> None:
    data = FormData({"sample_invalid": "10"})
    with pytest.raises(ValidationError):
        _ = Parser[InvalidExample](data).validate()


def test_parse_empty_valid() -> None:
    data = FormData({})
    assert Parser[ExampleOptional](data).validate() == {}


def test_parse_list_form_data() -> None:
    data = FormData(
        {
            "sample_str:_index:0": "test2",
            "sample_int:_index:0": "90",
            "sample_bool:_index:0": "off",
            "sample_str:_index:1": "test1",
            "sample_int:_index:1": "10",
            "sample_bool:_index:1": "on",
        }
    )
    assert ListParser[Example](data).validate() == [
        Example(
            sample_str="test2",
            sample_int=90,
            sample_bool=False,
        ),
        Example(
            sample_str="test1",
            sample_int=10,
            sample_bool=True,
        ),
    ]


def test_parse_list_invalid_form_data() -> None:
    data = FormData(
        {
            "sample_str:_index:0": "test2",
            "sample_int:_index:0": "90abc",
            "sample_bool:_index:0": "off",
        }
    )
    with pytest.raises(ValidationError):
        _ = ListParser[Example](data).validate()


def test_parse_list_invalid_example() -> None:
    data = FormData({"sample_invalid:_intex:0": "10"})
    with pytest.raises(ValidationError):
        _ = ListParser[InvalidExample](data).validate()


def test_parse_list_empty_invalid() -> None:
    data = FormData({"sample_str": "10"})
    with pytest.raises(ValidationError):
        _ = ListParser[Example](data).validate()


def test_parse_list_empty_valid() -> None:
    data = FormData({})
    assert ListParser[ExampleOptional](data).validate() == []


def at_most_100(text: str) -> int:
    if int(text) > 100:
        raise ValidationError("At most 100")
    return int(text)


def short(text: str) -> str:
    if len(text) > 3:
        raise ValidationError("At most 3 letters")
    return text


class ShortMeta(FieldMeta):
    @override
    def parse(self, value: Any) -> Any:
        return short(value)


class Upper:
    parser = None

    def __call__(self, value: str) -> str:
        return value.upper()


def validate(annotation: Any, text: str, is_list: bool) -> Any:
    """Read one value with ``Parser`` or ``ListParser``."""
    spec: Any = TypedDict("Spec", {"x": annotation})  # type: ignore[name-match]
    if is_list:
        return ListParser[spec](FormData({"x:_index:0": text})).validate()[0]["x"]
    return Parser[spec](FormData({"x": text})).validate()["x"]


@pytest.mark.parametrize("is_list", [False, True])
@pytest.mark.parametrize(
    ("type_", "function", "right", "wrong"),
    [(str, short, "abc", "abcd"), (int, at_most_100, "5", "5000")],
)
@pytest.mark.parametrize(
    "meta",
    [
        FieldMeta(label="Amount"),
        ColumnMeta(label="Amount"),
        ColumnMeta(kind=FieldMeta(label="Amount")),
    ],
    ids=["field", "column", "field in column"],
)
@pytest.mark.parametrize("is_first", [True, False], ids=["meta first", "meta last"])
def test_function_next_to_metadata(
    meta: Any,
    type_: Any,
    function: Any,
    right: str,
    wrong: str,
    is_first: bool,
    is_list: bool,
) -> None:
    metadata = (meta, function) if is_first else (function, meta)
    annotation = Annotated[type_, *metadata]
    assert validate(annotation, right, is_list) == type_(right)
    with pytest.raises(ValidationError):
        validate(annotation, wrong, is_list)


@pytest.mark.parametrize("is_list", [False, True])
def test_only_the_first_function_runs(is_list: bool) -> None:
    for first in (
        str.upper,
        FieldMeta(parser=str.upper),
        ColumnMeta(parser=str.upper),
        ColumnMeta(kind=FieldMeta(parser=str.upper)),
    ):
        assert validate(Annotated[str, first, short], "abcd", is_list) == "ABCD"
    # Also one of another class with the same names of attributes
    assert validate(Annotated[str, Upper(), short], "abcd", is_list) == "ABCD"
    # The method of a subclass is a function too
    for meta in (ShortMeta(), ColumnMeta(kind=ShortMeta())):
        with pytest.raises(ValidationError):
            validate(Annotated[str, meta, str.upper], "abcd", is_list)


SHORT = Annotated[str, short]
AMOUNT = Annotated[int, at_most_100]


@pytest.mark.parametrize("is_list", [False, True])
@pytest.mark.parametrize(
    "annotation",
    [
        NotRequired[SHORT],
        SHORT | None,
        None | SHORT,
        Optional[SHORT],  # noqa: UP007
        NotRequired[SHORT | None],
        Required[SHORT | None],
        NotRequired[Annotated[str | None, short]],
        Annotated[NotRequired[SHORT], FieldMeta()],
        Annotated[SHORT | None, FieldMeta()],
        NotRequired[Annotated[str, FieldMeta(), short]],
        NotRequired[Annotated[str, FieldMeta(parser=short)]],
    ],
)
def test_function_in_an_optional_key(annotation: Any, is_list: bool) -> None:
    assert validate(annotation, "abc", is_list) == "abc"
    assert validate(annotation, "", is_list) == ""
    with pytest.raises(ValidationError):
        validate(annotation, "abcd", is_list)


@pytest.mark.parametrize("is_list", [False, True])
def test_number_in_an_optional_key(is_list: bool) -> None:
    for annotation in (NotRequired[AMOUNT], AMOUNT | None, Required[AMOUNT]):
        assert validate(annotation, "5", is_list) == 5
        for text in ("5000", "x", ""):  # An empty text is not a number
            with pytest.raises(ValidationError):
                validate(annotation, text, is_list)


def not_empty(text: str) -> str:
    if not text:
        raise ValidationError("Fill it in")
    return text


def int_or_none(text: str) -> int | None:
    return int(text) if text else None


@pytest.mark.parametrize("is_list", [False, True])
def test_function_and_an_empty_text(is_list: bool) -> None:
    annotation: Any
    required = Annotated[str, not_empty]
    for annotation in (NotRequired[required], required | None):
        assert validate(annotation, "", is_list) == ""
        assert validate(annotation, "a", is_list) == "a"
    # These keys cannot be left out, or the function is for the whole type
    for annotation in (required, Required[required], Annotated[str | None, not_empty]):
        with pytest.raises(ValidationError):
            validate(annotation, "", is_list)
    assert validate(Annotated[int | None, int_or_none], "", is_list) is None
    assert validate(Annotated[int | None, int_or_none], "5", is_list) == 5


@pytest.mark.parametrize("is_list", [False, True])
def test_annotations_without_one_function(is_list: bool) -> None:
    several = Annotated[int, int] | Annotated[str, short]
    for annotation in (
        *(several, several | None, NotRequired[several]),
        *(str | None, NotRequired[str], NotRequired[Annotated[str, FieldMeta()]]),
    ):
        for text in ("5", "abcd", ""):
            assert validate(annotation, text, is_list) == text


def test_optional_identifier_in_a_list() -> None:
    class Row(TypedDict):
        id: NotRequired[AMOUNT]
        name: SHORT | None

    assert ListParser[Row](FormData({"name:id:7": "a"})).validate() == [
        {"id": 7, "name": "a"}
    ]
    for key in ("name:id:x", "name:id:5000", "name:id:"):
        with pytest.raises(ValidationError):
            ListParser[Row](FormData({key: "a"})).validate()


def test_module_can_be_imported_without_typeguard(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_import(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "typeguard":
            raise ImportError("No module named 'some_module'")
        return real_import(name, *args, **kwargs)

    real_import = builtins.__import__
    monkeypatch.setattr(builtins, "__import__", fake_import)
    sys.modules.pop("typeguard")
    sys.modules.pop("ludic.web.parsers")

    from ludic.web.parsers import check_type

    result = check_type(1, int)
    assert result == 1
