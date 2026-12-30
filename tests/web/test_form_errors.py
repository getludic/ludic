"""A form that is not valid is shown again with the data and with all errors."""

import re
import traceback
import warnings
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum, IntEnum
from html.parser import HTMLParser
from io import BytesIO
from typing import Annotated, Any, Literal, NotRequired
from uuid import UUID

import pytest
from starlette.datastructures import FormData, UploadFile
from starlette.testclient import TestClient

from ludic.attrs import Attrs
from ludic.base import BaseElement
from ludic.catalog.forms import (
    ChoiceField,
    FieldMeta,
    Form,
    InputField,
    Option,
    SelectField,
    TextAreaField,
    create_fields,
)
from ludic.catalog.tables import ColumnMeta, Table, create_rows
from ludic.checks import (
    FormEncodingWarning,
    InputValueWarning,
    MissingFieldWarning,
    check_attributes,
)
from ludic.html import div, input, p
from ludic.web import LudicApp
from ludic.web.conversions import _MESSAGES
from ludic.web.parsers import ListParser, Parser, ValidationError

from ..forms import submitted_data


def parse_email(email: str) -> str:
    if "@" not in email:
        raise ValidationError("Enter an email address.")
    return email


TAGS: Any = {"multiple": True, "options": [{"value": "sea"}, {"value": "city"}]}
COLORS: Any = {"options": [{"value": "red"}, {"value": "blue"}]}


class Color(Enum):
    RED = "red"
    BLUE = "blue"


class OrderAttrs(Attrs):
    amount: Annotated[int, FieldMeta(type="number")]
    price: Annotated[Decimal, FieldMeta(type="number")]
    email: Annotated[str, FieldMeta(type="email", parser=parse_email)]
    color: Annotated[Color, FieldMeta(kind="select", attrs=COLORS)]
    tags: Annotated[list[Literal["sea", "city"]], FieldMeta(kind="select", attrs=TAGS)]
    is_gift: Annotated[bool, FieldMeta(kind="checkbox")]
    photo: Annotated[UploadFile, FieldMeta(type="file")]


VALID: list[tuple[str, Any]] = [
    ("amount", "2"),
    ("price", "9.90"),
    ("email", "ann@example.com"),
    ("color", "blue"),
    ("tags", "sea"),
    ("photo", UploadFile(BytesIO(b"x"), filename="x.jpg")),
]


class Tags(HTMLParser):
    """Finds the attributes of all elements."""

    def __init__(self, html: str) -> None:
        super().__init__()
        self.found: list[tuple[str, dict[str, str | None]]] = []
        self.feed(html)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.found.append((tag, dict(attrs)))

    def get(self, tag: str) -> dict[str, str | None]:
        return next(attrs for name, attrs in self.found if name == tag)


def render(fields: Any) -> str:
    return Form(*fields).to_html()


def get_error(spec: Any, *data: tuple[str, Any]) -> ValidationError:
    parser: Any = Parser[spec]
    with pytest.raises(ValidationError) as error:
        parser(FormData([*data])).validate()
    return error.value


# The errors of the parser


def test_all_errors_at_once() -> None:
    error = get_error(OrderAttrs, ("email", "ann"), ("amount", "x"), ("tags", "lake"))
    assert error.detail == (
        "amount: Enter a whole number.\n"
        "price: Enter a number.\n"
        "email: Enter an email address.\n"
        "color: Choose one of the options.\n"
        "tags: Choose one of the options.\n"
        "photo: Choose a file."
    )
    assert list(error.errors.items()) == [
        ("amount", "Enter a whole number."),
        ("price", "Enter a number."),
        ("email", "Enter an email address."),
        ("color", "Choose one of the options."),
        ("tags", "Choose one of the options."),
        ("photo", "Choose a file."),
    ]


@pytest.mark.parametrize(
    ("type_", "message"),
    [
        (int, "Enter a whole number."),
        (float, "Enter a number."),
        (Decimal, "Enter a number."),
        (date, "Enter a date."),
        (datetime, "Enter a date and a time."),
        (time, "Enter a time."),
        (Color, "Choose one of the options."),
        (Literal["a", "b"], "Choose one of the options."),
        (list[int], "Enter a whole number."),
    ],
)
def test_message_for_people(type_: Any, message: str) -> None:
    class Spec(Attrs):
        x: type_

    error = get_error(Spec, ("x", "y"))
    assert error.errors == {"x": message}
    assert error.detail == f"x: {message}"
    if type_ != list[int]:
        for data in ([("x", "")], []):
            assert get_error(Spec, *data).errors == {"x": message}


def test_message_for_other_values() -> None:
    def fail(value: Any) -> Any:
        raise ValueError("secret")

    class Spec(Attrs):
        uuid: UUID
        text: str
        count: Annotated[int, fail]
        file: UploadFile

    error = get_error(
        Spec, ("uuid", "x"), ("text", "x"), ("count", "5"), ("file", "x.jpg")
    )
    assert error.errors == {
        "uuid": "Enter a valid value.",
        "count": "Enter a valid value.",  # It is a whole number
        "file": "Choose a file.",
    }
    assert get_error(Spec).errors["text"] == "Fill in this field."
    error = get_error(Spec, ("file", "x.jpg"))
    assert 'It needs enctype="multipart/form-data".' in error.__notes__[0]


def test_optional_keys_have_no_error() -> None:
    class Spec(Attrs):
        count: int
        day: date | None
        note: NotRequired[str]
        done: bool

    assert get_error(Spec, ("count", "x"), ("day", "")).errors.keys() == {"count"}
    error = get_error(Spec)
    [note] = error.__notes__
    assert "Invalid attributes" in note and "'count' is missing" in note
    assert error.errors.keys() == {"count", "day"}


def test_own_errors() -> None:
    error = ValidationError(errors={"email": "Already used.", "form": "Sorry."})
    text = "email: Already used.\nform: Sorry."
    assert (error.status_code, error.detail) == (400, text)
    assert error.errors == {"email": "Already used.", "form": "Sorry."}
    assert ValidationError("Wrong").errors == {}
    assert ValidationError("Wrong", errors={"x": "y"}).detail == "Wrong"
    assert ValidationError().detail == "Bad Request"


def test_function_keeps_its_own_error() -> None:
    class EmailError(ValidationError):
        def __init__(self) -> None:
            super().__init__("Wrong email")
            self.status_code = 422

    shared = ValidationError("Shared")

    def fail(value: str) -> str:
        if value == "shared":
            raise shared
        raise EmailError

    class Spec(Attrs):
        email: Annotated[str, fail]
        count: int

    error = get_error(Spec, ("email", "x"))
    assert isinstance(error, EmailError)
    assert (error.status_code, error.detail) == (422, "Wrong email")
    assert error.errors == {"email": "Wrong email", "count": "Enter a whole number."}

    assert get_error(Spec, ("email", "shared")).errors.keys() == {"email", "count"}
    assert get_error(Spec, ("email", "shared"), ("count", "1")).errors == {
        "email": "Shared"
    }
    assert shared.errors == {}


def test_text_of_the_response() -> None:
    def fail(text: str) -> str:
        raise ValidationError("Own text")

    def fail_with_errors(text: str) -> str:
        raise ValidationError("Own text", errors={"a": "First", "b": "Second"})

    class Spec(Attrs):
        a: Annotated[str, fail]
        b: int

    class Pair(Attrs):
        a: Annotated[str, fail_with_errors]

    # A single error of a function keeps its text, others are all there
    assert get_error(Spec, ("a", "x"), ("b", "1")).detail == "Own text"
    error = get_error(Spec, ("a", "x"), ("b", "secret"))
    assert error.detail == "a: Own text\nb: Enter a whole number."
    assert get_error(Pair, ("a", "x")).detail == "Own text"

    # Developers find the rest in the traceback, and visitors do not see it
    text = "".join(traceback.format_exception(error))
    assert "Could not convert 'secret' in 'b' to int." in text
    assert 'raise ValidationError("Own text")' in text
    assert "secret" not in str(error)


@pytest.mark.parametrize("data", [{"a:b:x": "x"}, {"b:_id:1": "x"}, {"a:_id:1": "x"}])
def test_text_of_the_response_for_rows(data: dict[str, str]) -> None:
    class Spec(Attrs):
        a: str
        b: int

    with pytest.raises(ValidationError) as info:
        ListParser[Spec](FormData(data)).validate()
    assert info.value.detail == "b: Enter a whole number."
    assert info.value.__notes__


def test_parse_stops_at_the_first_error() -> None:
    parser = Parser[OrderAttrs](FormData([("email", "x"), ("amount", "x")]))
    with pytest.raises(ValidationError, match="Enter an email address"):
        parser.parse()
    # Also after the other method
    with pytest.raises(ValidationError):
        parser.validate()
    with pytest.raises(ValidationError):
        parser.parse()


# How fields show an error


@pytest.mark.parametrize(
    ("tag", "field"),
    [
        ("input", InputField(name="x", error="Wrong <b>")),
        ("textarea", TextAreaField("Text", name="x", error="Wrong <b>")),
        ("select", SelectField(Option("A", value="a"), name="x", error="Wrong <b>")),
    ],
)
def test_field_with_error(tag: str, field: Any) -> None:
    html = field.to_html()
    assert html.endswith('<p id="x-error" class="form-error">Wrong &lt;b&gt;</p></div>')
    attrs = Tags(html).get(tag)
    assert attrs["aria-invalid"] == "true"
    assert attrs["aria-describedby"] == "x-error"
    assert "error" not in attrs


@pytest.mark.parametrize("error", [None, ""])
def test_field_without_error(error: str | None) -> None:
    for field in (InputField(name="x", error=error), InputField(name="x")):
        assert field.to_html() == (
            '<div class="form-field"><input name="x" id="x"></div>'
        )


def test_error_keeps_own_description() -> None:
    template = t"{'help'}"
    for field in (
        InputField(name="x", error="Wrong", aria_describedby="help"),
        InputField(name="x", error="Wrong", aria_describedby=template),
        InputField(
            name="x", error="Wrong", aria_describedby="help", aria_invalid="false"
        ),
        InputField(name="x", error="Wrong", attrs={"aria-describedby": "help"}),
    ):
        html = field.to_html()
        assert html.count("aria-describedby") == html.count("aria-invalid") == 1
        ids = Tags(html).get("input")["aria-describedby"] or ""
        assert sorted(ids.split()) == ["help", "x-error"]
        assert Tags(html).get("input")["aria-invalid"] == "true"
        assert field.to_html() == html

    html = InputField(name="x", id="y", error="Wrong").to_html()
    assert Tags(html).get("p")["id"] == "y-error"
    html = InputField(error="Wrong").to_html()
    assert html == (
        '<div class="form-field"><input aria-invalid="true">'
        '<p class="form-error">Wrong</p></div>'
    )


def test_choice_field_with_error() -> None:
    choices = [("a", "A"), ("b", "B")]
    radio = ChoiceField(choices=choices, name="x", label="L", error="Wrong").to_html()
    group = Tags(radio).get("div")
    assert group["role"] == "radiogroup"
    assert (group["aria-invalid"], group["aria-describedby"]) == ("true", "x-error")
    assert radio.count("aria-invalid") == 1

    checkbox = ChoiceField(
        choices=choices, name="x", type="checkbox", error="Wrong", aria_describedby="h"
    ).to_html()
    group = Tags(checkbox).get("div")
    assert (group["role"], group["aria-describedby"]) == ("group", "x-error")
    assert "aria-invalid" not in group
    assert checkbox.count('aria-invalid="true"') == 2
    assert checkbox.count('aria-describedby="h"') == 2


# Fields without data and from a form


def test_empty_fields() -> None:
    html = render(create_fields(spec=OrderAttrs))
    data = submitted_data(html)
    assert data.pop("tags")  # The helper does not know that nothing is chosen there
    assert data == dict.fromkeys(("amount", "price", "email", "color", "photo"), "")
    assert "aria-invalid" not in html
    assert html.count('step="any"') == 1
    assert render(create_fields(None, spec=OrderAttrs)) == html
    missing: Any = create_fields
    with pytest.raises(TypeError, match="spec"):
        missing(OrderAttrs)


def test_fields_from_a_form() -> None:
    data = FormData([*VALID, ("amount", "x<"), ("tags", "city"), ("is_gift", "on")])
    fields = create_fields(data, spec=OrderAttrs, errors={"amount": "Wrong"})
    html = render(fields)
    assert len(fields) == 7
    assert 'value="x&lt;"' in html
    assert 'value="9.90" type="number" name="price" step="any"' in html
    assert '<option value="blue" selected="selected">' in html
    assert '<option value="sea" selected="selected">' in html
    assert '<option value="city" selected="selected">' in html
    assert 'checked="checked"' in html
    assert "x.jpg" not in html
    assert html.count("form-error") == 1


def test_choices_that_were_removed_stay_removed() -> None:
    options: Any = {
        "multiple": True,
        "options": [{"value": "a", "selected": True}, {"value": "b"}],
    }

    class Spec(Attrs):
        tags: Annotated[list[str], FieldMeta(kind="select", attrs=options)]

    assert "selected" in render(create_fields(spec=Spec))
    assert "selected" not in render(create_fields(FormData(), spec=Spec))
    assert "selected" not in render(create_fields({"tags": []}, spec=Spec))
    assert options["options"][0]["selected"] is True


def test_checkbox_from_a_form() -> None:
    class Spec(Attrs):
        a: Annotated[bool, FieldMeta(kind="checkbox")]
        b: Annotated[bool, FieldMeta(kind="checkbox", attrs={"value": "0"})]

    for value, is_ticked in (
        ("on", True),
        ("yes", True),
        ("false", False),
        ("No", False),
        ("", False),
    ):
        html = render(create_fields(FormData({"a": value}), spec=Spec))
        assert html.count("checked=") == is_ticked
    html = render(create_fields(FormData({"b": "0"}), spec=Spec))
    assert html.count("checked=") == 1


def test_password_is_not_written_back() -> None:
    class Spec(Attrs):
        password: Annotated[str, FieldMeta(type="password")]

    data = FormData({"password": "hunter2"})
    html = render(create_fields(data, spec=Spec, errors={"password": "Wrong"}))
    assert "hunter2" not in html
    assert "Wrong" in html


def test_file_instead_of_a_text_is_not_shown() -> None:
    class Spec(Attrs):
        name: Annotated[str, FieldMeta()]

    data = FormData([("name", UploadFile(BytesIO(b"x"), filename="x.jpg"))])
    assert submitted_data(render(create_fields(data, spec=Spec))) == {"name": ""}


# Fields of an object


@dataclass
class Person:
    name: str = "Ann"
    birthday: date | None = None
    country: str | None = None


class PersonAttrs(Attrs):
    name: Annotated[str, FieldMeta()]
    birthday: Annotated[date | None, FieldMeta(type="date")]
    country: Annotated[
        str | None,
        FieldMeta(kind="select", attrs={"options": [{"value": "cz"}, {"value": "sk"}]}),
    ]


@pytest.fixture
def checks() -> Iterator[None]:
    was_enabled = BaseElement._init_element.__name__ == "_init_checked"
    check_attributes()
    yield
    check_attributes(was_enabled)


def test_all_fields(checks: None) -> None:
    with pytest.warns(MissingFieldWarning) as caught:
        fields = create_fields(Person(), spec=PersonAttrs)
    assert len(fields) == 1
    assert caught[0].filename == __file__
    message = str(caught[0].message)
    assert "'birthday', 'country' of PersonAttrs" in message
    assert "all_fields=True" in message and "all_fields=False" in message

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert len(create_fields(Person(), spec=PersonAttrs, all_fields=False)) == 1
        fields = create_fields(Person(), spec=PersonAttrs, all_fields=True)
        assert len(create_fields(FormData(), spec=PersonAttrs)) == 3
        assert len(create_fields(spec=PersonAttrs)) == 3
        full = Person("Ann", date(2026, 1, 2), "sk")
        assert len(create_fields(full, spec=PersonAttrs)) == 3
        check_attributes(False)
        assert len(create_fields(Person(), spec=PersonAttrs)) == 1
    assert submitted_data(render(fields)) == {
        "name": "Ann",
        "birthday": "",
        "country": "",
    }


def test_field_with_an_error_is_always_there() -> None:
    for all_fields in (None, False, True):
        errors = {"birthday": "Enter a date."}
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", MissingFieldWarning)
            html = render(
                create_fields(
                    Person(), spec=PersonAttrs, errors=errors, all_fields=all_fields
                )
            )
        assert Tags(html).found[-1][0] == ("option" if all_fields else "p")
        assert 'id="birthday-error"' in html


def test_select_does_not_choose_for_people() -> None:
    def render_select(value: Any, **attrs: Any) -> str:
        options = attrs.pop("options", [{"value": "cz"}, {"value": "sk"}])
        select_attrs: Any = {"options": options, **attrs}
        meta = FieldMeta(kind="select", attrs=select_attrs)

        class Spec(Attrs):
            x: Annotated[str, meta]

        return render(create_fields({"x": value}, spec=Spec, all_fields=True))

    empty = '<option value="" selected="selected">–</option>'
    for value in (None, ""):
        assert f">{empty}<option value=" in render_select(value)
        assert submitted_data(render_select(value)) == {"x": ""}
        for attrs in ({"multiple": True}, {"size": 3}, {"size": "3"}):
            assert 'value=""' not in render_select(value, **attrs)
    assert empty in render_select(None, size=1)
    assert 'value=""' not in render_select("sk")

    # A value from a request does not become an option
    options: Any = {"options": [{"value": "cz"}]}

    class Country(Attrs):
        x: Annotated[str, FieldMeta(kind="select", attrs=options)]

    html = render(create_fields(FormData({"x": "de"}), spec=Country))
    assert empty in html
    assert "de" not in re.findall('value="(.*?)"', html)

    # An option which is selected by default is not the value of this person
    default = [{"value": "cz", "selected": True}, {"value": "sk"}]
    assert submitted_data(render_select(None, options=default)) == {"x": ""}
    assert submitted_data(render_select("sk", options=default)) == {"x": "sk"}

    own = [{"value": "cz"}, {"value": "", "label": "None"}]
    html = render_select(None, options=own)
    assert '<option value="" selected="selected">None</option>' in html
    assert html.count("<option") == 2


def test_selected_option_is_the_default_of_an_empty_form() -> None:
    options: Any = {"options": [{"value": "cz"}, {"value": "sk", "selected": True}]}

    class Spec(Attrs):
        x: Annotated[str, FieldMeta(kind="select", attrs=options)]

    for fields in (create_fields(spec=Spec), create_fields(None, spec=Spec)):
        assert submitted_data(render(fields)) == {"x": "sk"}
        assert render(fields).count("<option") == 2
    empty: Any = {}
    for data in (empty, FormData()):
        fields = create_fields(data, spec=Spec, all_fields=True)
        assert submitted_data(render(fields)) == {"x": ""}


def get_select(*values: str, **attrs: Any) -> FieldMeta:
    options: Any = {"options": [{"value": value, "label": "X"} for value in values]}
    return FieldMeta(kind="select", attrs=options, **attrs)


@pytest.mark.parametrize("in_table", [False, True])
def test_nothing_chosen_in_a_select(in_table: bool) -> None:
    def validate(annotation: Any, meta: FieldMeta, text: str = "") -> Any:
        class Spec(Attrs):
            id: str
            x: Annotated[annotation, ColumnMeta(kind=meta) if in_table else meta]

        class OptionalSpec(Attrs):
            id: str
            x: NotRequired[
                Annotated[annotation, ColumnMeta(kind=meta) if in_table else meta]
            ]

        results: list[Any] = []
        for spec in (Spec, OptionalSpec):
            parser: Any = (ListParser if in_table else Parser)[spec]
            key = "x:id:1" if in_table else "x"
            data = {key: text} if in_table else {"id": "1", key: text}
            try:
                result = parser(FormData(data)).validate()
                results.append((result[0] if in_table else result).get("x", "missing"))
            except ValidationError as error:
                # Only Parser has the message of a function at the field
                results.append(error.errors.get("x", error.detail))
        return results

    def reject(value: str) -> str:
        raise ValidationError("Own")

    message = "Choose one of the options."
    select = get_select("cz", "1")
    assert validate(str, select) == [message, "missing"]
    assert validate(str | None, select) == [None, None]
    assert validate(int, select) == [message, "missing"]
    assert validate(int, get_select("1", parser=int)) == [message, "missing"]
    assert validate(int | None, get_select("1", parser=int)) == [None, None]
    assert validate(str, get_select("a", parser=reject)) == ["Own", "missing"]
    assert validate(str, get_select("a", parser=str.upper)) == [message, "missing"]
    assert validate(str, select, "cz") == ["cz", "cz"]
    # The text of a function is not what the select sent
    empty = get_select("none", parser=lambda text: "")
    assert validate(str, empty, "none") == ["", ""]
    # An empty option is a choice, and somebody can fill in the options later
    assert validate(str, get_select("", "cz")) == ["", ""]
    assert validate(str, FieldMeta(kind="select")) == ["", ""]
    assert validate(str, FieldMeta()) == ["", ""]


def test_empty_text_in_a_list_is_not_a_choice_of_a_select() -> None:
    class Spec(Attrs):
        x: Annotated[list[str], get_select("a")]

    assert Parser[Spec](FormData({"x": ""})).validate() == {"x": [""]}


# Own messages


def test_error_message() -> None:
    class Spec(Attrs):
        count: Annotated[int, FieldMeta(type="number", error_message="Zadejte číslo.")]
        color: Annotated[Color, get_select("red", error_message="Vyberte barvu.")]
        file: Annotated[UploadFile, FieldMeta(type="file", error_message="Soubor.")]
        email: Annotated[str, FieldMeta(parser=parse_email, error_message="E-mail.")]
        size: Annotated[
            int, ColumnMeta(kind=FieldMeta(parser=int, error_message="Velikost."))
        ]

    messages = {
        "count": "Zadejte číslo.",
        "color": "Vyberte barvu.",
        "file": "Soubor.",
        "email": "E-mail.",
        "size": "Velikost.",
    }
    assert get_error(Spec).errors == messages
    data = [("count", "x"), ("color", ""), ("email", "ann"), ("size", "x")]
    error = get_error(Spec, *data)
    assert error.errors == messages | {"email": "Enter an email address."}
    error = get_error(Spec, data[0])
    assert error.detail.startswith("count: Zadejte číslo.\ncolor: Vyberte barvu.\n")
    assert "Could not convert 'x' in 'count'" in error.__notes__[0]


# Files


def test_form_with_a_file_has_the_right_encoding() -> None:
    enctype = 'enctype="multipart/form-data"'
    file = InputField(type="file", name="x")
    upper: Any = {"type": "FILE"}
    template: Any = t"Photo: {file}"
    forms = [
        Form(file),
        Form(InputField(name="y"), div(div(input(**upper)))),
        Form([p("Text"), file]),
        Form(template),
        Form(input(attrs={"type": "file"})),
        Form(*create_fields(spec=OrderAttrs)),
    ]
    for form in forms:
        assert form.to_html().count(enctype) == 1
        assert form.to_html() == form.to_html()

    assert "enctype" not in Form(InputField(name="file"), p("file")).to_html()
    for form in (
        Form(file, enctype="text/plain"),
        Form(file, attrs={"enctype": "text/plain"}),
    ):
        assert form.to_html().count("enctype") == 1
        assert 'enctype="text/plain"' in form.to_html()


def test_warning_about_a_text_instead_of_a_file(checks: None) -> None:
    class Spec(Attrs):
        photo: UploadFile

    with pytest.warns(FormEncodingWarning, match="enctype=") as caught:
        error = get_error(Spec, ("photo", "x.jpg"))
    assert caught[0].filename == __file__
    assert error.__notes__ == [str(caught[0].message)]
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        get_error(Spec)  # Only missing
        check_attributes(False)
        get_error(Spec, ("photo", "x.jpg"))


def test_value_that_is_not_offered() -> None:
    def get_options(value: Any, **attrs: Any) -> list[tuple[str, bool, str]]:
        options = [{"value": "red", "selected": True}, {"value": "blue"}]
        select_attrs: Any = {"options": options, **attrs}

        class Spec(Attrs):
            x: Annotated[Any, FieldMeta(kind="select", attrs=select_attrs)]

        html = render(create_fields({"x": value}, spec=Spec))
        found = re.findall('<option value="(.*?)"(.*?)>(.*?)</option>', html)
        return [(text, "selected" in rest, label) for text, rest, label in found]

    red, blue = ("red", False, "Red"), ("blue", False, "Blue")
    for attrs in ({}, {"size": 3}, {"multiple": True}):
        assert get_options("yu", **attrs) == [red, blue, ("yu", True, "Yu")]
    assert get_options(0) == [red, blue, ("0", True, "0")]
    assert get_options('"<')[-1] == ("&quot;&lt;", True, '"&lt;')
    assert get_options(["blue", "yu", "ab", "yu"], multiple=True) == [
        red,
        ("blue", True, "Blue"),
        ("yu", True, "Yu"),
        ("ab", True, "Ab"),
    ]
    # Options can have the value of an enum
    assert get_options(Color.BLUE) == [red, ("blue", True, "Blue")]


def get_options_of(type_: Any, value: Any, *values: Any, in_table: bool) -> Any:
    """Get the selected options, the number of all, and what Parser reads back."""
    options: Any = {"options": [{"value": item} for item in values]}
    meta = FieldMeta(kind="select", label=None, attrs=options)

    class Spec(Attrs):
        x: Annotated[type_, ColumnMeta(kind=meta) if in_table else meta]

    spec: Any = Spec
    if in_table:
        rows: Any = [{"x": value}]
        html = Table(*create_rows(rows, spec=spec)).to_html()
    else:
        html = render(create_fields({"x": value}, spec=spec, all_fields=True))
    selected = re.findall('<option value="([^"]*)"[^>]* selected=', html)
    parser: Any = Parser[spec]
    data = FormData([("x", text) for text in selected])
    return selected, html.count("<option"), parser(data).validate()["x"]


@pytest.mark.parametrize("in_table", [False, True])
def test_select_for_yes_and_no(in_table: bool) -> None:
    for yes, no in (
        ("true", "false"),
        ("True", "FALSE"),
        ("1", "0"),
        ("on", "off"),
        ("Yes", "No"),
        (True, False),
        (1, 0),
    ):
        for value, text in ((True, yes), (False, no)):
            result = get_options_of(bool, value, yes, no, in_table=in_table)
            assert result == ([str(text)], 2, value)
        result = get_options_of(bool | None, None, yes, no, in_table=in_table)
        assert result == ([""], 3, None)
    # An empty text means that nothing is chosen
    assert get_options_of(bool, False, "", "yes", in_table=in_table) == (
        ["False"],
        3,
        False,
    )


@pytest.mark.parametrize("in_table", [False, True])
def test_options_with_other_values_than_texts(in_table: bool) -> None:
    class Size(IntEnum):
        S = 1
        M = 2

    ids = UUID(int=1), UUID(int=2)
    for type_, value, other in (
        (int, 2, 1),
        (Decimal, Decimal("1.5"), Decimal(2)),
        (UUID, *ids),
        (Color, Color.RED, Color.BLUE),
        (Size, Size.M, Size.S),
        (date, date(2026, 1, 2), date(2026, 1, 3)),
    ):
        result = get_options_of(type_, value, other, value, in_table=in_table)
        assert result == ([str(value)], 2, value)
    result = get_options_of(Color, Color.RED, "blue", "red", in_table=in_table)
    assert result == (["red"], 2, Color.RED)


def test_labels_of_options_with_other_values() -> None:
    options: Any = {
        "options": [
            {"value": 1, "label": "Czechia"},
            {"value": 2},
            {"value": Color.RED},
            {"value": True},
        ]
    }
    meta = FieldMeta(kind="select", attrs=options)
    html = meta.format("x", 1).to_html()
    assert re.findall('<option value="(.*?)".*?>(.*?)<', html) == [
        ("1", "Czechia"),
        ("2", "2"),
        ("Color.RED", "Red"),
        ("True", "True"),
    ]
    assert options["options"][1] == {"value": 2}


def test_other_metadata_with_the_same_names() -> None:
    class Note:
        error_message = "Other"
        kind = "select"

    class Spec(Attrs):
        x: Annotated[int, Note()]
        y: Annotated[int, Note(), FieldMeta(error_message="Own")]

    error = get_error(Spec, ("x", ""), ("y", ""))
    assert error.errors == {"x": "Enter a whole number.", "y": "Own"}


def test_all_messages_are_documented() -> None:
    class Spec(Attrs):
        x: Annotated[str, get_select("a")]

    listed = re.findall('- "(.*)"', ValidationError.__doc__ or "")
    written = {*_MESSAGES.values(), "Enter a valid value.", "Fill in this field."}
    assert listed == sorted(written | {*get_error(Spec).errors.values()})


# Errors without a visible field


def test_errors_without_a_visible_field() -> None:
    class Spec(Attrs):
        id: int
        token: Annotated[str, FieldMeta(type="hidden")]
        name: Annotated[str, FieldMeta()]

    errors = {
        "id": "Enter a whole number.",
        "token": "Fill in this field.",
        "form": "Try <it> again.",
        "name": "Wrong",
        "other": "",
    }
    html = render(create_fields(FormData({"token": "x"}), spec=Spec, errors=errors))
    texts = re.findall('<p role="alert" class="form-error">(.*?)</p>', html)
    assert texts == [
        "id: Enter a whole number.",
        "token: Fill in this field.",
        "Try &lt;it&gt; again.",
    ]
    assert html.index("again") < html.index("<input")
    assert html.count("aria-invalid") == 1


# In an application


app = LudicApp()


@app.post("/orders")
def create_order(data: Parser[OrderAttrs]) -> p | Form:
    try:
        order = data.validate()
        if order["email"] == "used@example.com":
            raise ValidationError(errors={"email": "This email is already used."})
    except ValidationError as error:
        fields = create_fields(data.form_data, spec=OrderAttrs, errors=error.errors)
        return Form(*fields)
    return p(t"Ordered {order['amount']}")


def test_application() -> None:
    client = TestClient(app)
    data = {"amount": "2", "price": "9.90", "color": "red", "email": "used@example.com"}
    files = {"photo": ("x.jpg", b"x")}
    response = client.post("/orders", data=data, files=files)
    assert response.status_code == 200
    assert "This email is already used." in response.text
    assert response.text.count("form-error") == 1

    data["email"] = "ann@example.com"
    response = client.post("/orders", data=data, files=files)
    assert response.text == "<p>Ordered 2</p>"


def test_wrong_text_from_a_form_is_no_mistake_in_the_code(checks: None) -> None:
    data = FormData({"amount": "1,5"})
    with warnings.catch_warnings():
        warnings.simplefilter("error", InputValueWarning)
        html = render(create_fields(data, spec=OrderAttrs))
    assert 'value="1,5"' in html
    with pytest.warns(InputValueWarning):
        render(create_fields({"amount": "1,5"}, spec=OrderAttrs, all_fields=False))
