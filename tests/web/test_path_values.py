"""Parameters of handlers that get their values from the path of the address."""

import functools
import threading
from collections.abc import Callable
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum, IntEnum, StrEnum
from html import unescape
from pathlib import Path
from typing import Annotated, Any, Literal, NewType, override
from uuid import UUID

import pytest
from starlette.convertors import CONVERTOR_TYPES, Convertor
from starlette.testclient import TestClient

from ludic.attrs import NoAttrs
from ludic.catalog.forms import FieldMeta
from ludic.html import p
from ludic.web import Endpoint, LudicApp, Request
from ludic.web.endpoints import HTTPEndpoint
from ludic.web.exceptions import ForbiddenError, NotFoundError
from ludic.web.parsers import ValidationError

ID = "12345678-1234-5678-1234-567812345678"


class Color(Enum):
    RED = "red"
    BLUE = "dark blue"


class Size(StrEnum):
    BIG = "big"


class Level(IntEnum):
    LOW = 1


class Game:
    def __init__(self, name: str) -> None:
        self.name = name

    @override
    def __repr__(self) -> str:
        return f"Game {self.name}"


BookId = NewType("BookId", int)
GAMES = {"chess": Game("chess"), "5": Game("five")}


def get_game(name: str) -> Game:
    if name == "secret":
        raise ForbiddenError("Not for you")
    if name not in GAMES:
        raise NotFoundError("No such game")
    return GAMES[name]


def positive(value: int) -> int:
    if value < 1:
        raise ValidationError("Enter a number above 0.")
    return value


def create_handler(annotation: Any) -> Callable[..., p]:
    def show(value: Any) -> p:
        return p(repr(value))

    show.__annotations__["value"] = annotation
    return show


def create_client(handler: Any, path: str = "/x/{value}") -> TestClient:
    app = LudicApp()
    app.add_route(path, handler)
    return TestClient(app)


def get(client: TestClient, url: str) -> str:
    response = client.get(url)
    assert response.status_code == 200, response.text
    return unescape(response.text.removeprefix("<p>").removesuffix("</p>"))


VALUES: list[tuple[Any, Any]] = [
    (date, date(2026, 1, 5)),
    (datetime, datetime(2026, 1, 5, 10, 30)),
    (time, time(10, 30)),
    (int, 5),
    (int, -5),
    (BookId, 5),
    (float, 2.5),
    (Decimal, Decimal("2.50")),
    (bool, False),
    (UUID, UUID(ID)),
    (Color, Color.BLUE),
    (Size, Size.BIG),
    (Level, Level.LOW),
    (Literal[1, "all"], 1),
    (int | str, 5),
    (int | str, "ann"),
    (int | date | None, date(2026, 1, 5)),
    (str, "a b?"),
]


@pytest.mark.parametrize(("type_", "value"), VALUES)
def test_handler_reads_its_own_address(type_: Any, value: Any) -> None:
    for annotation in (type_, type_ | None, Annotated[type_, "The value"]):
        handler = create_handler(annotation)
        app = LudicApp()
        app.add_route("/x/{value}", handler)
        url = app.url_path_for(handler, value=value)
        assert get(TestClient(app), url) == repr(value)


@pytest.mark.parametrize(
    ("type_", "text"),
    [
        (date, "2026-02-30"),
        (int, "abc"),
        (int, "%20"),
        (int, "9" * 5000),
        (float, "nan"),
        (Decimal, "1e999999999x"),
        (UUID, "1"),
        (Color, "green"),
        (Literal[1, "all"], "2"),
        (int | date, "x"),
        (Annotated[int, positive], "x"),
        (Annotated[int, FieldMeta(error_message="Which?")], "x"),
    ],
)
def test_value_that_does_not_fit_is_not_a_page(type_: Any, text: str) -> None:
    for annotation in (type_, type_ | None):
        response = create_client(create_handler(annotation)).get(f"/x/{text}")
        assert (response.status_code, response.text) == (404, "Not Found")


def test_text_stays_a_text() -> None:
    for annotation in (str, str | None, Any, object, Any | None):
        client = create_client(create_handler(annotation), "/x/{value:path}")
        assert get(client, "/x/5") == "'5'"
        assert get(client, "/x/") == "''"

    def show(value) -> p:  # type: ignore[no-untyped-def]
        return p(repr(value))

    assert get(create_client(show), "/x/5") == "'5'"


def test_what_starlette_converted_stays() -> None:
    for annotation in (int, str, Decimal, Game, int | None, Any):
        client = create_client(create_handler(annotation), "/x/{value:int}")
        assert get(client, "/x/5") == "5"
        assert client.get("/x/abc").status_code == 404


def test_function() -> None:
    for annotation in (
        Annotated[int, positive],
        Annotated[int, positive] | None,
        Annotated[int, FieldMeta(parser=positive), abs],
        Annotated[int, positive] | Annotated[str, str.lower],
    ):
        for path in ("/x/{value}", "/x/{value:int}"):
            client = create_client(create_handler(annotation), path)
            assert get(client, "/x/5") == "5"
    for path in ("/x/{value}", "/x/{value:int}"):
        client = create_client(create_handler(Annotated[int, positive]), path)
        response = client.get("/x/0")
        assert (response.status_code, response.text) == (404, "Enter a number above 0.")


def test_function_that_returns_an_object() -> None:
    for annotation in (Annotated[Game, get_game], Annotated[Game, get_game] | None):
        client = create_client(create_handler(annotation))
        assert get(client, "/x/chess") == "Game chess"
        for name, expected in {
            "go": (404, "No such game"),
            "secret": (403, "Not for you"),
        }.items():
            response = client.get(f"/x/{name}")
            assert (response.status_code, response.text) == expected
        # The function takes a text, also if Starlette made a number of it
        client = create_client(create_handler(annotation), "/x/{value:int}")
        assert get(client, "/x/5") == "Game five"
        # No visitor can choose it in the query
        client = create_client(create_handler(annotation), "/x")
        if annotation == Annotated[Game, get_game] | None:
            assert get(client, "/x?value=chess") == "None"
        else:
            with pytest.raises(TypeError):
                client.get("/x?value=chess")


def test_function_gets_what_it_takes() -> None:
    seen: list[Any] = []

    def untyped(value):  # type: ignore[no-untyped-def]
        seen.append(value)
        return value

    def texts(value: list[str]) -> list[str]:
        seen.append(value)
        return value

    def number(value: float) -> float:
        seen.append(value)
        return value

    def day(value: date) -> date:
        seen.append(value)
        return value

    for annotation, path, text in (
        (Annotated[int, untyped], "/x/{value:int}", "5"),
        (Annotated[int, untyped], "/x/{value}", "5"),
        (Annotated[list[str], texts], "/x/{value:int}", "5"),
        (Annotated[int, number], "/x/{value:int}", "5"),
        (Annotated[date, day], "/x/{value}", "2026-01-05"),
        (Annotated[date, day], "/x/{value:int}", "20260105"),
    ):
        create_client(create_handler(annotation), path).get(f"/x/{text}")
    assert seen == [5, "5", ["5"], 5, date(2026, 1, 5), date(2026, 1, 5)]


def test_function_that_finds_nothing() -> None:
    def find_next(name: str) -> Game:
        return next(game for game in GAMES.values() if game.name == name)

    async def show(value: Annotated[Game, find_next]) -> p:
        return p(repr(value))

    client = create_client(show)
    assert get(client, "/x/chess") == "Game chess"
    assert client.get("/x/go").status_code == 404
    for function in (GAMES.get, GAMES.__getitem__, find_next):
        client = create_client(create_handler(Annotated[Game, function]))
        assert get(client, "/x/chess") == "Game chess"
        assert client.get("/x/go").status_code == 404
    client = create_client(create_handler(Annotated[Game, GAMES.get] | None))
    assert get(client, "/x/go") == "None"


def test_mistake_in_a_function_is_not_a_missing_page() -> None:
    def fail(name: str) -> Game:
        raise ConnectionError("The database does not answer")

    def wrong(name: str) -> str:
        return name

    async def later(name: str) -> Game:
        return GAMES[name]

    for function, error, message in (
        (fail, ConnectionError, "The database"),
        (wrong, TypeError, "function of 'value' in the path returned str and not Game"),
    ):
        client = create_client(create_handler(Annotated[Game, function]))
        with pytest.raises(error, match=message):
            client.get("/x/chess")
    with pytest.raises(TypeError, match="is asynchronous"):
        create_client(create_handler(Annotated[Game, later]))


def test_exception_of_the_application() -> None:
    class GameError(Exception):
        pass

    def find(name: str) -> Game:
        raise GameError(name)

    app = LudicApp()
    app.get("/x/{value}")(create_handler(Annotated[Game, find]))

    @app.exception_handler(GameError)
    def show_error(request: Request, error: GameError) -> tuple[p, int]:
        return p(f"No {error}"), 410

    response = TestClient(app).get("/x/go")
    assert (response.status_code, response.text) == (410, "<p>No go</p>")


@pytest.mark.parametrize(
    "type_", [Game, Game | None, list[str], dict[str, str], bytes, Path]
)
def test_type_that_needs_a_function(type_: Any) -> None:
    client = create_client(create_handler(type_))
    with pytest.raises(
        TypeError, match=r"'value' in the path is a text and not .*get_"
    ):
        client.get("/x/chess")


def test_function_runs_in_the_thread_of_a_handler() -> None:
    main: list[int] = []

    def find(name: str) -> Game:
        main.append(threading.get_ident())
        return GAMES[name]

    async def loop(value: Annotated[Game, find]) -> p:
        main.append(threading.get_ident())
        return p()

    async def ident(value: str, request: Request) -> p:
        main.append(threading.get_ident())
        return p()

    app = LudicApp()
    app.get("/loop/{value}")(loop)
    app.get("/ident/{value}")(ident)
    app.get("/thread/{value}")(create_handler(Annotated[Game, find]))
    with TestClient(app) as client:  # All requests have the same loop
        for url in ("/ident/x", "/loop/chess", "/thread/chess"):
            assert client.get(url).status_code == 200
    first, *same, other = main
    assert same == [first, first]
    assert other != first


def test_name_with_an_underscore_is_read() -> None:
    def show(_day: date) -> p:
        return p(repr(_day))

    client = create_client(show, "/x/{_day}")
    assert get(client, "/x/2026-01-05") == repr(date(2026, 1, 5))


def test_decorator_gets_the_converted_value() -> None:
    seen: list[Any] = []

    def log(handler: Callable[..., p]) -> Callable[..., p]:
        @functools.wraps(handler)
        def wrapper(**kwargs: Any) -> p:
            seen.append(kwargs)
            return handler(**kwargs)

        return wrapper

    @log
    def show(day: date, game: Annotated[Game, get_game]) -> p:
        return p(repr((day, game)))

    client = create_client(show, "/{day}/{game}")
    assert get(client, "/2026-01-05/chess").endswith("Game chess)")
    assert seen == [{"day": date(2026, 1, 5), "game": GAMES["chess"]}]


def test_methods_of_endpoints() -> None:
    class Day(Endpoint[NoAttrs]):
        @classmethod
        def get(cls, day: date) -> p:
            return p(repr(day))

        @classmethod
        def put(cls, day: str) -> p:
            return p(repr(day))

        @override
        def render(self) -> p:
            return p()

    class Plain(HTTPEndpoint):
        def get(self, day: date) -> p:
            return p(repr(day))

    for endpoint in (Day, Plain):
        client = create_client(endpoint, "/{day}")
        assert get(client, "/2026-01-05") == repr(date(2026, 1, 5))
        assert client.get("/monday").status_code == 404
    assert unescape(create_client(Day, "/{day}").put("/x").text) == "<p>'x'</p>"


def test_own_convertor(monkeypatch: pytest.MonkeyPatch) -> None:
    class GameConvertor(Convertor[Game]):
        regex = "[a-z]+"

        @override
        def convert(self, value: str) -> Game:
            return Game(value)

        @override
        def to_string(self, value: Game) -> str:
            return value.name

    def shout(game: Game) -> Game:
        return Game(game.name.upper())

    monkeypatch.setitem(CONVERTOR_TYPES, "game", GameConvertor())
    client = create_client(create_handler(Game), "/x/{value:game}")
    assert get(client, "/x/go") == "Game go"
    client = create_client(create_handler(Annotated[Game, shout]), "/x/{value:game}")
    assert get(client, "/x/go") == "Game GO"


def test_request_keeps_the_texts() -> None:
    def show(request: Request, day: date) -> p:
        return p(repr((request.path_params, day.year)))

    client = create_client(show, "/{day}")
    assert get(client, "/2026-01-05") == "({'day': '2026-01-05'}, 2026)"


def test_error_page_of_the_application() -> None:
    app = LudicApp()
    app.get("/x/{value}")(create_handler(date))

    @app.exception_handler(404)
    def not_found(request: Request) -> p:
        return p("Nothing here")

    response = TestClient(app).get("/x/monday")
    assert (response.status_code, response.text) == (404, "<p>Nothing here</p>")
