"""What the documentation of an API says about routes that return elements."""

from collections.abc import Iterator
from string.templatelib import Template
from typing import Annotated, Any

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
)
from fastapi.testclient import TestClient
from pydantic import BaseModel

from ludic.catalog.pages import HtmlPage
from ludic.contrib.fastapi import LudicRoute, add_ludic
from ludic.html import li, p
from ludic.types import Safe

HTML = {"text/html": {"schema": {"type": "string"}}}


class Item(BaseModel):
    name: str


type Page = HtmlPage | RedirectResponse


def create_app(**kwargs: Any) -> FastAPI:
    app = FastAPI(**kwargs)
    add_ludic(app)
    return app


def get_content(app: FastAPI, path: str = "/", status: str = "200") -> Any:
    responses = app.openapi()["paths"][path]["get"]["responses"]
    assert [*responses] == [status]
    return responses[status].get("content")


def handler_with(annotation: Any, result: Any = None) -> Any:
    def handler() -> Any:
        return result

    handler.__annotations__["return"] = annotation
    return handler


@pytest.mark.parametrize(
    "annotation",
    [
        p,
        HtmlPage,
        Template,
        Safe,
        Page,
        p | None,
        p | RedirectResponse | None,
        p | JSONResponse,
        tuple[p, int],
        tuple[p | None, int, dict[str, str]],
        p | tuple[p, int],
        list[li],
        Iterator[li],
        Annotated[p, "a paragraph"],
    ],
)
@pytest.mark.parametrize("options", [{}, {"response_model": None}])
def test_element_is_html(annotation: Any, options: dict[str, Any]) -> None:
    app = create_app()
    app.get("/", **options)(handler_with(annotation))
    router = APIRouter(route_class=LudicRoute)
    router.get("/router", **options)(handler_with(annotation))
    app.include_router(router, prefix="/in")
    assert get_content(app) == get_content(app, "/in/router") == HTML


@pytest.mark.parametrize(
    "annotation", [Any, None, dict[str, Any], RedirectResponse, Item]
)
def test_the_rest_is_as_without_ludic(annotation: Any) -> None:
    app, plain = create_app(), FastAPI()
    app.get("/")(handler_with(annotation))
    plain.get("/")(handler_with(annotation))
    assert get_content(app) == get_content(plain)
    assert "text/html" not in get_content(app)


@pytest.mark.parametrize("annotation", [p | dict[str, str], p | str, p | Any])
def test_element_or_data(annotation: Any) -> None:
    app = create_app()
    app.get("/")(handler_with(annotation))
    assert get_content(app) == {"application/json": {"schema": {}}}


def test_status_of_the_route() -> None:
    app = create_app()
    app.get("/", status_code=201)(handler_with(p))
    app.get("/empty", status_code=204)(handler_with(p | None))
    assert get_content(app, status="201") == HTML
    assert get_content(app, "/empty", "204") is None


@pytest.mark.parametrize("place", ["route", "router", "app"])
def test_class_of_the_user_wins(place: str) -> None:
    def at(name: str, key: str = "default_response_class") -> dict[str, Any]:
        return {key: PlainTextResponse} if name == place else {}

    app = create_app(**at("app"))
    router = APIRouter(route_class=LudicRoute, **at("router"))
    router.get("/", **at("route", "response_class"))(handler_with(p, p("Hi")))
    app.include_router(router, prefix="/in")
    assert [*get_content(app, "/in/")] == ["text/plain"]
    assert TestClient(app).get("/in/").text == "<p>Hi</p>"


@pytest.mark.parametrize(
    ("result", "media_type", "text"),
    [
        (p("Hi"), "text/html; charset=utf-8", "<p>Hi</p>"),
        ({"a": 1}, "application/json", '{"a":1}'),
        (JSONResponse([1]), "application/json", "[1]"),
        (HTMLResponse("<b>"), "text/html; charset=utf-8", "<b>"),
    ],
)
def test_response_stays_as_it_was(result: Any, media_type: str, text: str) -> None:
    app = create_app()
    app.get("/", status_code=202)(handler_with(p | JSONResponse, result))
    response = TestClient(app).get("/")
    assert response.headers["content-type"] == media_type
    assert response.text == text
    if not isinstance(result, JSONResponse | HTMLResponse):
        assert response.status_code == 202


def test_model_of_the_user() -> None:
    app = create_app()
    app.get("/", response_model=Item)(handler_with(p, {"name": "a"}))
    content = get_content(app)
    assert [*content] == ["application/json"]
    assert content["application/json"]["schema"]["$ref"].endswith("/Item")
