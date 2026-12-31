import functools
import warnings
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import Enum, IntEnum
from pathlib import Path
from typing import Annotated, Any, override
from uuid import UUID

import pytest
from pydantic import BaseModel
from starlette.convertors import CONVERTOR_TYPES, Convertor
from starlette.testclient import TestClient

from ludic.attrs import NoAttrs
from ludic.base import BaseElement
from ludic.checks import (
    LudicWarning,
    PathParameterWarning,
    PathValueWarning,
    UnfilledParameterWarning,
    check_attributes,
)
from ludic.html import p
from ludic.web import Endpoint, LudicApp, Request
from ludic.web.datastructures import QueryParams
from ludic.web.endpoints import HTTPEndpoint
from ludic.web.handler_checks import check_query
from ludic.web.routing import Mount, Route

app = LudicApp()


@app.get("/number")
def number(page: int = 1) -> p:
    return p(str(page))


@app.get("/untyped")
def untyped(page=1) -> p:  # type: ignore[no-untyped-def]
    return p(str(page))


@app.get("/set")
def with_set(page: frozenset[bytes] = frozenset()) -> p:
    return p(*map(str, page))


def with_user(handler: Callable[..., p]) -> Callable[..., p]:
    @functools.wraps(handler)
    def wrapper(**kwargs: Any) -> p:
        return handler(**kwargs, user_id=7)

    return wrapper


@app.get("/given")
@with_user
def given(user_id: int) -> p:
    return p(str(user_id))


@app.get("/optional")
def optional(page: int | None) -> p:
    return p(str(page))


@app.get("/private")
def private(_page: int = 1) -> p:
    return p(str(_page))


@app.get("/text")
def text(page: str | None = "1") -> p:
    return p(str(page))


@app.get("/request")
def with_request(request: Request, params: QueryParams, size: int = 10) -> p:
    return p(params.get("page", ""), str(size))


@app.get("/path/{page:int}")
def path(page: int) -> p:
    return p(str(page))


@app.get("/rest")
def rest(*args: str, **page: str) -> p:
    return p("rest")


@app.endpoint("/endpoint")
class Item(Endpoint[NoAttrs]):
    @classmethod
    def get(cls, page: Any = 1) -> p:
        return p(str(page))

    @override
    def render(self) -> p:
        return p()


client = TestClient(app)


@pytest.fixture(autouse=True)
def checks() -> Iterator[None]:
    was_enabled = BaseElement._init_element.__name__ == "_init_checked"
    check_attributes()
    yield
    check_attributes(was_enabled)


def test_parameter_that_is_not_filled() -> None:
    with pytest.warns(LudicWarning) as caught:
        assert client.get("/untyped?page=2").text == "<p>1</p>"
    (item,) = [item for item in caught if item.category is UnfilledParameterWarning]
    assert str(item.message) == (
        "untyped() does not get 'page' from the query of the URL, so it has its "
        'default value. Write page: str = "" or another type that forms can convert, '
        "or read it from params: QueryParams."
    )
    assert item.filename == __file__
    assert item.lineno == untyped.__code__.co_firstlineno


def test_type_that_a_form_cannot_convert() -> None:
    with pytest.warns(UnfilledParameterWarning, match=r"^with_set\(\) .* 'page'"):
        assert client.get("/set?page=2").text == "<p></p>"


def test_type_that_a_text_cannot_be() -> None:
    def show(page: dict[str, str] | None = None, *, other: Request | None) -> p:
        return p(repr((page, other)))

    app = LudicApp()
    app.get("/")(show)
    with pytest.warns(UnfilledParameterWarning) as caught:
        assert TestClient(app).get("/?page=2&other=3").text == "<p>(None, None)</p>"
    messages = [str(item.message) for item in caught]
    assert messages[0] == (
        "show() does not get 'page' from the query of the URL, because a text cannot "
        "be dict[str, str] | None. If it should come from there, read it from params: "
        "QueryParams."
    )
    assert messages[1].startswith("show() does not get 'other' from the query")
    assert len(messages) == 2


def test_method_of_an_endpoint() -> None:
    with pytest.warns(UnfilledParameterWarning, match=r"^get\(\) .* 'page'"):
        client.get("/endpoint?page=2")


@pytest.mark.parametrize(
    "url",
    [
        "/number",
        "/number?page=2",
        "/number?other=2",
        "/private?_page=2",
        "/optional?page=",
        "/optional?page=2",
        "/given?user_id=2",
        "/text?page=2",
        "/request?page=2",
        "/path/3?page=2",
        "/rest?args=1&page=2",
    ],
)
def test_no_false_alarm(url: str) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert client.get(url).status_code == 200


def test_handler_that_is_not_a_function() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        check_query(functools.partial(number), {}, {"page": "2"})


def test_nothing_when_the_checks_are_off() -> None:
    check_attributes(False)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert client.get("/untyped?page=2").text == "<p>1</p>"


def create_handler(annotation: Any) -> Any:
    def show(id: Any) -> p:
        return p(repr(id))

    show.__annotations__["id"] = annotation
    return show


static = LudicApp()
static.mount("/static", LudicApp(), name="static")


def test_query_in_a_parameter_of_a_path() -> None:
    with pytest.warns(PathValueWarning) as caught:
        url = static.url_path_for("static", path="style.css?v=3")
    assert url == "/static/style.css%3Fv=3"
    (item,) = caught
    assert str(item.message) == (
        "The address has path='style.css?v=3', where the '?' is quoted, because it is "
        "a part of the path. If '?v=3' is a query, add it after the address: "
        "f\"{request.url_path_for(..., path='style.css')}?v=3\"."
    )
    assert issubclass(item.category, LudicWarning)
    assert item.filename == __file__


def test_query_in_a_parameter_of_a_request() -> None:
    """Also the methods of an endpoint warn at the line that calls them."""

    class Links(Endpoint[NoAttrs]):
        @classmethod
        def get(cls) -> Links:
            return cls()

        @override
        def render(self) -> p:
            assert self.request
            url = self.request.url_path_for("static", path="a.css?v=3")
            return p(url, self.url_for("static", path="b.css?v=3").path)

    app = LudicApp(routes=[Mount("/static", app=LudicApp(), name="static")])
    app.add_route("/", Links)
    with pytest.warns(PathValueWarning) as caught:
        TestClient(app).get("/")
    assert [item.filename for item in caught] == [__file__, __file__]


def test_none_in_a_path() -> None:
    app = LudicApp(routes=[Route("/users/{id}", create_handler(Any), name="user")])
    with pytest.warns(PathValueWarning) as caught:
        assert app.url_path_for("user", id=None) == "/users/None"
    (item,) = caught
    assert str(item.message) == (
        "The address has id=None, so its path has the text 'None'. Is it an object "
        "that is not saved yet?"
    )
    assert item.filename == __file__


@dataclass
class Game:
    id: int


class Plain:
    pass


class Slug:
    @override
    def __str__(self) -> str:
        return "chess"


class Color(Enum):
    RED = "red"


class Level(IntEnum):
    LOW = 1


items = LudicApp(routes=[Route("/games/{game}", create_handler(Any), name="game")])


@pytest.mark.parametrize(
    ("value", "advice"),
    [
        (Game(1), "game.id"),
        (Plain(), "game.id"),
        ({"id": 1}, 'game["id"]'),
        ([1, 2], "game.id"),
        (Game, "game.id"),
    ],
)
def test_object_in_a_path(value: Any, advice: str) -> None:
    check_attributes(False)
    url = items.url_path_for("game", game=value)
    check_attributes()
    with pytest.warns(PathValueWarning) as caught:
        assert items.url_path_for("game", game=value) == url
    (item,) = caught
    assert str(item.message) == (
        f"The address has the whole {type(value).__name__} as 'game', and the handler "
        f"cannot read that. Write what the handler reads, such as game={advice}."
    )
    assert item.filename == __file__


def test_no_false_alarm_about_an_object(monkeypatch: pytest.MonkeyPatch) -> None:
    class GameConvertor(Convertor[Game]):
        regex = "[0-9]+"

        @override
        def convert(self, value: str) -> Game:
            return Game(int(value))

        @override
        def to_string(self, value: Game) -> str:
            return str(value.id)

    monkeypatch.setitem(CONVERTOR_TYPES, "game", GameConvertor())
    route = Route("/{game:game}", create_handler(Any), name="game")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert LudicApp(routes=[route]).url_path_for("game", game=Game(5)) == "/5"
        for value in (
            "chess",
            5,
            2.5,
            True,
            Decimal("2.5"),
            date(2026, 1, 5),
            timedelta(1),
            UUID(int=1),
            Color.RED,
            Level.LOW,
            Path("chess"),
            Slug(),
        ):
            items.url_path_for("game", game=value)


class Room(BaseModel):
    id: int
    name: str


def test_record_of_pydantic_in_a_path() -> None:
    with pytest.warns(PathValueWarning, match="the whole Room as 'game'"):
        url = items.url_path_for("game", game=Room(id=5, name="Attic"))
    assert url == "/games/id=5%20name='Attic'"


NOW = datetime(2026, 1, 5, 10, 30)


def find_warnings(handler: Any, value: Any, path: str = "/{id}") -> list[str]:
    """Get the warnings about a link, and check that they are right."""
    app = LudicApp()
    app.add_route(path, handler)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        url = app.url_path_for(handler, id=value)
    messages = [str(x.message) for x in caught if x.category is PathValueWarning]
    if messages:
        assert TestClient(app).get(url).status_code == 404
    return messages


def test_link_that_the_handler_cannot_read() -> None:
    assert find_warnings(create_handler(date), NOW) == [
        "The address has the text '2026-01-05 10:30:00' as 'id', and the handler "
        "cannot read it as date, so the link leads to an error 404. Write only the "
        "date, such as id=created_at.date()."
    ]
    for annotation, value in (
        (date | None, NOW),
        (int, 5.0),
        (int, True),
        (int | date, NOW),
        (UUID, 5),
        (Level, Color.RED),
    ):
        (message,) = find_warnings(create_handler(annotation), value)
        assert message.startswith(f"The address has the text {str(value)!r} as 'id'")


def test_link_to_a_method_that_cannot_read_it() -> None:
    class Day(Endpoint[NoAttrs]):
        @classmethod
        def get(cls, id: date) -> p:
            return p(str(id))

        @classmethod
        def post(cls) -> p:
            return p()

        @override
        def render(self) -> p:
            return p()

    class Mixed(Day):
        @classmethod
        def put(cls, id: str) -> p:
            return p(id)

    class Other(HTTPEndpoint):
        def get(self, id: date) -> p:
            return p(str(id))

    for endpoint in (Day, Other):
        assert len(find_warnings(endpoint, NOW)) == 1
        assert find_warnings(endpoint, NOW.date()) == []
    assert find_warnings(Mixed, NOW) == []  # The link can be for ``put``


def test_no_false_alarm_about_what_the_handler_reads() -> None:
    def run(value: str) -> date:
        raise AssertionError("No function runs for a link")

    def later(id: date, other: Any) -> p:
        return p()

    later.__annotations__["other"] = "DefinedLater"

    for annotation, value in (
        (date, NOW.date()),
        (datetime, NOW),
        (str, NOW),
        (Any, NOW),
        (int | str, NOW),
        (int, Level.LOW),
        (Color, Color.RED),
        (Annotated[date, run], NOW),
        (int, "__ID__"),  # A script replaces it
        (Game, 5),  # The first request says it
    ):
        assert find_warnings(create_handler(annotation), value) == []
    assert find_warnings(create_handler(date), 5, "/{id:int}") == []
    assert find_warnings(later, NOW) == []
    by_name = LudicApp(routes=[Route("/{id}", create_handler(date), name="day")])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        by_name.url_path_for("day", id=NOW)


def test_old_warning_is_still_there() -> None:
    """Finished applications import it and name it in the settings of pytest."""
    assert issubclass(PathParameterWarning, LudicWarning)


def test_no_false_alarm_about_a_query_in_a_path() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for value in ("Who?", "a=b", "What? a = b", "?", "a?b", "a.css"):
            static.url_path_for("static", path=value)
        static.url_path_for("static", path=date(2026, 1, 1).isoformat())


def test_nothing_about_a_query_when_the_checks_are_off() -> None:
    check_attributes(False)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        static.url_path_for("static", path="style.css?v=3")
