"""A form with ``method="get"`` is in the query, and ``Parser`` reads it from there."""

import functools
from collections.abc import Callable
from typing import Annotated, Any

import pytest
from fastapi import APIRouter, FastAPI
from starlette.applications import Starlette
from starlette.middleware.gzip import GZipMiddleware
from starlette.routing import Mount
from starlette.testclient import TestClient

from ludic.attrs import Attrs, NoAttrs
from ludic.contrib.fastapi import LudicRoute
from ludic.html import p
from ludic.web import Endpoint, LudicApp
from ludic.web.endpoints import HTTPEndpoint
from ludic.web.parsers import ListParser, Parser, ValidationError
from ludic.web.routing import Route


def few(value: int) -> int:
    if value > 9:
        raise ValidationError("Call us.")
    return value


class Move(Attrs):
    rooms: Annotated[int, few]
    lift: bool
    extras: list[str]


SENT = "/?rooms=3&lift=on&extras=piano&extras=plants&other=1"
READ = "<p>3 True piano plants</p>"
EMPTY = "<p>nothing</p>"


def price(data: Parser[Move]) -> p:
    if not data.form_data:
        return p("nothing")
    move = data.validate()
    return p(t"{move['rooms']} {move['lift']} {' '.join(move['extras'])}")


async def price_async(data: Parser[Move]) -> p:
    return price(data)


def guard(handler: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(handler)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        return handler(*args, **kwargs)

    return wrapper


class Prices:
    def price(self, data: Parser[Move]) -> p:
        return price(data)


class PricePage(HTTPEndpoint):
    def get(self, data: Parser[Move]) -> p:
        return price(data)

    def post(self, data: Parser[Move]) -> p:
        return price(data)


class PriceEndpoint(Endpoint[NoAttrs]):
    @classmethod
    def get(cls, data: Parser[Move]) -> p:
        return price(data)

    @classmethod
    def post(cls, data: Parser[Move]) -> p:
        return price(data)


class SamePage(HTTPEndpoint):
    def get(self, data: Parser[Move]) -> p:
        return price(data)

    post = get


class GuardedPage(HTTPEndpoint):
    def get(self, data: Parser[Move]) -> p:
        return price(data)

    delete = guard(get)


def create_fastapi() -> FastAPI:
    app = FastAPI()
    app.router.route_class = LudicRoute
    return app


APPS = pytest.mark.parametrize("create", [LudicApp, create_fastapi])


@APPS
@pytest.mark.parametrize(
    "handler", [price, price_async, guard(price), Prices().price], ids=repr
)
def test_form_in_the_query(create: Callable[[], Any], handler: Any) -> None:
    app = create()
    app.get("/")(handler)
    client = TestClient(app)
    assert client.get(SENT).text == READ
    assert client.get("/").text == EMPTY
    assert client.head(SENT).status_code in (200, 405)  # FastAPI has no HEAD
    response = client.get("/?rooms=x")
    assert response.status_code == 400
    assert "rooms: Enter a whole number." in response.text
    assert "Call us." in client.get("/?rooms=10").text


@pytest.mark.parametrize("endpoint", [PricePage, PriceEndpoint])
def test_endpoint(endpoint: Any) -> None:
    app = LudicApp()
    app.add_route("/", endpoint)
    client = TestClient(app)
    assert client.get(SENT).text == READ
    assert client.get("/").text == EMPTY
    # The form of a POST is never in the query
    assert client.post(SENT).text == EMPTY
    assert client.post("/", data={"rooms": "2"}).text == "<p>2 False </p>"


@pytest.mark.parametrize("endpoint", [SamePage, GuardedPage])
def test_endpoint_with_one_function_for_two_methods(endpoint: Any) -> None:
    app = LudicApp()
    app.add_route("/", endpoint)
    assert TestClient(app).get(SENT).text == EMPTY


@APPS
@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
@pytest.mark.parametrize("path", ["/", "/other"])
@pytest.mark.parametrize(
    ("first", "second"),
    [(price, price), (guard(price), price), (price, guard(guard(price)))],
)
def test_handler_that_can_change_something(
    create: Callable[[], Any], method: str, path: str, first: Any, second: Any
) -> None:
    app = create()
    app.get("/")(first)
    getattr(app, method)(path)(second)
    client = TestClient(app)
    assert client.get(SENT).text == EMPTY
    assert client.request(method, f"{path}{SENT[1:]}").text == EMPTY


def test_handler_that_can_change_something_in_another_app() -> None:
    inner = LudicApp()
    inner.post("/")(price)
    app = LudicApp()
    app.get("/")(price)
    app.mount("/inner", inner)
    assert TestClient(app).get(SENT).text == EMPTY


@APPS
def test_another_handler_for_post(create: Callable[[], Any]) -> None:
    def order(data: Parser[Move]) -> p:
        return price(data)

    app = create()
    app.get("/")(price)
    app.post("/")(order)
    client = TestClient(app)
    assert client.get(SENT).text == READ
    assert client.post(SENT).text == EMPTY
    assert client.post("/", data={"rooms": "2"}).text == "<p>2 False </p>"


def test_route_for_all_methods() -> None:
    for methods, expected in (
        (None, EMPTY),
        (["GET", "POST"], EMPTY),
        (["GET"], READ),
        (["GET", "OPTIONS"], READ),
    ):
        app = LudicApp(routes=[Route("/", price, methods=methods)])
        assert TestClient(app).get(SENT).text == expected


def test_apps_in_other_apps() -> None:
    inner = LudicApp()
    inner.get("/")(price)
    for app in (Mount("/in", app=inner), Mount("/in", app=GZipMiddleware(inner))):
        client = TestClient(Starlette(routes=[app]))
        assert client.get(f"/in{SENT}").text == READ
    router = APIRouter(route_class=LudicRoute)
    router.get("/price")(price)
    api = create_fastapi()
    api.include_router(router, prefix="/in")
    assert TestClient(api).get(f"/in/price{SENT[1:]}").text == READ
    api.include_router(router, prefix="/again")
    assert TestClient(api).get(f"/again/price{SENT[1:]}").text == READ
    api.post("/")(price)
    assert TestClient(api).get(f"/in/price{SENT[1:]}").text == EMPTY


def test_rows_in_the_query() -> None:
    app = LudicApp()

    @app.get("/")
    def show(data: ListParser[Move]) -> list[p]:
        return [p(row["rooms"]) for row in data.validate()]

    sent = "/?rooms:id:1=3&extras:id:1=a"
    assert "Unknown identifier" in TestClient(app).get(sent).text
    response = TestClient(app).get("/?rooms:_index:1=x")
    assert response.text == "rooms: Enter a whole number."
