from datetime import date
from io import BytesIO
from typing import Annotated, Any, Literal, TypedDict, override

import pytest
from fastapi import UploadFile as FastAPIUploadFile
from starlette.datastructures import FormData, UploadFile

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
    sample_invalid: Annotated[dict[str, int], FieldMeta()]  # missing parser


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


def test_parse_list_with_unknown_identifier() -> None:
    data = FormData({"sample_str:is_admin:1": "test"})
    with pytest.raises(ValidationError, match="Unknown identifier"):
        ListParser[Example](data).parse()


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
    create: Any = TypedDict  # The type is known only when the test runs
    spec: Any = create("spec", {"x": annotation})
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
def test_functions_run_one_after_another(is_list: bool) -> None:
    for first in (
        str.strip,
        FieldMeta(parser=str.strip),
        ColumnMeta(parser=str.strip),
        ColumnMeta(kind=FieldMeta(parser=str.strip)),
    ):
        annotation = Annotated[str, first, short, FieldMeta(), Upper()]
        assert validate(annotation, "  abc  ", is_list) == "ABC"
        with pytest.raises(ValidationError, match="At most 3"):
            validate(annotation, "abcd", is_list)
    # The method of a subclass is a function too
    for meta in (ShortMeta(), ColumnMeta(kind=ShortMeta())):
        assert validate(Annotated[str, meta, str.upper], "abc", is_list) == "ABC"
        with pytest.raises(ValidationError):
            validate(Annotated[str, meta, str.upper], "abcd", is_list)


type Checked[X] = Annotated[X, at_most_100]


@pytest.mark.parametrize("is_list", [False, True])
def test_function_of_an_alias_with_a_type(is_list: bool) -> None:
    for annotation in (
        Checked[int],
        Checked[int] | None,
        Annotated[Checked[int], int],
        Annotated[int, at_most_100] | date,
        Annotated[int, FieldMeta(parser=at_most_100)] | date,
        date | Annotated[int, at_most_100],
        date | Checked[int] | None,
    ):
        assert validate(annotation, "5", is_list) == 5
        with pytest.raises(ValidationError, match="At most 100"):
            validate(annotation, "5000", is_list)


def check_email(text: str) -> str:
    if "@" not in text:
        raise ValidationError("Enter an email.")
    return text.lower()


def check_phone(text: str) -> str:
    if not text.startswith("+"):
        raise ValidationError("Enter a phone.")
    return text.replace(" ", "")


def is_email(text: str) -> str:
    if "@" not in text:
        raise ValueError
    return text.lower()


def is_phone(text: str) -> str:
    return {"+420 1": "+4201"}[text]


type Email = Annotated[str, check_email]
type Contact = Email | Annotated[str, check_phone]
type MaybeEmail = Email | None
WRONG = "Enter a valid value."
EMPTY = "Fill in this field."
UNIONS: list[tuple[Any, dict[str, Any], dict[str, str]]] = [
    (
        Contact,
        {"Ann@b.cz": "ann@b.cz", "+420 1": "+4201"},
        {"<script>": "Enter an email.", "": "Enter an email."},
    ),
    (
        Annotated[str, is_email] | Annotated[str, is_phone],
        {"Ann@b.cz": "ann@b.cz", "+420 1": "+4201"},
        {"<script>": WRONG, "": EMPTY},
    ),
    (
        Annotated[str, FieldMeta(parser=is_email)] | Annotated[str, check_phone],
        {"Ann@b.cz": "ann@b.cz", "+420 1": "+4201"},
        {"<script>": "Enter a phone."},
    ),
    (Annotated[str, is_email] | int, {"A@b": "a@b", "5": 5}, {"<script>": WRONG}),
    # The order decides
    (Annotated[int, at_most_100] | str, {"5": 5, "5000": "5000", "": ""}, {}),
    (str | Annotated[int, at_most_100], {"5": "5", "a": "a"}, {}),
    (Annotated[int, at_most_100] | float, {"5": 5, "500": 500.0}, {"a": WRONG}),
    # An empty text is None only if no part takes it
    (Contact | None, {"": None, " ": None, "+1": "+1"}, {"x": "Enter an email."}),
    (
        Annotated[Contact, FieldMeta(label="Contact")] | None,
        {"": None, "+1": "+1"},
        {"x": "Enter an email."},
    ),
    (
        Email | Annotated[str, check_phone] | None,
        {"": None, "+1": "+1"},
        {"x": "Enter an email."},
    ),
    (Annotated[str, is_email] | int | None, {"": None, "5": 5}, {"x": WRONG}),
    (Annotated[str, is_email] | str | None, {"": "", "A@b": "a@b"}, {}),
    (MaybeEmail | int, {"": None, "5": 5}, {"x": "Enter an email."}),
    # What a function returns is converted, and has to have the type of its part
    (Annotated[int, str.strip] | date, {" 5 ": 5}, {"x": WRONG}),
    (Annotated[int, str.split] | Email, {"A@b": "a@b"}, {"5": "Enter an email."}),
    (Annotated[int, lambda _: None] | Email, {"A@b": "a@b"}, {"5": "Enter an email."}),
    # FieldMeta without a function only describes its part
    (Email | Annotated[int, FieldMeta()], {"5": 5}, {"x": "Enter an email."}),
    (Annotated[int, FieldMeta()] | str, {"5": 5, "a": "a"}, {}),
    # A function around all of them stays as it was
    (Annotated[str | int, check_phone], {"+1 2": "+12"}, {"5": "Enter a phone."}),
    (
        Annotated[Contact | int, str],
        {"+4 2": "+42", "5": "5"},
        {"x": "Enter an email."},
    ),
]


@pytest.mark.parametrize("is_list", [False, True])
@pytest.mark.parametrize(("annotation", "right", "wrong"), UNIONS)
def test_first_part_of_a_union_that_takes_the_value(
    annotation: Any, right: dict[str, Any], wrong: dict[str, str], is_list: bool
) -> None:
    for text, expected in right.items():
        value = validate(annotation, text, is_list)
        assert (value, type(value)) == (expected, type(expected))
    for text, message in wrong.items():
        with pytest.raises(ValidationError) as error:
            validate(annotation, text, is_list)
        assert (error.value.errors or error.value.detail) in ({"x": message}, message)


@pytest.mark.parametrize(("annotation", "right", "wrong"), UNIONS)
def test_union_in_a_list_of_values(
    annotation: Any, right: dict[str, Any], wrong: dict[str, str]
) -> None:
    create: Any = TypedDict
    spec: Any = create("spec", {"x": list[annotation]})
    form: list[Any] = [("x", text) for text in right]
    assert Parser[spec](FormData(form)).validate()["x"] == [*right.values()]
    for text, message in wrong.items():
        with pytest.raises(ValidationError) as error:
            Parser[spec](FormData([*form, ("x", text)])).validate()
        assert error.value.errors["x"] in (message, WRONG)


def small_file(file: UploadFile) -> UploadFile:
    if file.filename != "small.txt":
        raise ValidationError("Choose a small file.")
    return file


@pytest.mark.parametrize("type_", [UploadFile, FastAPIUploadFile])
def test_file_in_a_union(type_: Any) -> None:
    small, large, nothing = (
        UploadFile(BytesIO(), filename=name) for name in ("small.txt", "large.txt", "")
    )

    def read(annotation: Any, value: Any) -> Any:
        create: Any = TypedDict
        spec: Any = create("spec", {"x": annotation})
        return Parser[spec](FormData({"x": value})).validate()["x"]

    checked = Annotated[type_, small_file]
    for annotation in (checked | Email, Email | checked, checked | Email | None):
        assert read(annotation, small) is small
        assert read(annotation, "A@b") == "a@b"
        for value in (large, "x"):
            with pytest.raises(ValidationError):
                read(annotation, value)
    assert read(checked | Email | None, nothing) is None
    # A file is not a text, and one that is not chosen is nothing
    for value in (large, nothing):
        with pytest.raises(ValidationError, match="Choose a small file"):
            read(checked | str, value)
    assert read(type_ | Email, large) is large
    with pytest.raises(ValidationError):
        read(type_ | Email, nothing)
    assert read(type_ | Email | None, nothing) is None


def test_select_without_a_choice_in_a_union() -> None:
    options: Any = [{"label": "One", "value": "1"}]
    meta = FieldMeta(kind="select", attrs={"options": options})
    union = Annotated[int, at_most_100] | date
    assert validate(Annotated[union | None, meta], "", False) is None
    with pytest.raises(ValidationError, match="Choose one of the options"):
        validate(Annotated[union, meta], "", False)
