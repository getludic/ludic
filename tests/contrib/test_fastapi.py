import functools
from collections.abc import Callable
from typing import Any

import pytest
from fastapi import APIRouter, BackgroundTasks, Depends, FastAPI, Response, WebSocket
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from starlette.datastructures import URLPath
from starlette.responses import RedirectResponse
from starlette.routing import BaseRoute, Match, NoMatchFound

from ludic.attrs import GlobalAttrs
from ludic.base import BaseElement
from ludic.catalog.layouts import Center, Stack
from ludic.components import Blank, Component
from ludic.contrib.fastapi import LudicRoute
from ludic.html import div, p, span
from ludic.types import AnyChildren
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


@app.get("/f-string")
async def f_string_test() -> span:
    return span(f"Result: {p('This is a test')}")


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


def test_formatter_cleanup_with_f_string() -> None:
    client = TestClient(app)
    response = client.get("/f-string")

    assert response.status_code == 200
    assert b"Result: <p>This is a test</p>" in response.content
    assert len(BaseElement.formatter.get()) == 0


def test_return_different_status_code() -> None:
    client = TestClient(app)
    response = client.get("/status-code")

    assert response.status_code == 202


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


def set_in_dependency(response: Response) -> None:
    response.set_cookie("dependency", "1")
    response.headers["X-Dependency"] = "1"


@pytest.mark.parametrize("is_included", [False, True])
@pytest.mark.parametrize(
    ("result", "text"),
    [
        ({"a": 1}, '{"a":1}'),
        (p("x"), "<p>x</p>"),
    ],
)
def test_parameter_response(result: Any, text: str, is_included: bool) -> None:
    app, router, done = FastAPI(), APIRouter(route_class=LudicRoute), []  # type: ignore[var-annotated]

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
