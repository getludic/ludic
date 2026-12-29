"""The methods of HTTP that an endpoint answers to."""

from typing import Any, override

import pytest
from starlette.testclient import TestClient
from starlette.types import Receive, Scope, Send

from ludic.attrs import NoAttrs
from ludic.html import p
from ludic.web import Endpoint, LudicApp
from ludic.web.endpoints import HTTPEndpoint


class Item(Endpoint[NoAttrs]):
    patch = ["not", "a", "handler"]

    @classmethod
    def get(cls) -> p:
        return p("get")

    @classmethod
    def delete(cls) -> p:
        return p("delete")

    @classmethod
    def remove(cls) -> p:
        return p("removed")

    @classmethod
    def _private(cls) -> p:
        return p("private")

    @override
    def render(self) -> p:
        return p("render")


class Plain(HTTPEndpoint):
    patch = ["not", "a", "handler"]

    def get(self) -> p:
        return p("get")

    def delete(self) -> p:
        return p("delete")

    def remove(self) -> p:
        return p("removed")

    def _private(self) -> p:
        return p("private")


class ItemWithMore(Item):
    @classmethod
    def head(cls) -> tuple[p, dict[str, str]]:
        return p(), {"X-Handler": "head"}

    @classmethod
    def options(cls) -> p:
        return p("options")


class PlainWithMore(Plain):
    def head(self) -> tuple[p, dict[str, str]]:
        return p(), {"X-Handler": "head"}

    def options(self) -> p:
        return p("options")


def create_client(endpoint: Any) -> TestClient:
    app = LudicApp()
    app.add_route("/", endpoint)
    return TestClient(app)


@pytest.mark.parametrize("endpoint", [Item, Plain])
def test_methods_of_http(endpoint: Any) -> None:
    client = create_client(endpoint)
    assert client.get("/").text == "<p>get</p>"
    assert client.delete("/").text == "<p>delete</p>"
    assert client.head("/").status_code == 200


@pytest.mark.parametrize("endpoint", [Item, Plain])
@pytest.mark.parametrize(
    "method",
    [
        "REMOVE",
        "remove",
        "delete",
        "Delete",
        "get",
        "head",
        "_PRIVATE",
        "__REPR__",
        "",
        "RENDER",
        "DISPATCH",
        "__INIT__",
        "TRACE",
        "PATCH",
        "OPTIONS",
        "POST",
    ],
)
def test_other_methods_are_not_allowed(endpoint: Any, method: str) -> None:
    app = LudicApp()
    app.add_route("/", endpoint)

    async def send_method(scope: Scope, receive: Receive, send: Send) -> None:
        # The client writes all methods with capital letters
        await app({**scope, "method": method}, receive, send)

    response = TestClient(send_method).post("/")
    assert response.status_code == 405
    allowed = response.headers["Allow"].split(", ")
    assert {"GET", "DELETE"} <= {*allowed}
    assert not {"REMOVE", "OPTIONS", "POST"} & {*allowed}


def test_allowed_methods_are_callable() -> None:
    response = create_client(Item).patch("/")
    assert response.headers["Allow"] == "GET, DELETE"


@pytest.mark.parametrize("endpoint", [ItemWithMore, PlainWithMore])
def test_head_and_options(endpoint: Any) -> None:
    client = create_client(endpoint)
    assert client.head("/").headers["X-Handler"] == "head"
    assert client.options("/").text == "<p>options</p>"
    assert "OPTIONS" in client.post("/").headers["Allow"]


def test_head_without_get() -> None:
    class OnlyPost(Endpoint[NoAttrs]):
        @classmethod
        def post(cls) -> p:
            return p("post")

        @override
        def render(self) -> p:
            return p()

    response = create_client(OnlyPost).head("/")
    assert (response.status_code, response.headers["Allow"]) == (405, "POST")
