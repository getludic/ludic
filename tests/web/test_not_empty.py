"""A text that must not be empty, in the parser and in the form."""

import re
from typing import Annotated, Any, NotRequired

import pytest
from starlette.datastructures import FormData
from starlette.testclient import TestClient

from ludic.attrs import Attrs
from ludic.catalog.forms import FieldMeta, Fields, create_fields
from ludic.catalog.tables import ColumnMeta
from ludic.html import div, p
from ludic.web import LudicApp
from ludic.web.parsers import ListParser, Parser, ValidationError, not_empty

SIZES: Any = {"options": [{"value": "s"}, {"value": "m"}]}


class Book(Attrs):
    title: Annotated[str, not_empty, FieldMeta()]
    note: Annotated[str, FieldMeta(type="textarea", parser=not_empty)]
    size: Annotated[str, FieldMeta(kind="select", attrs=SIZES), not_empty]
    code: Annotated[str, ColumnMeta(kind=FieldMeta(parser=not_empty)), FieldMeta()]
    token: Annotated[str, not_empty, FieldMeta(type="hidden")]
    subtitle: Annotated[str, FieldMeta()]
    series: Annotated[str, not_empty, FieldMeta(attrs={"required": False})]


class Plain(Attrs):
    title: Annotated[str, not_empty]
    subtitle: str


def get_required(element: Any) -> list[str]:
    """Get the names of the fields that a browser wants to be filled in."""
    tags = re.findall("<(?:input|select|textarea) [^>]*>", element.to_html())
    return [
        name
        for tag in tags
        if 'required="required"' in tag
        for name in re.findall(' name="(.*?)"', tag)
    ]


@pytest.mark.parametrize("text", ["", " ", "\t\n", "\u00a0"])
def test_empty_text(text: str) -> None:
    with pytest.raises(ValidationError) as error:
        Parser[Plain](FormData({"title": text, "subtitle": ""})).validate()
    assert error.value.errors == {"title": "Fill in this field."}
    assert error.value.detail == "title: Fill in this field."
    with pytest.raises(ValidationError, match="title: Fill in this field."):
        ListParser[Plain](
            FormData({"title:_id:1": text, "subtitle:_id:1": ""})
        ).validate()


def test_text_stays_as_it_was_written() -> None:
    data = FormData({"title": " Emma\n", "subtitle": " "})
    assert Parser[Plain](data).validate() == {"title": " Emma\n", "subtitle": " "}


def test_with_other_functions_and_types() -> None:
    class Spec(Attrs):
        first: Annotated[str, str.strip, not_empty]
        year: Annotated[int, not_empty]
        note: NotRequired[Annotated[str, not_empty]]
        city: Annotated[str, not_empty, FieldMeta(error_message="Vyplňte město.")]

    data = FormData({"first": " Ann ", "year": "5", "city": "Brno"})
    assert Parser[Spec](data).validate() == {"first": "Ann", "year": 5, "city": "Brno"}
    data = FormData({"first": " ", "year": " ", "note": "", "city": " "})
    with pytest.raises(ValidationError) as error:
        Parser[Spec](data).validate()
    assert error.value.errors == {
        "first": "Fill in this field.",
        "year": "Enter a whole number.",
        "note": "Fill in this field.",
        "city": "Vyplňte město.",
    }


def test_field_is_required() -> None:
    names = ["title", "note", "size", "code"]
    assert get_required(div(*create_fields(spec=Book))) == names
    field = Fields(spec=Book)
    assert get_required(div(*map(field, Book.__annotations__))) == names

    field = Fields(spec=Plain)
    assert get_required(field("title")) == ["title"]
    assert get_required(field("title", required=False)) == []
    assert get_required(field("title", type="radio", options=["a", "b"])) == [
        *("title", "title")
    ]
    assert get_required(field("subtitle")) == get_required(field("other")) == []
    assert get_required(Fields()("title")) == []


def test_value_from_the_address() -> None:
    app = LudicApp()

    @app.get("/")
    def search(q: Annotated[str, not_empty] = "all") -> p:
        return p(q)

    client = TestClient(app)
    assert client.get("/?q=tea").text == "<p>tea</p>"
    assert client.get("/").text == "<p>all</p>"
    response = client.get("/?q=%20")
    assert (response.status_code, response.text) == (400, "q: Fill in this field.")
