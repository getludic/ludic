import asyncio
import functools
from collections.abc import Callable, Iterator
from string.templatelib import Template
from typing import Annotated, Any

import httpx
import pytest
from fastapi import APIRouter, BackgroundTasks, Depends, FastAPI, Response, WebSocket
from fastapi.exceptions import ResponseValidationError
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pydantic import BaseModel
from starlette.datastructures import URLPath
from starlette.responses import (
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    StreamingResponse,
)
from starlette.routing import BaseRoute, Match, NoMatchFound

from ludic.attrs import GlobalAttrs
from ludic.catalog.layouts import Center, Stack
from ludic.components import Blank, Component
from ludic.contrib.fastapi import LudicRoute
from ludic.html import div, p, span
from ludic.types import AnyChildren, Safe
from ludic.web import LudicApp, Request
from ludic.web.addresses import find_address
from ludic.web.responses import LudicResponse

app = FastAPI()
app.router.route_class = LudicRoute


class MyTestComponent(Component[AnyChildren, GlobalAttrs]):
    classes = ["test"]
    styles = {".test": {"display": "block"}}

    def render(self) -> Center:
        return Center(
            Stack(*self.children, **self.attrs),
            style={"padding-block": self.theme.sizes.l},
        )


@app.get("/component")
async def return_component() -> div:
    return div(span("Hello"), p("World"))


@app.get("/dict", response_model=None)
async def return_dict() -> dict[str, str]:
    return {"message": "Hello World"}


@app.get("/custom-response")
async def return_custom_response() -> Response:
    return Response(content="Custom", media_type="text/plain")


@app.get("/nested")
async def nested_components() -> div:
    return div(p("Level 1", span("Level 2", div("Level 3"))), id="root")


@app.get("/t-string")
async def t_string_test() -> span:
    return span(t"Result: {p('This is a test')}")


@app.get("/status-code", status_code=202)
async def status_code_test() -> span:
    return span("this is a test")


@app.get("/blank-component")
async def blank_component() -> Blank[span]:
    return Blank(span("this is a test"))


@app.get("/url-for-call")
async def url_for_call(request: Request) -> span:
    return span(str(request.url_for(blank_component)))


@app.get("/use-component")
async def use_component() -> MyTestComponent:
    return MyTestComponent(span("inside-span"), id="test-component-1234")


def test_auto_component_conversion() -> None:
    client = TestClient(app)
    response = client.get("/component")

    assert response.status_code == 200
    assert response.content == b"<div><span>Hello</span><p>World</p></div>"
    assert response.headers["content-type"] == "text/html; charset=utf-8"


def test_non_component_responses() -> None:
    client = TestClient(app)

    response = client.get("/dict")
    assert response.status_code == 200
    assert response.json() == {"message": "Hello World"}

    response = client.get("/custom-response")
    assert response.status_code == 200
    assert response.content == b"Custom"
    assert response.headers["content-type"] == "text/plain; charset=utf-8"


def test_nested_components() -> None:
    client = TestClient(app)
    response = client.get("/nested")

    assert response.status_code == 200
    assert (
        b'<div id="root"><p>Level 1<span>Level 2<div>Level 3</div></span></p></div>'
        in response.content
    )


def test_formatter_cleanup_with_t_string() -> None:
    client = TestClient(app)
    response = client.get("/t-string")

    assert response.status_code == 200
    assert b"Result: <p>This is a test</p>" in response.content


def test_return_different_status_code() -> None:
    client = TestClient(app)
    response = client.get("/status-code")

    assert response.status_code == 202


@app.get("/with-status")
async def with_status() -> tuple[span, int]:
    return span("gone"), 410


@app.get("/with-headers", status_code=202)
def with_headers() -> tuple[MyTestComponent, dict[str, str]]:
    return MyTestComponent(), {"HX-Trigger": "saved"}


@app.get("/with-both")
def with_both():  # type: ignore[no-untyped-def]
    return span("a"), 201, {"HX-Trigger": {"saved": 1}}


@app.get("/wrong-order", response_model=None)
def wrong_order() -> tuple[int, span]:
    return 404, span("a")


@app.get("/pair")
def pair() -> tuple[int, str]:
    return 1, "a"


@app.get("/empty-pair")
def empty_pair() -> tuple[()]:
    return ()


def test_tuples_with_an_element() -> None:
    client = TestClient(app)

    response = client.get("/with-status")
    assert (response.status_code, response.text) == (410, "<span>gone</span>")

    response = client.get("/with-headers")
    assert response.status_code == 202
    assert response.headers["HX-Trigger"] == "saved"

    response = client.get("/with-both")
    assert (response.status_code, response.text) == (201, "<span>a</span>")
    assert response.headers["HX-Trigger"] == '{"saved": 1}'

    with pytest.raises(ValueError, match=r"\(int, span\)\. Return \(element, status\)"):
        client.get("/wrong-order")


def test_other_tuples_stay_json() -> None:
    client = TestClient(app)
    assert client.get("/pair").json() == [1, "a"]
    assert client.get("/empty-pair").json() == []


def test_blank_component() -> None:
    client = TestClient(app)
    response = client.get("/blank-component")

    assert response.status_code == 200


def test_url_for_call() -> None:
    client = TestClient(app)
    response = client.get("/url-for-call")

    assert response.status_code == 200


def test_use_component() -> None:
    client = TestClient(app)
    response = client.get("/use-component")

    assert response.status_code == 200
    assert b"test-component-1234" in response.content


def test_context_set_in_render_does_not_stay_on_a_shared_component() -> None:
    class ShowsUser(Component[AnyChildren, GlobalAttrs]):
        def render(self) -> p:
            return p(str(self.context.get("user")))

    class SetsUser(Component[AnyChildren, GlobalAttrs]):
        def render(self) -> div:
            if user := next(users):
                self.context["user"] = user
            return div(ShowsUser())

    users = iter(["first", None] * 2)
    shared = SetsUser()

    @app.get("/shared")
    async def return_shared() -> SetsUser:
        return shared

    @app.get("/shared-inside")
    def return_shared_inside() -> div:
        return div(shared)

    client = TestClient(app)
    for path in ("/shared", "/shared-inside"):
        assert "<p>first</p>" in client.get(path).text
        assert "<p>None</p>" in client.get(path).text


def create_handler(text: str) -> Callable[[], p]:
    def index() -> p:
        return p(text)

    return index


def add_links(app: FastAPI | APIRouter | LudicApp, *handlers: Any) -> None:
    @app.get("/links")
    def links(request: Request) -> div:
        return div(" ".join(request.url_path_for(handler) for handler in handlers))


@pytest.mark.parametrize("route_class", [LudicRoute, APIRoute])
def test_addresses_in_included_routers(route_class: type[APIRoute]) -> None:
    first, second, nested = map(create_handler, ("first", "second", "nested"))
    app = FastAPI()
    app.router.route_class = LudicRoute
    a, b, c = (APIRouter(route_class=route_class) for _ in range(3))
    a.get("/index", response_model=None)(first)
    b.get("/index", response_model=None)(second)
    c.get("/{id}/index", response_model=None)(nested)
    b.include_router(c, prefix="/c")
    app.include_router(a, prefix="/a")
    app.include_router(b, prefix="/b/{org}")

    @app.get("/links")
    def links(request: Request) -> div:
        return div(
            request.url_path_for(first),
            " ",
            request.url_path_for(second, org="x"),
            " ",
            request.url_path_for(nested, org="x", id=1),
        )

    text = "/a/index /b/x/index /b/x/c/1/index"
    assert TestClient(app).get("/links").text == f"<div>{text}</div>"
    if route_class is LudicRoute:
        assert TestClient(app).get("/a/index").text == "<p>first</p>"

    @app.get("/wrong")
    def wrong(request: Request) -> div:
        return div(request.url_path_for(nested, id=1))

    path = "/b/{org}/c/{id}/index"
    with pytest.raises(NoMatchFound, match=f"index is at {path}, so it needs org and"):
        TestClient(app).get("/wrong")


def test_address_with_a_decorator_only_at_the_registration() -> None:
    def decorate(function: Callable[[], p]) -> Callable[[], p]:
        @functools.wraps(function)
        def wrapper() -> p:
            return function()

        return wrapper

    first, second = create_handler("first"), create_handler("second")
    router, app = APIRouter(route_class=LudicRoute), FastAPI()
    app.router.route_class = LudicRoute
    router.get("/first")(decorate(first))
    router.get("/second")(decorate(second))
    app.include_router(router, prefix="/a")
    add_links(app, first, second)
    assert TestClient(app).get("/links").text == "<div>/a/first /a/second</div>"
    app.get("/itself")(second)
    assert TestClient(app).get("/links").text == "<div>/a/first /itself</div>"


def test_addresses_in_mounted_apps() -> None:
    first, second, third = map(create_handler, ("first", "second", "third"))
    ludic, inner, app = LudicApp(), FastAPI(), FastAPI()
    inner.router.route_class = app.router.route_class = LudicRoute
    app.get("/")(first)
    ludic.get("/")(second)
    inner.get("/")(third)
    app.mount("/ludic", ludic, name="ludic")
    app.mount("/inner", inner)
    for item in (app, ludic, inner):
        add_links(item, first, second, third)
    client = TestClient(app)
    for path in ("/links", "/ludic/links", "/inner/links"):
        assert client.get(path).text == "<div>/ /ludic/ /inner/</div>"


def test_address_of_a_websocket_in_an_included_router() -> None:
    async def socket(websocket: WebSocket) -> None:
        pass

    router, app = APIRouter(), FastAPI()
    router.websocket("/ws")(socket)
    app.include_router(router, prefix="/a")
    url = find_address(app.routes, socket, {})
    assert (url, url.protocol) == ("/a/ws", "websocket")


def test_address_of_a_method() -> None:
    class Pages:
        def index(self) -> p:
            return p("index")

    first, second, app = Pages(), Pages(), FastAPI()
    app.router.route_class = LudicRoute
    app.get("/first")(first.index)
    app.get("/second")(second.index)
    add_links(app, second.index)
    assert TestClient(app).get("/links").text == "<div>/second</div>"


class ChangedRouter(BaseRoute):
    """An included router of FastAPI with another private API."""

    def __init__(self, contexts: Any) -> None:
        self.contexts = contexts

    def matches(self, scope: Any) -> tuple[Match, Any]:
        return Match.NONE, {}

    def effective_route_contexts(self) -> Any:
        return self.contexts

    def url_path_for(self, name: str, /, **path_params: Any) -> URLPath:
        if name != "index":
            raise NoMatchFound(name, path_params)
        return URLPath("/changed", "http")


@pytest.mark.parametrize("contexts", [None, [object()], [], 1])
def test_change_in_fastapi_does_not_break_addresses(contexts: Any) -> None:
    """Only the handlers that are not found elsewhere have the address by a name."""
    first, second = create_handler("first"), create_handler("second")
    app = FastAPI(routes=[ChangedRouter(contexts)])
    app.router.route_class = LudicRoute
    app.get("/first")(first)
    add_links(app, first, second)
    assert TestClient(app).get("/links").text == "<div>/first /changed</div>"
    with pytest.raises(NoMatchFound, match="blank_component from .* is not registered"):
        find_address(app.routes, blank_component, {})


def test_parameters_of_paths_are_quoted() -> None:
    """In routes of the app, of an included router and of a mounted app."""

    def item(id: str) -> span:
        return span(id)

    def file(path: str) -> span:
        return span(path)

    router, app = APIRouter(route_class=LudicRoute), FastAPI()
    app.router.route_class = LudicRoute
    router.get("/items/{id}", name="item")(item)
    app.include_router(router, prefix="/in")
    app.get("/files/{path:path}")(file)
    app.mount("/static", LudicApp(), name="static")

    @app.get("/links")
    def links(request: Request, x: str) -> div:
        urls = [
            request.url_path_for(item, id=x),
            request.url_path_for("item", id=x),
            request.url_path_for(file, path=x),
            request.url_path_for("static", path=x),
        ]
        return div(" ".join(urls))

    client = TestClient(app)
    for value, quoted in {"1?a=b#": "1%3Fa=b%23", "..": "%252E%252E"}.items():
        urls = client.get("/links", params={"x": value}).text[5:-6].split()
        paths = ("/in/items/", "/in/items/", "/files/", "/static/")
        assert urls == [f"{path}{quoted}" for path in paths]


class Item(BaseModel):
    name: str


type Page = div | p
REDIRECT = RedirectResponse("/a", 303)


@pytest.mark.parametrize(
    ("annotation", "result", "status", "text"),
    [
        (div | p, p("x"), 200, "<p>x</p>"),
        (Page, p("x"), 200, "<p>x</p>"),
        (Annotated[div | p, "Page"], p("x"), 200, "<p>x</p>"),
        (div | RedirectResponse, REDIRECT, 303, ""),
        (div | RedirectResponse, div("x"), 200, "<div>x</div>"),
        (div | None, None, 204, ""),
        (tuple[div | p, int], (p("x"), 422), 422, "<p>x</p>"),
        (tuple[div | None, dict[str, str]], (None, {"X-A": "b"}), 204, ""),
        (tuple[div | None, int], (None, 404), 404, ""),
        (tuple[div, int] | p, (div("x"), 201), 201, "<div>x</div>"),
        (list[div], [div("x"), div("y")], 200, "<div>x</div><div>y</div>"),
        (list[div | p], [p("x")], 200, "<p>x</p>"),
        (list[div], [], 200, ""),
        (tuple[list[div], int], ([], 201), 201, ""),
        (Template, t"{p('x')} {'<'}", 200, "<p>x</p> &lt;"),
        (Any, t"{p('x')}", 200, "<p>x</p>"),
        (Any, [div("x"), p("y")], 200, "<div>x</div><p>y</p>"),
        (Any, ([div("x")], 201), 201, "<div>x</div>"),
        (Any, (t"{p('x')}", 201), 201, "<p>x</p>"),
        (Safe, Safe("<b>x</b>"), 200, "<b>x</b>"),
        (Any, (Safe("<b>x</b>"), 201), 201, "<b>x</b>"),
        (str, p("<").to_html(), 200, "<p>&lt;</p>"),
        (Any, p("<").to_html(), 200, "<p>&lt;</p>"),
        (Any, (p("<").to_html(), 201), 201, "<p>&lt;</p>"),
        # These stay JSON
        (div | dict[str, int], {"a": 1}, 200, '{"a":1}'),
        (div | Item, Item(name="x"), 200, '{"name":"x"}'),
        (Item | JSONResponse, Item(name="x"), 200, '{"name":"x"}'),
        (div | list[int], [], 200, "[]"),
        (list[Item], [Item(name="x")], 200, '[{"name":"x"}]'),
        (list[int], [], 200, "[]"),
        (Any, [], 200, "[]"),
        (str, "<b>", 200, '"<b>"'),
        (str, p("x").to_html() + "<", 200, '"<p>x</p><"'),
        (Any, [1, "a"], 200, '[1,"a"]'),
        (Any, ([], 201), 200, "[[],201]"),
        (None, None, 200, "null"),
    ],
)
def test_return_types(annotation: Any, result: Any, status: int, text: str) -> None:
    app = FastAPI()
    app.router.route_class = LudicRoute

    def handler() -> Any:
        return result

    handler.__annotations__["return"] = annotation
    app.get("/")(handler)
    response = TestClient(app, follow_redirects=False).get("/")
    assert (response.status_code, response.text) == (status, text)
    if text:
        is_html = text.startswith("<")
        media_type = "text/html; charset=utf-8" if is_html else "application/json"
        assert response.headers["content-type"] == media_type
    assert app.openapi()


@pytest.mark.parametrize("place", ["handler", "dependency", "nested", "tuple"])
@pytest.mark.parametrize(
    ("content_type", "text"),
    [
        ("text/javascript", 'f("\\u0027\\u003c")'),
        ("text/javascript; charset=utf-8", 'f("\\u0027\\u003c")'),
        ("Text/JavaScript", 'f("\\u0027\\u003c")'),
        ("application/json", 'f("\\u0027\\u003c")'),
        ("APPLICATION/JSON; charset=utf-8", 'f("\\u0027\\u003c")'),
        ("text/css", "f(\\27 \\3c )"),
        ("TEXT/CSS; charset=utf-8", "f(\\27 \\3c )"),
        # In the others, a t-string is a text as in HTML
        ("image/svg+xml", "f('&lt;)"),
        ("text/plain", "f('&lt;)"),
    ],
)
def test_template_with_the_type_in_the_parameter_response(
    place: str, content_type: str, text: str
) -> None:
    def set_type(response: Response) -> None:
        response.headers["Content-Type"] = content_type

    def handler(response: Response) -> Any:
        if place == "handler":
            set_type(response)
        if place == "tuple":
            response.headers["Content-Type"] = "text/html"
            return t"f({"'<"})", {"content-type": content_type}
        return t"f({"'<"})"

    app = FastAPI()
    outer = APIRouter(route_class=LudicRoute)
    inner = APIRouter(route_class=LudicRoute)
    if place == "nested":
        outer.dependencies.append(Depends(set_type))
    depends = [Depends(set_type)] if place == "dependency" else []
    inner.get("/", dependencies=depends)(handler)
    outer.include_router(inner, prefix="/inner")
    app.include_router(outer, prefix="/outer")

    response = TestClient(app).get("/outer/inner/")
    assert response.text == text
    assert response.headers.get_list("content-type") == [content_type]


class JSResponse(Response):
    media_type = "text/javascript"


class CSSResponse(Response):
    media_type = "Text/CSS"


class JSONLikeResponse(JSONResponse):
    media_type = "application/problem+json"


@pytest.mark.parametrize("place", ["route", "router", "include", "outer", "app"])
@pytest.mark.parametrize(
    ("cls", "content_type", "text"),
    [
        (JSResponse, "text/javascript; charset=utf-8", 'f("\\u0027\\u003c")'),
        (CSSResponse, "Text/CSS", "f(\\27 \\3c )"),
        # With these, a t-string is HTML
        (JSONLikeResponse, "text/html; charset=utf-8", "f('&lt;)"),
        (PlainTextResponse, "text/html; charset=utf-8", "f('&lt;)"),
        (HTMLResponse, "text/html; charset=utf-8", "f('&lt;)"),
    ],
)
def test_template_with_a_response_class(
    place: str, cls: type[Response], content_type: str, text: str
) -> None:
    def default(name: str) -> dict[str, Any]:
        return {"default_response_class": cls} if place == name else {}

    app = FastAPI(**default("app"))
    outer = APIRouter(route_class=LudicRoute, **default("outer"))
    inner = APIRouter(route_class=LudicRoute, **default("router"))
    options: dict[str, Any] = {"response_class": cls} if place == "route" else {}
    inner.get("/", **options)(lambda: t"f({"'<"})")
    inner.get("/list", **options)(lambda: ([t"f({"'<"})"], 201))
    inner.get("/element", **options)(lambda: p("'<"))
    inner.get("/elements", **options)(lambda: [p("'<")])
    inner.get("/safe", **options)(lambda: Safe("<b>"))
    outer.include_router(inner, prefix="/inner", **default("include"))
    app.include_router(outer, prefix="/outer")

    client = TestClient(app)
    for path in ("/", "/list"):
        response = client.get(f"/outer/inner{path}")
        assert response.text == text
        assert response.headers.get_list("content-type") == [content_type]
    for path, html in (("/element", "<p>'&lt;</p>"), ("/safe", "<b>")):
        response = client.get(f"/outer/inner{path}")
        assert response.text == html
        assert response.headers["content-type"] == "text/html; charset=utf-8"
    assert client.get("/outer/inner/elements").text == "<p>'&lt;</p>"


def test_nosniff_for_templates() -> None:
    app = FastAPI()
    app.router.route_class = LudicRoute
    name = "X-Content-Type-Options"

    @app.get("/{result}")
    def handler(result: str, response: Response, own: bool = False) -> Any:
        if own:
            response.headers[name] = "own"
        if result == "tuple":
            return t"{'a'}", {name: "tuple"}
        if result == "js":
            response.headers["Content-Type"] = "text/javascript"
        return p("a") if result == "element" else t"{'a'}"

    @app.get("/class/json", response_class=JSONResponse)
    def json_class() -> Template:
        return t"{'a'}"

    client = TestClient(app)
    for path, expected in (
        ("/template", ["nosniff"]),
        ("/template?own=1", ["own"]),
        ("/tuple", ["tuple"]),
        ("/tuple?own=1", ["tuple"]),
        ("/js", []),
        ("/js?own=1", ["own"]),
        ("/element", []),
        ("/element?own=1", ["own"]),
        ("/class/json", ["nosniff"]),
    ):
        assert client.get(path).headers.get_list(name) == expected, path


def test_types_that_win_over_the_response_class() -> None:
    app = FastAPI(default_response_class=JSResponse)
    app.router.route_class = LudicRoute

    @app.get("/")
    def handler(response: Response, in_tuple: bool = False) -> Any:
        response.headers["Content-Type"] = "text/css"
        if in_tuple:
            return t"f({"'"})", {"Content-Type": "text/html"}
        return t"f({"'"})"

    @app.get("/own", response_class=HTMLResponse)
    def own() -> Template:
        return t"f({"'"})"

    client = TestClient(app)
    for path, content_type, text in (
        ("/", "text/css", "f(\\27 )"),
        ("/?in_tuple=1", "text/html", "f(')"),
        ("/own", "text/html; charset=utf-8", "f(')"),
    ):
        response = client.get(path)
        assert (response.headers["content-type"], response.text) == (content_type, text)


def test_template_with_javascript() -> None:
    app = FastAPI()
    app.router.route_class = LudicRoute

    @app.get("/")
    def handler() -> tuple[Template, dict[str, str]]:
        return t"greet('{"'"}')", {"Content-Type": "text/javascript"}

    assert TestClient(app).get("/").text == "greet('\\u0027')"


def test_returned_generators() -> None:
    app = FastAPI()
    app.router.route_class = LudicRoute
    app.get("/html")(lambda: (p(i) for i in range(2)))
    app.get("/json")(lambda: ({"a": i} for i in range(2)))
    client = TestClient(app)
    assert client.get("/html").text == "<p>0</p><p>1</p>"
    assert client.get("/json").json() == [{"a": 0}, {"a": 1}]


def test_status_code_of_the_route() -> None:
    router, app = APIRouter(route_class=LudicRoute), FastAPI()
    app.router.route_class = LudicRoute

    def create() -> dict[str, int]:
        return {"a": 1}

    def delete() -> None: ...

    def element() -> div:
        return div("x")

    app.post("/create", status_code=201)(create)
    app.post("/delete", status_code=204)(delete)
    router.post("/element", status_code=202)(element)
    app.include_router(router)
    client, paths = TestClient(app), app.openapi()["paths"]
    for path, status, text in (
        ("/create", 201, '{"a":1}'),
        ("/delete", 204, ""),
        ("/element", 202, "<div>x</div>"),
    ):
        response = client.post(path)
        assert (response.status_code, response.text) == (status, text)
        assert list(paths[path]["post"]["responses"]) == [str(status)]


@pytest.mark.parametrize(
    ("annotation", "method", "route_status", "for_htmx", "for_others"),
    [
        (None, "DELETE", None, (200, ""), (200, "null")),
        (Any, "DELETE", None, (200, ""), (200, "null")),
        (None, "POST", None, (204, ""), (200, "null")),
        (None, "DELETE", 204, (204, ""), (204, "")),
        (None, "POST", 200, (200, ""), (200, "null")),
        (div | None, "DELETE", None, (200, ""), (204, "")),
        (div | None, "POST", None, (204, ""), (204, "")),
        (div | None, "DELETE", 202, (202, ""), (202, "")),
    ],
)
def test_none_for_htmx(
    annotation: Any,
    method: str,
    route_status: int | None,
    for_htmx: tuple[int, str],
    for_others: tuple[int, str],
) -> None:
    router, app = APIRouter(route_class=LudicRoute), FastAPI()

    def handler() -> None: ...

    handler.__annotations__["return"] = annotation
    router.add_api_route("/", handler, methods=[method], status_code=route_status)
    app.include_router(router, prefix="/in")
    client = TestClient(app)
    for headers, expected in (({"HX-Request": "true"}, for_htmx), ({}, for_others)):
        response = client.request(method, "/in/", headers=headers)
        assert (response.status_code, response.text) == expected
        if not response.text:
            assert "content-type" not in response.headers or response.status_code == 204


def test_none_for_htmx_keeps_headers_and_tasks() -> None:
    app = FastAPI()
    done: list[int] = []
    app.router.route_class = LudicRoute

    @app.delete("/{status}")
    def delete(status: int, response: Response, tasks: BackgroundTasks) -> None:
        response.status_code = status
        response.headers["HX-Trigger"] = "deleted"
        response.set_cookie("a", "b")
        tasks.add_task(done.append, status)

    client = TestClient(app)
    for status in (200, 202):
        response = client.delete(f"/{status}", headers={"HX-Request": "true"})
        assert (response.status_code, response.text) == (status, "")
        assert response.headers["HX-Trigger"] == "deleted"
        assert response.cookies["a"] == "b"
    assert done == [200, 202]


class NotStoredResponse(JSONResponse):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.headers["Cache-Control"] = "no-store"


def test_none_for_htmx_keeps_headers_of_the_response_class() -> None:
    app = FastAPI(default_response_class=NotStoredResponse)
    app.router.route_class = LudicRoute

    @app.delete("/")
    def delete(response: Response) -> None:
        response.set_cookie("a", "1")
        response.set_cookie("b", "2")

    response = TestClient(app).delete("/", headers={"HX-Request": "true"})
    assert (response.status_code, response.text) == (200, "")
    assert response.headers.get_list("cache-control") == ["no-store"]
    assert len(response.headers.get_list("set-cookie")) == 2
    assert "content-type" not in response.headers


def test_none_for_a_stream_is_the_same_for_htmx() -> None:
    app = FastAPI()
    app.router.route_class = LudicRoute
    app.get("/", response_class=StreamingResponse)(lambda: None)
    for headers in ({}, {"HX-Request": "true"}):
        # Starlette cannot iterate over None, which it finds after it sent the status
        with pytest.raises(TypeError, match="NoneType"):
            TestClient(app).get("/", headers=headers)
        client = TestClient(app, raise_server_exceptions=False)
        response = client.get("/", headers=headers)
        assert (response.status_code, response.text) == (200, "")


def set_in_dependency(response: Response) -> None:
    response.set_cookie("dependency", "1")
    response.headers["X-Dependency"] = "1"


@pytest.mark.parametrize("is_included", [False, True])
@pytest.mark.parametrize(
    ("result", "text"),
    [
        ({"a": 1}, '{"a":1}'),
        (p("x"), "<p>x</p>"),
        (t"{p('x')}", "<p>x</p>"),
        (Safe("<p>x</p>"), "<p>x</p>"),
        ([p("x")], "<p>x</p>"),
        (None, ""),
    ],
)
def test_parameter_response(result: Any, text: str, is_included: bool) -> None:
    app, router, done = FastAPI(), APIRouter(route_class=LudicRoute), list[str]()

    @router.post("/", status_code=202, dependencies=[Depends(set_in_dependency)])
    def handler(
        response: Response, tasks: BackgroundTasks, status: int | None = None
    ) -> Any:
        response.set_cookie("a", "1")
        response.set_cookie("b", "2")
        response.headers["HX-Trigger"] = "saved"
        response.headers.append("Vary", "A")
        response.headers.append("Vary", "B")
        if status:
            response.status_code = status
        tasks.add_task(done.append, "task")
        return result

    if is_included:
        outer = APIRouter()
        outer.include_router(router, prefix="/b")
        app.include_router(outer, prefix="/a")
    else:
        app.router.routes.extend(router.routes)

    path = "/a/b/" if is_included else "/"
    for params, status in (({}, 202), ({"status": 201}, 201)):
        response = TestClient(app).post(
            path, params=params, headers={"HX-Request": "true"}
        )
        assert (response.status_code, response.text) == (status, text)
        assert dict(response.cookies) == {"a": "1", "b": "2", "dependency": "1"}
        assert response.headers["HX-Trigger"] == "saved"
        assert response.headers["X-Dependency"] == "1"
        assert response.headers.get_list("Vary") == ["A", "B"]
        assert int(response.headers["content-length"]) == len(text)
        assert len(response.headers.get_list("content-type")) == bool(text)
    assert done == ["task", "task"]


def test_returned_tuple_wins_over_the_parameter_response() -> None:
    app = FastAPI()
    app.router.route_class = LudicRoute
    returned = {"hx-trigger": "mine", "Set-Cookie": "b=2"}

    def set_response(response: Response) -> None:
        response.status_code = 201
        response.headers["HX-Trigger"] = "other"
        response.headers["X-A"] = "a"
        response.set_cookie("a", "1")

    for path, content in (("/html", p("x")), ("/none", None)):

        @app.get(path, status_code=202)
        def handler(
            response: Response, content: Any = Depends(lambda c=content: c)
        ) -> tuple[p | None, int, dict[str, str]]:
            set_response(response)
            return content, 409, returned

        response = TestClient(app).get(path)
        assert response.status_code == 409
        assert response.headers.get_list("HX-Trigger") == ["mine"]
        assert response.headers["X-A"] == "a"
        assert dict(response.cookies) == {"a": "1", "b": "2"}


def test_returned_response_stays_as_it_is() -> None:
    app = FastAPI()
    app.router.route_class = LudicRoute

    @app.get("/{name}")
    def handler(name: str, response: Response) -> Any:
        set_in_dependency(response)
        response.status_code = 201
        is_html = name == "html"
        return LudicResponse(p("x")) if is_html else RedirectResponse("/", 303)

    client = TestClient(app, follow_redirects=False)
    for name, status in (("html", 200), ("redirect", 303)):
        response = client.get(f"/{name}")
        assert response.status_code == status
        assert not response.cookies
        assert "X-Dependency" not in response.headers


def test_parameter_response_changes_the_type_or_removes_the_body() -> None:
    app = FastAPI()
    app.router.route_class = LudicRoute

    @app.get("/type")
    def get_type(response: Response) -> p:
        response.headers["Content-Type"] = "application/xhtml+xml"
        return p("x")

    @app.get("/status/{status}")
    def get_status(status: int, response: Response) -> p:
        response.status_code = status
        response.headers["X-A"] = "a"
        return p("x")

    client = TestClient(app)
    types = client.get("/type").headers.get_list("content-type")
    assert types == ["application/xhtml+xml"]
    for status in (204, 304):
        response = client.get(f"/status/{status}")
        assert (response.status_code, response.text) == (status, "")
        assert response.headers["X-A"] == "a"
        assert "content-length" not in response.headers


def test_status_200_from_the_handler_for_htmx() -> None:
    app = FastAPI()
    app.router.route_class = LudicRoute

    @app.post("/")
    def handler(response: Response) -> None:
        response.status_code = 200

    response = TestClient(app).post("/", headers={"HX-Request": "true"})
    assert (response.status_code, response.text) == (200, "")


type Nothing = Annotated[tuple[None, int], "Nothing"]
TRIGGER = {"HX-Trigger": "x"}


@pytest.mark.parametrize(
    ("annotation", "result", "for_htmx", "for_others"),
    [
        (tuple[None, int], (None, 204), (204, ""), (204, "")),
        (tuple[None, int, dict[str, str]], (None, 202, TRIGGER), (202, ""), (202, "")),
        (tuple[None, dict[str, str]], (None, TRIGGER), (204, ""), (204, "")),
        (Nothing, (None, 404), (404, ""), (404, "")),
        (dict[str, int] | Nothing, (None, 404), (404, ""), (404, "")),
        (tuple[p | None, int], (None, 404), (404, ""), (404, "")),
        # Without a type, it can be data
        ("missing", (None, 404), (404, ""), (200, "[null,404]")),
        (Any, (None, 404), (404, ""), (200, "[null,404]")),
        (Any, (None, 202, TRIGGER), (202, ""), (200, '[null,202,{"HX-Trigger":"x"}]')),
        (Any, (None, TRIGGER), (204, ""), (200, '[null,{"HX-Trigger":"x"}]')),
        (Any, (None, 5), (200, "[null,5]"), (200, "[null,5]")),
        (Any, (None, 600), (200, "[null,600]"), (200, "[null,600]")),
        (Any, (None, "a"), (200, '[null,"a"]'), (200, '[null,"a"]')),
        (Any, (None,), (200, "[null]"), (200, "[null]")),
        (Any, (), (200, "[]"), (200, "[]")),
        # The type says that it is data
        (dict[str, int] | Nothing, {"a": 1}, (200, '{"a":1}'), (200, '{"a":1}')),
        (tuple[int | None, int], (None, 204), (200, "[null,204]"), (200, "[null,204]")),
        (tuple[None], (None,), (200, "[null]"), (200, "[null]")),
    ],
)
def test_none_in_a_tuple(
    annotation: Any, result: Any, for_htmx: tuple[int, str], for_others: tuple[int, str]
) -> None:
    router, app = APIRouter(route_class=LudicRoute), FastAPI()

    def handler(response: Response):  # type: ignore[no-untyped-def]
        response.set_cookie("a", "1")
        response.headers["HX-Trigger"] = "other"
        return result

    if annotation != "missing":
        handler.__annotations__["return"] = annotation
    router.get("/")(handler)
    app.include_router(router, prefix="/in")
    client = TestClient(app)
    for headers, expected in (({"HX-Request": "true"}, for_htmx), ({}, for_others)):
        response = client.get("/in/", headers=headers)
        assert (response.status_code, response.text) == expected
        assert response.cookies["a"] == "1"
        is_returned = not response.text and TRIGGER in result
        trigger = "x" if is_returned else "other"
        assert response.headers.get_list("HX-Trigger") == [trigger]


def test_none_in_a_tuple_is_not_described_as_json() -> None:
    app = FastAPI()
    app.router.route_class = LudicRoute

    @app.get("/none")
    def none() -> tuple[None, int]:
        return None, 204

    @app.get("/data")
    def data() -> tuple[int | None, int]:
        return None, 204

    paths = app.openapi()["paths"]
    assert "content" not in paths["/none"]["get"]["responses"]["200"]
    assert "content" in paths["/data"]["get"]["responses"]["200"]


def test_none_and_status_of_the_parameter_response_and_the_route() -> None:
    app = FastAPI()
    app.router.route_class = LudicRoute

    @app.get("/", status_code=202)
    def handler(response: Response, status: int = 0) -> tuple[None, dict[str, str]]:
        if status:
            response.status_code = status
        return None, TRIGGER

    client = TestClient(app)
    assert client.get("/").status_code == 202
    assert client.get("/?status=201").status_code == 201


def test_returned_json_null_stays_for_htmx() -> None:
    app = FastAPI()
    app.router.route_class = LudicRoute
    app.get("/")(lambda: JSONResponse(None))
    response = TestClient(app).get("/", headers={"HX-Request": "true"})
    assert (response.status_code, response.text) == (200, "null")


def test_app_called_by_a_dependency_does_not_change_the_request() -> None:
    inner, app = FastAPI(), FastAPI()
    inner.router.route_class = app.router.route_class = LudicRoute

    @inner.get("/")
    def get_inner() -> p:
        return p("inner")

    async def call_inner() -> Any:
        transport = httpx.ASGITransport(app=inner)
        async with httpx.AsyncClient(transport=transport, base_url="http://a") as c:
            return (await c.get("/")).text

    @app.delete("/", dependencies=[Depends(call_inner)])
    async def delete() -> None:
        await call_inner()

    response = TestClient(app).delete("/", headers={"HX-Request": "true"})
    assert (response.status_code, response.text) == (200, "")


class Hello:
    def __call__(self, name: str = "x") -> p:
        return p(name)


class AsyncHello:
    __slots__ = ()

    async def __call__(self, name: str = "x") -> p | None:
        return p(name)


def hello(tag: str, name: str = "x") -> p:
    return p(name, id=tag)


async def async_hello(tag: str, name: str = "x") -> tuple[p, int]:
    return p(name, id=tag), 200


@pytest.mark.parametrize("is_included", [False, True])
@pytest.mark.parametrize(
    ("handler", "text"),
    [
        (Hello(), "<p>a</p>"),
        (AsyncHello(), "<p>a</p>"),
        (Hello().__call__, "<p>a</p>"),
        (functools.partial(hello, "1"), '<p id="1">a</p>'),
        (functools.partial(hello, tag="1"), '<p id="1">a</p>'),
        (functools.partial(async_hello, "1"), '<p id="1">a</p>'),
        (functools.partial(Hello()), "<p>a</p>"),
    ],
)
def test_handler_that_is_an_object(handler: Any, text: str, is_included: bool) -> None:
    router, app = APIRouter(route_class=LudicRoute), FastAPI()
    router.add_api_route("/hello", handler, name="hello")
    if is_included:
        app.include_router(router)
    else:
        app.router.routes.extend(router.routes)
    response = TestClient(app).get("/hello?name=a")
    assert (response.status_code, response.text) == (200, text)
    assert response.headers["content-type"] == "text/html; charset=utf-8"
    assert find_address(app.routes, handler, {}) == "/hello"
    (parameter, *_) = app.openapi()["paths"]["/hello"]["get"]["parameters"][-1:]
    assert parameter["name"] == "name"


def test_object_that_returns_data() -> None:
    class Items:
        def __call__(self) -> list[Item]:
            return [Item(name="x")]

    class Stream:
        def __call__(self) -> Iterator[Item]:
            yield Item(name="x")

    app, plain = FastAPI(), FastAPI()
    app.router.route_class = LudicRoute
    for path, handler in (("/items", Items()), ("/stream", Stream())):
        app.add_api_route(path, handler, response_model=None)
        plain.add_api_route(path, handler, response_model=None)
        response, expected = (TestClient(a).get(path) for a in (app, plain))
        assert response.text == expected.text
        assert response.headers == expected.headers


@pytest.mark.parametrize("is_default", [False, True])
@pytest.mark.parametrize("cls", [HTMLResponse, PlainTextResponse, Response])
def test_none_with_another_response_class(cls: Any, is_default: bool) -> None:
    kwargs: Any = {"default_response_class" if is_default else "response_class": cls}
    app = FastAPI(**(kwargs if is_default else {}))
    router = APIRouter(route_class=LudicRoute)

    @router.post("/clear", **({} if is_default else kwargs))
    def clear(status: int | None = None):  # type: ignore[no-untyped-def]
        return (None, status) if status else None

    app.include_router(router)
    client = TestClient(app, headers={"HX-Request": "true"})
    response = client.post("/clear")
    assert (response.status_code, response.text) == (200, "")
    assert client.post("/clear?status=204").status_code == 204


@pytest.mark.parametrize("cls", [None, HTMLResponse])
def test_forgotten_return_is_an_error(cls: Any) -> None:
    app = FastAPI(**({"default_response_class": cls} if cls else {}))
    app.router.route_class = LudicRoute

    @app.post("/type")
    def with_type() -> Item:
        return None  # type: ignore[return-value]  # ty: ignore[invalid-explicit-return]

    app.post("/model", response_model=Item)(lambda: None)
    client = TestClient(app, headers={"HX-Request": "true"})
    for path in ("/type", "/model"):
        with pytest.raises(ResponseValidationError):
            client.post(path)


class RouteWithItsOwnHandler(LudicRoute):
    def get_route_handler(self) -> Any:
        return APIRoute.get_route_handler(self)


def test_handler_without_the_request() -> None:
    app = FastAPI()
    app.router.route_class = RouteWithItsOwnHandler

    def show(name: str) -> Any:
        contents = {"p": p("x"), "error": (p("x"), 409), "none": (None, 404)}
        return contents.get(name)

    def nothing() -> p | None:
        return None

    app.get("/nothing")(nothing)
    app.get("/{name}", status_code=202)(show)
    client = TestClient(app, headers={"HX-Request": "true"})
    for path, status, text in (
        ("/p", 202, "<p>x</p>"),
        ("/error", 409, "<p>x</p>"),
        ("/nothing", 204, ""),
        ("/none", 202, "[null,404]"),
    ):
        response = client.get(path)
        assert (response.status_code, response.text) == (status, text)

    route: Any = app.routes[-1]
    assert asyncio.run(route.endpoint("p")).body == b"<p>x</p>"
    assert asyncio.run(route.endpoint("other")) is None


def test_handler_gets_the_parameters_that_it_declares() -> None:
    app = FastAPI()
    app.router.route_class = LudicRoute

    @app.get("/projects/{project_id}/tasks/{id}")
    def show(id: int) -> div:
        return div(id)

    @app.get("/tags/{name}")
    def tag(request: Request, name: str) -> div:
        return div(request.url_path_for(tag, name=f"{name}/x"))

    client = TestClient(app)
    assert client.get("/projects/1/tasks/2").text == "<div>2</div>"
    with pytest.raises(AssertionError, match=r"The address of tag got name='a/x'"):
        client.get("/tags/a")


def test_query_is_read_by_fastapi_and_not_by_ludic() -> None:
    """The rules of ``LudicApp`` for values from the address are not for FastAPI."""
    app = FastAPI()
    app.router.route_class = LudicRoute

    @app.get("/")
    def show(page: int = 1, _size: int = 5, tags: str | None = None) -> p:
        return p(repr((page, _size, tags)))

    client = TestClient(app)
    assert client.get("/?page=2&_size=6&tags=").text == "<p>(2, 6, '')</p>"
    for url in ("/?page=abc", "/?page="):
        response = client.get(url)
        assert response.status_code == 422
        assert response.json()["detail"][0]["loc"] == ["query", "page"]
