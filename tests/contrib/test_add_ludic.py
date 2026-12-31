"""One call makes an application of FastAPI ready for pages."""

import re
from collections.abc import AsyncIterator, Callable, Iterator
from typing import Annotated, Any

import pytest
from fastapi import APIRouter, Depends, FastAPI, HTTPException, WebSocket
from fastapi import Request as FastAPIRequest
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import JSONResponse, RedirectResponse, Response
from starlette.websockets import WebSocketDisconnect

from ludic.base import BaseElement
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.checks import HtmxWarning, check_attributes
from ludic.contrib.fastapi import LinkedStyles, LudicRoute, add_ludic
from ludic.html import button, h1, p
from ludic.web import LudicApp, Request

pytestmark = pytest.mark.usefixtures("new_process")


@pytest.fixture(autouse=True)
def without_checks() -> Iterator[None]:
    """An application with ``debug`` turns them on for all tests after it."""
    was_enabled = are_checks_on()
    check_attributes(False)
    yield
    check_attributes(was_enabled)


def are_checks_on() -> bool:
    return BaseElement._init_element.__name__ == "_init_checked"


class LoginError(Exception):
    pass


class PaymentError(Exception):
    status_code = 402


def create_app(**kwargs: Any) -> FastAPI:
    app = FastAPI(**kwargs)
    add_ludic(app)

    @app.get("/")
    def home() -> HtmlPage:
        return HtmlPage(Head(title="Home"), Body("Hi"))

    @app.get("/json")
    def data() -> dict[str, int]:
        return {"a": 1}

    @app.get("/items/{id}")
    def item(id: int) -> p:
        raise HTTPException(404, f"No item {id}")

    @app.get("/secret")
    async def secret() -> p:
        raise LoginError

    @app.get("/pay")
    def pay() -> p:
        raise PaymentError

    @app.get("/fails")
    def fails() -> p:
        raise RuntimeError("secret")

    return app


def get(app: FastAPI, path: str) -> Any:
    client = TestClient(app, raise_server_exceptions=False, follow_redirects=False)
    return client.get(path)


def stylesheets(text: str) -> list[str]:
    return re.findall('<link href="([^"]*)" rel="stylesheet"', text) or re.findall(
        '<link rel="stylesheet" href="([^"]*)"', text
    )


def not_found(request: Request, exc: StarletteHTTPException) -> p:
    return p(exc.detail, " ", request.url_path_for(not_found_link))


async def not_found_async(exc: StarletteHTTPException, request: FastAPIRequest) -> p:
    assert isinstance(request, Request)
    return p(exc.detail, " ", request.url_path_for(not_found_link))


def not_found_link() -> p:
    return p("Link")


def by_decorator(app: FastAPI, key: Any, handler: Any) -> None:
    assert app.exception_handler(key)(handler) is handler


def by_method(app: FastAPI, key: Any, handler: Any) -> None:
    app.add_exception_handler(key, handler)


@pytest.mark.parametrize("handler", [not_found, not_found_async])
@pytest.mark.parametrize("register", [by_decorator, by_method, None])
@pytest.mark.parametrize("is_before", [False, True])
def test_not_found(
    handler: Any, register: Callable[..., None] | None, is_before: bool
) -> None:
    if register is None:
        app = create_app(exception_handlers={404: handler})
    elif is_before:
        app = FastAPI()
        register(app, 404, handler)
        add_ludic(app)
        app.get("/items/{id}")(raise_404)
    else:
        app = create_app()
        register(app, 404, handler)
    app.get("/link")(not_found_link)

    response = get(app, "/missing")
    assert (response.status_code, response.text) == (404, "<p>Not Found /link</p>")
    assert response.headers["content-type"].startswith("text/html")
    response = get(app, "/items/5")
    assert (response.status_code, response.text) == (404, "<p>No item 5 /link</p>")


def raise_404(id: int) -> p:
    raise HTTPException(404, f"No item {id}")


@pytest.mark.parametrize(
    ("result", "status", "media_type", "text"),
    [
        (p("x"), 402, "text/html", "<p>x</p>"),
        ((p("x"), 409), 409, "text/html", "<p>x</p>"),
        (([p("x"), "<"], 409, {"X-A": "b"}), 409, "text/html", "<p>x</p>&lt;"),
        (t"{p('x')}", 402, "text/html", "<p>x</p>"),
        ("<b>", 402, "text/plain", "<b>"),
        (None, 402, "", ""),
        (JSONResponse({"a": 1}, 418), 418, "application/json", '{"a":1}'),
    ],
)
def test_handler_returns(result: Any, status: int, media_type: str, text: str) -> None:
    app = create_app()
    app.exception_handler(PaymentError)(lambda: result)
    response = get(app, "/pay")
    assert (response.status_code, response.text) == (status, text)
    content_type = response.headers.get("content-type", "")
    assert content_type.partition(";")[0] == media_type


def test_redirect() -> None:
    app = create_app()

    @app.get("/login")
    def login() -> p:
        return p("Login")

    @app.exception_handler(LoginError)
    def ask(request: Request) -> RedirectResponse:
        return RedirectResponse(request.url_path_for(login), 303)

    response = get(app, "/secret")
    assert (response.status_code, response.headers["location"]) == (303, "/login")


def test_error_of_the_server() -> None:
    for debug in (False, True):
        app = create_app(debug=debug)

        @app.exception_handler(500)
        async def failed(request: Request, exc: Exception) -> HtmlPage:
            return HtmlPage(Head(title="Sorry"), Body(type(exc).__name__))

        response = get(app, "/fails")
        assert response.status_code == 500
        # Starlette shows the developer where it was, also in a LudicApp
        assert ("Sorry" in response.text) is not debug
        assert ("secret" in response.text) is debug


def test_dependency_that_fails() -> None:
    app = create_app()
    closed: list[bool] = []

    async def get_user() -> AsyncIterator[str]:
        try:
            raise HTTPException(401, "Who are you?")
            yield "Ann"
        finally:
            closed.append(True)

    @app.get("/me")
    def me(user: Annotated[str, Depends(get_user)]) -> p:
        return p(user)

    assert get(app, "/me").json() == {"detail": "Who are you?"}

    @app.exception_handler(401)
    def ask(exc: StarletteHTTPException) -> tuple[p, dict[str, str]]:
        return p(exc.detail), {"HX-Retarget": "body"}

    app.middleware_stack = None  # As if it was not started yet
    response = get(app, "/me")
    assert (response.status_code, response.text) == (401, "<p>Who are you?</p>")
    assert response.headers["HX-Retarget"] == "body"
    assert closed == [True, True]


def test_errors_without_an_own_handler_are_json() -> None:
    with_ludic, without = create_app(), FastAPI()
    without.get("/items/{id}", response_model=None)(raise_404)
    for path in ("/missing", "/items/5", "/items/x"):
        response, other = get(with_ludic, path), get(without, path)
        assert response.status_code == other.status_code
        assert response.json() == other.json()
        assert response.headers == other.headers
    assert get(with_ludic, "/json").json() == {"a": 1}
    assert get(with_ludic, "/fails").text == "Internal Server Error"
    handlers = {*with_ludic.exception_handlers.values()}
    assert handlers == {*without.exception_handlers.values()}


def test_wrong_parameter_has_its_status() -> None:
    app = create_app()

    @app.exception_handler(RequestValidationError)
    def wrong(exc: RequestValidationError) -> p:
        return p(exc.errors()[0]["loc"][-1])

    response = get(app, "/items/x")
    assert (response.status_code, response.text) == (422, "<p>id</p>")


def test_websocket() -> None:
    app = create_app()

    @app.exception_handler(LoginError)
    async def close(websocket: WebSocket, exc: LoginError) -> None:
        await websocket.close(4000)

    @app.websocket("/ws")
    async def connect(websocket: WebSocket) -> None:
        await websocket.accept()
        raise LoginError

    with TestClient(app).websocket_connect("/ws") as websocket:
        with pytest.raises(WebSocketDisconnect) as info:
            websocket.receive_text()
    assert info.value.code == 4000


def test_second_call() -> None:
    app = create_app()
    build = app.build_middleware_stack
    add_ludic(app)
    assert app.build_middleware_stack is build
    get(app, "/")
    add_ludic(app)
    assert app.user_middleware == []

    late = FastAPI()
    get(late, "/")
    with pytest.raises(RuntimeError, match="before the application starts"):
        add_ludic(late)


def test_own_class_of_routes() -> None:
    class Route(LudicRoute):
        pass

    app = FastAPI()
    app.router.route_class = Route
    add_ludic(app)
    assert app.router.route_class is Route


def test_old_way_next_to_the_new_one() -> None:
    app = FastAPI()
    app.router.route_class = LudicRoute
    app.add_middleware(LinkedStyles)
    add_ludic(app)
    app.get("/")(lambda: HtmlPage(Head(title="Home"), Body("Hi")))
    app.exception_handler(404)(lambda: p("Nothing"))
    [url] = stylesheets(get(app, "/").text)
    assert get(app, url).status_code == 200
    assert get(app, "/missing").text == "<p>Nothing</p>"


@pytest.mark.parametrize("is_before", [False, True])
def test_login(is_before: bool) -> None:
    """The page with the login has its styles, whatever was added first."""

    async def login(request: FastAPIRequest, call_next: Any) -> Response:
        if request.url.path == "/login":
            response: Response = await call_next(request)
            return response
        return RedirectResponse("/login")

    app = FastAPI()
    if is_before:
        app.add_middleware(BaseHTTPMiddleware, dispatch=login)
    add_ludic(app)
    if not is_before:
        app.add_middleware(BaseHTTPMiddleware, dispatch=login)
    app.add_middleware(GZipMiddleware)

    @app.get("/login")
    def show() -> HtmlPage:
        return HtmlPage(Head(title="Login"), Body("Hi"))

    [url] = stylesheets(get(app, "/login").text)
    response = get(app, url)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/css")
    assert response.headers["content-encoding"] == "gzip"
    assert get(app, "/").status_code == 307
    assert len(app.user_middleware) == 2


def test_path_of_a_proxy_from_a_header() -> None:
    class Prefix:
        def __init__(self, app: Any) -> None:
            self.app = app

        async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
            if scope["type"] == "http":
                scope = {**scope, "root_path": "/shop"}
                scope["path"] = f"/shop{scope['path']}"
            await self.app(scope, receive, send)

    app = create_app()
    app.add_middleware(Prefix)
    [url] = stylesheets(get(app, "/").text)
    assert url.startswith("/shop/_ludic/styles/")
    # The proxy removes the prefix
    assert get(app, url.removeprefix("/shop")).status_code == 200


@pytest.mark.parametrize("create", [create_app, FastAPI, LudicApp])
def test_mounted_application(create: Callable[[], Any]) -> None:
    outer, inner = create(), create_app()

    @inner.exception_handler(404)
    def missing(request: Request) -> p:
        return p(request.url_path_for(home))

    @inner.get("/home")
    def home() -> p:
        return p("Home")

    outer.mount("/inner", inner)
    assert get(outer, "/inner/missing").text == "<p>/inner/home</p>"
    assert get(outer, "/missing").status_code == 404
    links = stylesheets(get(outer, "/inner/").text)
    assert len(links) == (0 if create is FastAPI else 1)
    for url in links:
        assert get(outer, url).status_code == 200


def test_router() -> None:
    app, router = create_app(), APIRouter(route_class=LudicRoute)

    @router.get("/page")
    def page() -> h1:
        raise LoginError

    @app.exception_handler(LoginError)
    def ask(request: Request) -> p:
        return p(request.url_path_for(page))

    app.include_router(router, prefix="/admin")
    response = get(app, "/admin/page")
    assert (response.status_code, response.text) == (500, "<p>/admin/page</p>")


def create_ludic_app(**kwargs: Any) -> LudicApp:
    return LudicApp(**kwargs)


@pytest.mark.parametrize("create", [create_app, create_ludic_app])
def test_debug_turns_the_checks_on(create: Callable[..., FastAPI | LudicApp]) -> None:
    with TestClient(create()) as client:
        client.get("/")
    assert not are_checks_on()

    create(debug=True)  # Before the start, for elements in the module
    assert are_checks_on()


@pytest.mark.parametrize("create", [create_app, create_ludic_app])
def test_debug_set_before_the_start(create: Callable[..., FastAPI | LudicApp]) -> None:
    app = create()
    app.debug = True

    @app.get("/page")
    def page() -> HtmlPage:
        return HtmlPage(button("Save", hx_post="/"), title="Books", lang="en")

    assert not are_checks_on()
    with pytest.warns(HtmxWarning, match="hx_post of button"):
        assert TestClient(app).get("/page").status_code == 200

    # Another application without it does not turn them off
    TestClient(create()).get("/")
    assert are_checks_on()
