import functools
from typing import Any

import pytest
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.requests import Request as StarletteRequest
from starlette.responses import PlainTextResponse
from starlette.routing import Mount, WebSocketRoute
from starlette.testclient import TestClient
from starlette.websockets import WebSocket, WebSocketDisconnect

from ludic.html import p
from ludic.web import LudicApp, Request
from ludic.web.exceptions import (
    BadGatewayError,
    BadRequestError,
    ClientError,
    ForbiddenError,
    GatewayTimeoutError,
    InternalServerError,
    MethodNotAllowedError,
    NotFoundError,
    NotImplementedError,
    PaymentRequiredError,
    ServerError,
    ServiceUnavailableError,
    TooManyRequestsError,
    UnauthorizedError,
)

app = LudicApp()


@app.get("/")
async def index() -> p:
    return p("hello world")


@app.get("/error")
async def error() -> p:
    raise RuntimeError("error happened")


@app.post("/only-post")
async def only_post() -> p:
    return p("only post")


@app.get("/not-found")
async def page_not_found() -> p:
    raise NotFoundError("This page does not exist.")


@app.exception_handler(404)
async def not_found(request: Request) -> p:
    return p(t"page {request.url.path} does not exist")


@app.exception_handler(405)
async def method_not_allowed() -> p:
    return p("method not allowed")


@app.exception_handler(500)
async def server_error(exception: Exception) -> p:
    return p(t"server error: {exception}")


def test_exception_handling() -> None:
    test_data = [
        ("/", 200, "hello world"),
        ("/not-found", 404, "page /not-found does not exist"),
        ("/only-post", 405, "method not allowed"),
        ("/error", 500, "server error: error happened"),
    ]

    with TestClient(app, raise_server_exceptions=False) as client:
        for path, status, content in test_data:
            response = client.get(path)
            assert response.status_code == status
            assert response.text == p(content).to_html()


def test_exceptions() -> None:
    test_data = [
        (ClientError, 400),
        (BadRequestError, 400),
        (UnauthorizedError, 401),
        (PaymentRequiredError, 402),
        (ForbiddenError, 403),
        (NotFoundError, 404),
        (MethodNotAllowedError, 405),
        (TooManyRequestsError, 429),
        (ServerError, 500),
        (InternalServerError, 500),
        (NotImplementedError, 501),
        (BadGatewayError, 502),
        (ServiceUnavailableError, 503),
        (GatewayTimeoutError, 504),
    ]

    for Error, status_code in test_data:
        assert issubclass(Error, Exception)
        with pytest.raises(Error) as error:
            raise Error("test message")

        assert (
            error.exconly()
            == f"ludic.web.exceptions.{Error.__name__}: {status_code}: test message"
        )


def test_status_without_its_own_exception() -> None:
    app = LudicApp()

    @app.post("/text")
    async def text() -> p:
        raise ClientError("Name already taken", status_code=409)

    @app.post("/html")
    async def html() -> tuple[p, int]:
        return p("Name already taken"), 409

    with TestClient(app) as client:
        response = client.post("/text")
        assert response.status_code == 409
        assert response.headers["content-type"].startswith("text/plain")
        assert response.text == "Name already taken"

        response = client.post("/html")
        assert response.status_code == 409
        assert response.headers["content-type"].startswith("text/html")
        assert response.text == "<p>Name already taken</p>"


def test_finished_html() -> None:
    app = LudicApp()

    @app.exception_handler(404)
    def not_found() -> str:
        return p("<").to_html()

    @app.exception_handler(405)
    def not_allowed() -> str:
        return p("a").to_html() + "<"

    @app.get("/get")
    def index() -> p:
        return p("a")

    response = TestClient(app).get("/")
    assert (response.status_code, response.text) == (404, "<p>&lt;</p>")
    assert response.headers["content-type"].startswith("text/html")
    response = TestClient(app).post("/get")
    assert (response.status_code, response.text) == (405, "<p>a</p><")
    assert response.headers["content-type"].startswith("text/plain")


class ConflictError(Exception):
    pass


@pytest.mark.parametrize(
    ("result", "status", "media_type", "text"),
    [
        (p("x"), 500, "text/html", "<p>x</p>"),
        ((p("x"), 409), 409, "text/html", "<p>x</p>"),
        ((p("x"), {"X-A": "b"}), 500, "text/html", "<p>x</p>"),
        (([p("x"), "<"], 409, {"X-A": "b"}), 409, "text/html", "<p>x</p>&lt;"),
        (t"{p('x')}", 500, "text/html", "<p>x</p>"),
        ("<b>", 500, "text/plain", "<b>"),
        (("gone", 410), 410, "text/plain", "gone"),
        (None, 500, None, ""),
        ((None, 404), 404, None, ""),
        (PlainTextResponse("x", 418), 418, "text/plain", "x"),
    ],
)
def test_handler_returns(
    result: Any, status: int, media_type: str | None, text: str
) -> None:
    app = LudicApp()
    app.add_exception_handler(ConflictError, lambda: result)

    @app.delete("/")
    def fail() -> None:
        raise ConflictError

    response = TestClient(app).delete("/", headers={"HX-Request": "true"})
    assert (response.status_code, response.text) == (status, text)
    content_type = response.headers.get("content-type", "").partition(";")[0]
    assert content_type == (media_type or "")
    assert ("X-A" in response.headers) is ("X-A" in str(result))


def test_handler_returns_the_status_of_the_exception() -> None:
    for result in (None, "x", [p("x")], (p("x"), {"X-A": "b"})):
        app = LudicApp(exception_handlers={404: lambda result=result: result})
        assert TestClient(app).get("/").status_code == 404


@pytest.mark.parametrize("result", [{"a": 1}, b"x"])
def test_handler_returns_something_else(result: Any) -> None:
    app = LudicApp(exception_handlers={404: lambda: result})
    with pytest.raises(ValueError, match="Return an element"):
        TestClient(app).get("/")


def typed(request: Request, exc: ClientError) -> str:
    return get_text(request, exc)


def typed_in_another_order(exc: ClientError, request: StarletteRequest) -> str:
    return get_text(request, exc)


def without_types(request, exc):  # type: ignore[no-untyped-def]
    return get_text(request, exc)


def other_names(req, error):  # type: ignore[no-untyped-def]
    return get_text(req, error)


def only_request_typed(request: Request, exc) -> str:  # type: ignore[no-untyped-def]
    return get_text(request, exc)


def only_exception_typed(exc: ClientError, req) -> str:  # type: ignore[no-untyped-def]
    return get_text(req, exc)


def with_union(request: Request | None, exc: ClientError | ValueError) -> str:
    return get_text(request, exc)


def with_default(request: Any, exc: Any, prefix: str = "") -> str:
    return prefix + get_text(request, exc)


def with_text(request: "Request", exc: "ClientError") -> str:  # noqa: UP037
    return get_text(request, exc)


def with_unknown_names(request: "Missing", exc: Missing) -> str:  # type: ignore[name-defined]  # noqa: F821, UP037  # ty: ignore[unresolved-reference]
    return get_text(request, exc)


class WithCall:
    async def __call__(self, request: Request, exc: ClientError) -> str:
        return get_text(request, exc)


def get_text(request: Any, exc: Any) -> str:
    return f"{request.url.path} {type(exc).__name__}"


@pytest.mark.parametrize(
    "handler",
    [
        typed,
        typed_in_another_order,
        without_types,
        other_names,
        only_request_typed,
        only_exception_typed,
        with_union,
        with_default,
        with_text,
        with_unknown_names,
        WithCall(),
        functools.partial(with_default, prefix=""),
        lambda request, exc: get_text(request, exc),
    ],
)
def test_parameters(handler: Any) -> None:
    app = LudicApp(exception_handlers={404: handler})
    assert TestClient(app).get("/a").text == "/a HTTPException"


def test_single_parameter_without_a_type() -> None:
    for handler, text in (
        (lambda request: request.url.path, "/a"),
        (lambda exc: exc.detail, "Not Found"),
        (lambda e: e.detail, "Not Found"),
    ):
        app = LudicApp(exception_handlers={404: handler})
        assert TestClient(app).get("/a").text == text


def test_websocket() -> None:
    app = LudicApp()
    errors: list[Exception] = []

    @app.exception_handler(ConflictError)
    async def close(websocket: WebSocket, exc: ConflictError) -> None:
        errors.append(exc)
        await websocket.close(4000)

    async def connect(websocket: WebSocket) -> None:
        await websocket.accept()
        raise ConflictError

    app.router.routes.append(WebSocketRoute("/", connect))
    with TestClient(app).websocket_connect("/") as websocket:
        with pytest.raises(WebSocketDisconnect) as info:
            websocket.receive_text()
    assert info.value.code == 4000
    assert len(errors) == 1


def test_request_is_the_same_as_in_other_handlers() -> None:
    """It finds the address of a function, also if no handler has run before."""

    async def fail(scope: Any, receive: Any, send: Any) -> None:
        raise RuntimeError

    def with_middleware(app: Any) -> Any:
        async def run(scope: Any, receive: Any, send: Any) -> None:
            is_failing = scope.get("path") == "/middleware"
            await (fail if is_failing else app)(scope, receive, send)

        return run

    def home() -> p:
        raise ConflictError

    async def show(request: Request, exc: Exception) -> p:
        # Starlette gives nothing to read to the handler of all exceptions
        is_other = isinstance(exc, RuntimeError)
        sent = "abc" if is_other else (await request.body()).decode()
        return p(request.url_path_for(home), " ", type(exc).__name__, " ", sent)

    def show_sync(request: StarletteRequest) -> p:
        assert isinstance(request, Request)
        return p(request.url_path_for(home))

    middleware = [Middleware(with_middleware)]
    app = LudicApp(middleware=middleware, exception_handlers={405: show_sync})
    app.get("/home")(home)
    for key in (404, ConflictError, Exception):
        app.add_exception_handler(key, show)
    client = TestClient(app, raise_server_exceptions=False)
    assert client.post("/home").text == "<p>/home</p>"
    for path, text in {
        "/missing": "/home HTTPException",
        "/home": "/home ConflictError",
        "/middleware": "/home RuntimeError",
    }.items():
        response = client.request("GET", path, content="abc")
        assert response.text == f"<p>{text} abc</p>"

    outer = Starlette(routes=[Mount("/in", app)])
    client = TestClient(outer)
    assert client.get("/in/missing").text == "<p>/in/home HTTPException </p>"
