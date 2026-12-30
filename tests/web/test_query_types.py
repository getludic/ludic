"""Which parameters with ``X | None`` get a text from the query of the address."""

from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from typing import TYPE_CHECKING, Annotated, Any, Literal, NewType, override
from uuid import UUID

import pytest
from starlette.testclient import TestClient

from ludic.attrs import NoAttrs
from ludic.html import p
from ludic.web import Endpoint, LudicApp, Request

if TYPE_CHECKING:
    from pathlib import Path as HiddenPath


class Book:
    pass


class Title(str):
    pass


class Color(Enum):
    RED = "red"


# In Python 3.12, ``Literal[...] | None`` is not a ``UnionType``, but a name for
# it is one.
type Kind = Literal["x"]
NewName = NewType("NewName", str)
type Name = NewName
NewShelf = NewType("NewShelf", Book)
type Shelf = NewShelf
type Query = str
type Page = Annotated[int, "The page"]
type Either = Book | str
type KindOrBook = Literal["x"] | Book
type Books = list[Book]
type Hidden = HiddenPath


def get(annotation: Any, url: str, *default: Any) -> str:
    def show(value: Any) -> p:
        return p(repr(value))

    show.__annotations__["value"] = annotation
    show.__defaults__ = default
    app = LudicApp()
    app.get("/")(show)
    response = TestClient(app).get(url)
    assert response.status_code == 200
    text: str = response.text
    return text.removeprefix("<p>").removesuffix("</p>")


@pytest.mark.parametrize(
    "type_",
    [
        str,
        Title,
        int,
        float,
        bool,
        Decimal,
        date,
        datetime,
        time,
        UUID,
        Kind,
        Color,
        Any,
        object,
        Name,
        Query,
        Page,
        Either,
        KindOrBook,
    ],
)
def test_types_that_a_text_can_be(type_: Any) -> None:
    for default in ((), (None,), ("default",)):
        assert get(type_ | None, "/?value=x", *default) == "'x'"
        assert get(type_ | None, "/?value=", *default) == "''"
        assert get(type_ | None, "/", *default) == repr((*default, None)[0])


@pytest.mark.parametrize(
    "type_",
    [
        Book,
        Shelf,
        Books,
        Hidden,
        list[str],
        dict[str, str],
        tuple,
        bytes,
        type[str],
        Request,
    ],
)
def test_types_that_a_text_cannot_be(type_: Any) -> None:
    for url in ("/", "/?value=x", "/?value=", "/?value=x&value=y"):
        assert get(type_ | None, url) == "None"
        assert get(type_ | None, url, None) == "None"
        assert get(type_ | None, url, "default") == "'default'"


def test_method_of_an_endpoint() -> None:
    app = LudicApp()

    @app.endpoint("/")
    class Shelves(Endpoint[NoAttrs]):
        @classmethod
        def get(
            cls,
            book: Book | None = None,
            tags: list[str] | None = None,
            name: str | None = None,
        ) -> p:
            return p(repr((book, tags, name)))

        @override
        def render(self) -> p:
            return p()

    response = TestClient(app).get("/?book=a&tags=b&name=c")
    assert response.text == "<p>(None, None, 'c')</p>"


def test_value_from_the_path() -> None:
    app = LudicApp()

    @app.get("/{value}")
    def show(value: Book | None = None) -> p:
        return p(repr(value))

    assert TestClient(app).get("/a?value=b").text == "<p>'a'</p>"
