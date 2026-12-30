"""Parameters of handlers that get their values from the query of the address."""

import asyncio
import functools
from collections.abc import Callable
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum, StrEnum
from html import unescape
from typing import TYPE_CHECKING, Annotated, Any, Literal, NewType, override
from uuid import UUID

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocket

from ludic.annotations import read_field
from ludic.attrs import Attrs, NoAttrs
from ludic.catalog.forms import FieldMeta
from ludic.html import p
from ludic.web import Endpoint, LudicApp, Request
from ludic.web.conversions import convert
from ludic.web.datastructures import QueryParams
from ludic.web.endpoints import HTTPEndpoint
from ludic.web.exceptions import BadRequestError, ClientError, NotFoundError
from ludic.web.parsers import Parser, ValidationError
from ludic.web.responses import extract_from_request

if TYPE_CHECKING:
    from pathlib import Path as HiddenPath

ID = "12345678-1234-5678-1234-567812345678"


class Color(Enum):
    RED = "red"
    BLUE = "blue"


type Page = int
type Tags = list[str]


class Book:
    pass


class Title(str):
    pass


Name = NewType("Name", str)
BookId = NewType("BookId", int)
Shelf = NewType("Shelf", Book)
type Either = Book | str
type Books = list[Book]
type Hidden = HiddenPath


def small(text: str) -> int:
    if int(text) > 100:
        raise ValidationError("At most 100")
    return int(text)


def lower(text: str) -> str:
    if not text.isalpha():
        raise ValueError(text)
    return text.lower()


type Small = Annotated[int, small]
type Checked[X] = Annotated[X, small]


def create_client(handler: Any, path: str = "/") -> TestClient:
    app = LudicApp()
    app.add_route(path, handler)
    return TestClient(app)


def create_handler(annotation: Any, *default: Any) -> Callable[..., p]:
    def show(value: Any) -> p:
        return p(repr(value))

    show.__annotations__["value"] = annotation
    show.__defaults__ = default
    return show


def get(client: TestClient, url: str) -> str:
    response = client.get(url)
    assert response.status_code == 200, response.text
    text: str = response.text
    return text.removeprefix("<p>").removesuffix("</p>")


TYPES: list[tuple[Any, str, Any, str]] = [
    (int, "2", 2, "Enter a whole number."),
    (Page, "2", 2, "Enter a whole number."),
    (float, "2.5", 2.5, "Enter a number."),
    (Decimal, "2.50", Decimal("2.50"), "Enter a number."),
    (date, "2026-01-02", date(2026, 1, 2), "Enter a date."),
    (
        datetime,
        "2026-01-02T03:04",
        datetime(2026, 1, 2, 3, 4),
        "Enter a date and a time.",
    ),
    (time, "03:04", time(3, 4), "Enter a time."),
    (UUID, ID, UUID(ID), "Enter a valid value."),
    (Literal[1, "all"], "1", 1, "Choose one of the options."),
    (Color, "red", Color.RED, "Choose one of the options."),
]


@pytest.mark.parametrize(("type_", "text", "value", "message"), TYPES)
def test_types_that_forms_convert(
    type_: Any, text: str, value: Any, message: str
) -> None:
    for annotation in (type_, type_ | None):
        handler = create_handler(annotation, "default")
        extracted = asyncio.run(
            extract_from_request(
                handler,
                Request(
                    {
                        "type": "http",
                        "headers": [],
                        "query_string": f"value={text}".encode(),
                    }
                ),
            )
        )
        assert extracted == {"value": value}
        client = create_client(handler)
        for url in ("/", "/?value=", "/?value=%20", "/?other=1"):
            assert get(client, url) == "'default'"
        response = client.get("/?value=wrong")
        assert (response.status_code, response.text) == (400, f"value: {message}")


def test_text() -> None:
    client = create_client(create_handler(str, "default"))
    assert get(client, "/") == "'default'"
    assert get(client, "/?value=ann") == "'ann'"
    assert get(client, "/?value=") == "''"
    assert get(client, "/?value=%20") == "' '"
    client = create_client(create_handler(str | None, None))
    assert get(client, "/") == "None"
    assert get(client, "/?value=") == "''"


def test_bool() -> None:
    client = create_client(create_handler(bool, True))
    for text, value in {"0": False, "off": False, "": True, "on": True}.items():
        assert get(client, f"/?value={text}") == repr(value)


@pytest.mark.parametrize(
    ("type_", "message"),
    [
        (str, "Fill in this field."),
        (bool, "Fill in this field."),
        (int, "Enter a whole number."),
        (Color, "Choose one of the options."),
    ],
)
def test_without_a_default_value(type_: Any, message: str) -> None:
    response = create_client(create_handler(type_)).get("/")
    assert (response.status_code, response.text) == (400, f"value: {message}")
    client = create_client(create_handler(type_ | None))
    assert get(client, "/") == "None"


def test_empty_value_without_a_default_value() -> None:
    assert create_client(create_handler(int)).get("/?value=").status_code == 400
    assert get(create_client(create_handler(int | None)), "/?value=") == "None"
    assert get(create_client(create_handler(str)), "/?value=") == "''"


@pytest.mark.parametrize(
    "text", ["9" * 5000, "nan", "inf", "1e999", "1e999999999", "%00", "<script>"]
)
def test_the_error_does_not_repeat_the_value(text: str) -> None:
    for type_ in (int, float, Decimal):
        response = create_client(create_handler(type_, 1)).get(
            "/", params={"value": text}
        )
        assert response.status_code == 400
        assert text not in response.text


def test_name_with_an_underscore_is_never_filled() -> None:
    def show(_admin: bool = False, _name: str | None = "a", *, _other: str | None) -> p:
        return p(repr((_admin, _name, _other)))

    client = create_client(show)
    for url in ("/", "/?_admin=1&_name=b&_other=c"):
        assert get(client, url) == "(False, 'a', None)"


def test_the_last_value_of_the_same_name() -> None:
    client = create_client(create_handler(int, 1))
    assert get(client, "/?value=abc&value=3") == "3"
    assert get(client, "/?value=3&value=") == "1"
    assert client.get("/?value=3&value=abc").status_code == 400


def test_the_path_wins() -> None:
    client = create_client(create_handler(int, 1), "/{value:int}")
    for query in ("value=2", "value=abc", "value="):
        assert get(client, f"/7?{query}") == "7"


def test_other_parameters_stay_as_they_were() -> None:
    def show(  # type: ignore[no-untyped-def]
        first: int = 1,
        /,
        untyped=2,
        items: frozenset[bytes] = frozenset(),
        *args: str,
        params: QueryParams,
        request: Request,
        **kwargs: int,
    ) -> p:
        assert params == request.query_params
        return p(repr((first, untyped, items, args, kwargs)))

    client = create_client(show)
    url = "/?first=5&untyped=5&items=5&args=5&kwargs=5&more=5"
    assert get(client, url) == "(1, 2, frozenset(), (), {})"


@pytest.mark.parametrize("type_", [Title, Name, Either, Any, object])
def test_optional_type_that_a_text_can_be(type_: Any) -> None:
    for default in ((), (None,), ("default",)):
        client = create_client(create_handler(type_ | None, *default))
        assert get(client, "/?value=a") == "'a'"
        assert get(client, "/?value=") == "''"
        assert get(client, "/") == repr((*default, None)[0])


@pytest.mark.parametrize(
    "type_",
    [
        Book,
        Shelf,
        Books,
        Hidden,
        list[Hidden],
        dict[str, str],
        tuple,
        bytes,
        type[str],
        set[bytes],
        Request,
    ],
)
@pytest.mark.filterwarnings("ignore::ludic.checks.UnfilledParameterWarning")
def test_optional_type_that_a_text_cannot_be(type_: Any) -> None:
    for default in ((), (None,), ("default",)):
        client = create_client(create_handler(type_ | None, *default))
        for url in ("/", "/?value=a", "/?value=", "/?value=a&value=b"):
            assert get(client, url) == repr((*default, None)[0])


def test_list() -> None:
    for type_ in (list[str], list[str] | None, Tags):
        client = create_client(create_handler(type_, ["default"]))
        assert get(client, "/?value=red&value=blue") == "['red', 'blue']"
        assert get(client, "/?value=red") == "['red']"
        assert get(client, "/?value=") == "['']"
        assert get(client, "/") == "['default']"
    client = create_client(create_handler(list[int] | None, None))
    assert get(client, "/?value=1&value=&value=3") == "[1, 3]"
    assert get(client, "/?value=") == get(client, "/") == "None"
    response = client.get("/?value=1&value=abc")
    assert (response.status_code, response.text) == (
        400,
        "value: Enter a whole number.",
    )


def test_list_without_a_default_value() -> None:
    client = create_client(create_handler(list[Color]))
    assert get(client, "/") == get(client, "/?value=") == "[]"
    assert "BLUE" in get(client, "/?value=red&value=blue")
    assert client.get("/?value=red&value=x").text == "value: Choose one of the options."
    assert get(create_client(create_handler(list[int] | None)), "/") == "None"


@pytest.mark.filterwarnings("ignore::ludic.checks.UnfilledParameterWarning")
def test_list_of_what_a_form_cannot_convert() -> None:
    for type_ in (
        Hidden,
        list[Hidden],
        list[Book],
        list[list[str]],
        list[dict[str, str]],
        list,
    ):
        client = create_client(create_handler(type_, []))
        assert get(client, "/?value=a") == "[]"


def test_empty_text_that_is_an_option() -> None:
    class State(StrEnum):
        ALL = ""
        PAID = "paid"

    for type_ in (Literal["", "paid"], State):
        for annotation in (type_, type_ | None):
            client = create_client(create_handler(annotation, "default"))
            value = repr(convert(read_field(type_), ""))
            assert unescape(get(client, "/?value=")) == value
            assert get(client, "/?value=%20") == get(client, "/") == "'default'"
        assert create_client(create_handler(type_)).get("/?value=").status_code == 200
        client = create_client(create_handler(list[type_], []))  # type: ignore[valid-type]
        assert get(client, "/?value=&value=paid").count("paid") >= 1


@pytest.mark.parametrize(
    "annotation",
    [
        Annotated[int, small],
        Annotated[int, "At most 100", small],
        Annotated[int, FieldMeta(parser=small)],
        Annotated[int, small] | None,
        Annotated[int | None, small],
        Small,
        Small | None,
        Checked[int],
        Checked[int] | None,
        Annotated[int, small, abs],
        Annotated[int, FieldMeta(), small],
    ],
)
def test_function_of_a_type(annotation: Any) -> None:
    client = create_client(create_handler(annotation, 5000))
    assert get(client, "/?value=5") == "5"
    # It does not run for the default value
    assert get(client, "/") == get(client, "/?value=") == "5000"
    for text, message in {
        "5000": "At most 100",
        "5&value=5000": "At most 100",
        "abc": "Enter a whole number.",
    }.items():
        response = client.get(f"/?value={text}")
        assert (response.status_code, response.text) == (400, f"value: {message}")
    # But it runs for a parameter of the path
    client = create_client(create_handler(annotation, 1), "/{value:int}")
    assert get(client, "/5?value=6") == "5"
    response = client.get("/5000?value=5")
    assert (response.status_code, response.text) == (404, "At most 100")


def test_function_of_a_type_without_a_default_value() -> None:
    client = create_client(create_handler(Small))
    assert get(client, "/?value=5") == "5"
    assert client.get("/").text == "value: Enter a whole number."
    assert client.get("/?value=5000").text == "value: At most 100"
    assert get(create_client(create_handler(Small | None)), "/") == "None"


def find_course(number: int) -> int:
    if number == 5:
        return number
    if number == 6:
        raise ClientError("It is full", status_code=409)
    try:
        raise NotFoundError("No such course")
    except NotFoundError as error:
        if number == 7:
            raise ValidationError("Choose another one") from error
        raise


def test_function_that_raises_an_error_with_a_status() -> None:
    """The same function gives the same answer in the path and in the query."""
    course = Annotated[int, find_course]
    expected = {"99": (404, "No such course"), "6": (409, "It is full")}
    for annotation in (course, course | None, list[course]):
        client = create_client(create_handler(annotation))
        assert client.get("/?value=5").status_code == 200
        for text, answer in expected.items():
            response = client.get(f"/?value={text}")
            assert (response.status_code, response.text) == answer
        response = client.get("/?value=7")
        assert (response.status_code, response.text) == (
            400,
            "value: Choose another one",
        )
    client = create_client(create_handler(course), "/{value}")
    for text, answer in expected.items():
        response = client.get(f"/{text}")
        assert (response.status_code, response.text) == answer


def test_error_with_a_status_in_a_form_is_one_of_its_field() -> None:
    class Booking(Attrs):
        course: Annotated[int, find_course]

    app = LudicApp()

    @app.post("/")
    def book(data: Parser[Booking]) -> p:
        return p(repr(data.validate()))

    response = TestClient(app).post("/", data={"course": "99"})
    assert (response.status_code, response.text) == (
        400,
        "course: Enter a valid value.",
    )


def test_function_for_the_items_of_a_list() -> None:
    for item in (Small, Annotated[int, small], Annotated[int, FieldMeta(parser=small)]):
        for annotation in (list[item], list[item] | None):  # type: ignore[valid-type]
            client = create_client(create_handler(annotation, [5000]))
            assert get(client, "/?value=1&value=&value=2") == "[1, 2]"
            assert get(client, "/") == "[5000]"
            response = client.get("/?value=1&value=5000")
            assert (response.status_code, response.text) == (400, "value: At most 100")
    assert get(create_client(create_handler(list[Small])), "/") == "[]"
    client = create_client(create_handler(Annotated[list[str], str.split], []))
    assert get(client, "/?value=a+b") == "['a', 'b']"


def test_function_of_a_text() -> None:
    client = create_client(create_handler(Annotated[str, lower], "Default"))
    assert get(client, "/?value=ANN") == "'ann'"
    assert get(client, "/") == "'Default'"
    for text in ("", "1"):  # An empty text is a value too
        assert client.get(f"/?value={text}").status_code == 400
    assert "<b>" not in client.get("/?value=<b>").text
    client = create_client(create_handler(Annotated[str | None, str.strip], "a"))
    assert get(client, "/?value=%20b%20") == "'b'"
    assert get(client, "/?value=%20") == "None"  # As in a form
    for type_, function in ((Title, Title), (Name, lower)):
        annotation = Annotated[type_, function] | None  # type: ignore[valid-type]
        client = create_client(create_handler(annotation, None))
        assert get(client, "/?value=ann") == "'ann'"
    assert client.get("/?value=1").text == "value: Enter a valid value."


def test_new_type_is_read_as_its_type() -> None:
    small_id = NewType("small_id", Annotated[int, small])
    for annotation in (BookId, BookId | None, small_id, list[BookId]):
        is_list = annotation == list[BookId]
        client = create_client(create_handler(annotation))
        assert get(client, "/?value=5") == ("[5]" if is_list else "5")
        assert client.get("/?value=x").status_code == 400
        client = create_client(create_handler(annotation, "default"))
        assert get(client, "/") == "'default'"


@pytest.mark.parametrize(
    ("annotation", "values"),
    [
        (int | str, {"5": 5, "ann": "ann", "5.5": "5.5", "": ""}),
        (str | int, {"5": "5", "": ""}),
        (int | date | None, {"5": 5, "2026-01-02": date(2026, 1, 2), "": None}),
        (Literal["all"] | int, {"all": "all", "5": 5}),
        (BookId | Literal[""], {"5": 5, "": ""}),
        (Book | str, {"5": "5"}),
        (Book | int | Name, {"5": 5, "ann": "ann"}),
        (Either | int, {"5": "5"}),
        (list[int | str], {"5": [5], "ann": ["ann"]}),
    ],
)
def test_first_type_of_a_union_that_fits(
    annotation: Any, values: dict[str, Any]
) -> None:
    required = create_client(create_handler(annotation))
    optional = create_client(create_handler(annotation, "default"))
    for text, value in values.items():
        expected = p(repr(value)).to_html()[3:-4]
        assert get(required, f"/?value={text}") == expected
        if value is not None:
            assert get(optional, f"/?value={text}") == expected
    assert get(optional, "/") == "'default'"


def test_union_without_a_type_that_fits() -> None:
    client = create_client(create_handler(int | date))
    assert client.get("/?value=x").text == "value: Enter a valid value."
    for url in ("/", "/?value="):
        assert client.get(url).status_code == 400
    # A text cannot be any of them, so nobody but the code gives it
    client = create_client(create_handler(Book | None))
    assert get(client, "/?other=x") == "None"


def test_function_of_one_type_in_a_union() -> None:
    for annotation in (
        Annotated[int, small] | Annotated[str, lower],
        Checked[int] | Annotated[str, lower],
        Annotated[int, FieldMeta(parser=small)] | Annotated[str, lower] | None,
    ):
        client = create_client(create_handler(annotation, None))
        assert get(client, "/?value=5") == "5"
        assert get(client, "/?value=Ann") == "'ann'"
        assert get(client, "/") == "None"
        assert client.get("/?value=5000").text == "value: At most 100"
        client = create_client(create_handler(list[annotation], []))  # type: ignore[valid-type]
        assert get(client, "/?value=5&value=Ann") == "[5, 'ann']"
        assert client.get("/?value=5&value=5000").status_code == 400
    # The first part that takes the text, and a ``str`` takes every one
    client = create_client(create_handler(Annotated[int, small] | str))
    assert get(client, "/?value=5000") == "'5000'"
    client = create_client(create_handler(str | Annotated[int, small]))
    assert get(client, "/?value=5") == "'5'"
    client = create_client(create_handler(Annotated[str, lower] | int | None))
    assert get(client, "/?value=") == get(client, "/") == "None"
    # Without a function, it is like ``int | str``
    client = create_client(create_handler(Annotated[int, FieldMeta()] | str))
    assert get(client, "/?value=5") == "5"
    client = create_client(create_handler(Annotated[int, small] | date))
    assert client.get("/?value=ann").text == "value: Enter a valid value."
    client = create_client(create_handler(Annotated[int | str, small]))
    assert get(client, "/?value=5") == "5"
    assert client.get("/?value=5000").text == "value: At most 100"


def test_function_that_returns_another_type() -> None:
    client = create_client(create_handler(Annotated[int, lambda text: [text]], 1))
    assert client.get("/?value=5").text == "value: Enter a valid value."


def test_field_without_its_own_function() -> None:
    meta = FieldMeta(error_message="Which page?")
    client = create_client(create_handler(Annotated[int, meta], 1))
    assert get(client, "/?value=5") == "5"
    assert client.get("/?value=abc").text == "value: Which page?"
    options: Any = [{"label": "Red", "value": "red"}]
    meta = FieldMeta(kind="select", attrs={"options": options})
    client = create_client(create_handler(Annotated[str, meta], "blue"))
    assert get(client, "/?value=red") == "'red'"
    assert get(client, "/?value=") == "'blue'"  # Nothing is chosen


def test_annotated_with_something_else() -> None:
    def show(
        request: Annotated[Request, "doc"],
        page: Annotated[int, "The page", 5] = 1,
        name: Annotated[str | None, "doc"] = None,
        book: Annotated[Book, lower] | None = None,
    ) -> p:
        return p(repr((request.url.path, page, name, book)))

    client = create_client(show)
    assert get(client, "/") == "('/', 1, None, None)"
    assert get(client, "/?page=2&name=&book=a") == "('/', 2, '', None)"
    assert client.get("/?page=abc").text == "page: Enter a whole number."


def test_methods_of_endpoints() -> None:
    class Rooms(Endpoint[NoAttrs]):
        @classmethod
        def get(cls, page: int = 1) -> p:
            return p(repr(page))

        @classmethod
        def post(cls, size: int = 5) -> p:
            return p(repr(size))

        @override
        def render(self) -> p:
            return p()

    class Plain(HTTPEndpoint):
        def get(self, page: int = 1) -> p:
            return p(repr(page))

    for endpoint in (Rooms, Plain):
        client = create_client(endpoint)
        # Twice, because the signature is remembered
        assert [get(client, "/?page=2"), get(client, "/?page=3")] == ["2", "3"]
        assert get(client, "/") == "1"
        assert client.get("/?page=abc").text == "page: Enter a whole number."
    assert create_client(Rooms).post("/?size=7&page=abc").text == "<p>7</p>"


def test_websocket() -> None:
    def connect(
        socket: WebSocket, room: int = 1, name: str | None = None, _key: str = ""
    ) -> None: ...

    def extract(query: bytes) -> dict[str, Any]:
        scope = {"type": "websocket", "headers": [], "query_string": query}
        socket = WebSocket(scope, receive=None, send=None)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
        result = asyncio.run(extract_from_request(connect, socket))
        assert result.pop("socket") is socket
        return result

    assert extract(b"room=2&name=ann&_key=x") == {"room": 2, "name": "ann"}
    assert extract(b"room=") == {}
    with pytest.raises(BadRequestError, match="room: Enter a whole number"):
        extract(b"room=abc")


def decorated(**given: Any) -> Callable[[Callable[..., p]], Callable[..., p]]:
    """Create a decorator that gives values to a handler if nothing else does."""

    def decorator(handler: Callable[..., p]) -> Callable[..., p]:
        @functools.wraps(handler)
        def wrapper(request: Request, **kwargs: Any) -> p:
            return handler(request, **(given | kwargs))

        return wrapper

    return decorator


def test_decorator_can_give_a_value_without_a_default() -> None:
    @decorated(tags=["a"])
    def with_list(request: Request, tags: list[str]) -> p:
        return p(repr(tags))

    assert get(create_client(with_list), "/?tags=b") == "['a']"

    @decorated(user_id=7)
    def show(request: Request, user_id: int, q: str = "", page: int = 1) -> p:
        return p(repr((user_id, q, page)))

    client = create_client(show)
    assert get(client, "/") == "(7, '', 1)"
    assert get(client, "/?user_id=1&q=ann&page=2") == "(7, 'ann', 2)"
    assert client.get("/?page=abc").status_code == 400


def test_default_value_behind_a_decorator_comes_from_the_address_on_purpose() -> None:
    """Ludic cannot know that only the decorator should set ``is_admin``.

    It looks the same as ``q: str = ""`` of a search behind ``@login_required``, which
    has to work. The way out is a name that starts with ``_``.
    """

    @decorated()
    def by_visitor(request: Request, is_admin: bool = False) -> p:
        return p(repr(is_admin))

    @decorated()
    def by_decorator(request: Request, _is_admin: bool = False) -> p:
        return p(repr(_is_admin))

    @decorated(_is_admin=True)
    def for_admins(request: Request, _is_admin: bool = False) -> p:
        return p(repr(_is_admin))

    assert get(create_client(by_visitor), "/?is_admin=true") == "True"
    assert get(create_client(by_decorator), "/?_is_admin=true") == "False"
    assert get(create_client(for_admins), "/?_is_admin=false") == "True"
