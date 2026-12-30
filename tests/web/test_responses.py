import asyncio
import inspect
from collections.abc import Generator, Iterator
from http import HTTPStatus
from itertools import count
from string.templatelib import Template
from typing import Any, override

import pytest
from starlette._utils import AwaitableOrContextManager, AwaitableOrContextManagerWrapper
from starlette.applications import Starlette
from starlette.datastructures import FormData, Headers, QueryParams
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route
from starlette.testclient import TestClient
from starlette.websockets import WebSocket

from ludic.attrs import NoAttrs
from ludic.base import BaseElement
from ludic.components import Blank, Component
from ludic.html import b, li
from ludic.types import JavaScript, NoChildren, Safe
from ludic.web import Endpoint, LudicApp
from ludic.web.parsers import BaseParser
from ludic.web.responses import (
    LudicResponse,
    extract_from_request,
    extract_response_status_headers,
    prepare_response,
)


class DummyElement(BaseElement):
    def to_html(self) -> str:
        return "<p>Hello World</p>"


class DummyParser(BaseParser[Any]):
    def __init__(self, form: FormData) -> None:
        self.form = form

    def parse(self) -> Any:
        return self.form

    validate = parse


class DummyRequest(Request):
    scope: dict[str, Any] = {"method": "POST"}
    path_params: dict[str, str] = {}
    query_params: QueryParams = QueryParams({"foo": "bar"})
    headers: Headers = Headers({"x": "y"})

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        pass

    def form(self, *args: Any, **kwargs: Any) -> AwaitableOrContextManager[FormData]:
        class DummyForm(FormData):
            async def __aenter__(self) -> Any:
                return self

            async def __aexit__(self, *a: Any) -> None:
                pass

            def __await__(self) -> Generator[None, None, FormData]:
                yield None
                return self

        return AwaitableOrContextManagerWrapper(DummyForm())


class DummyWebSocket(WebSocket):
    path_params: dict[str, str] = {}
    query_params: QueryParams = QueryParams({"foo": "bar"})
    headers: Headers = Headers({"x": "y"})

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        pass


def plain_handler() -> str:
    return "Hello"


def tuple_handler() -> tuple[str, int]:
    return "Hello", 201


def triple_handler() -> tuple[str, int, dict[str, str]]:
    return "Hello", 202, {"x-header": "yes"}


def invalid_tuple() -> tuple[str, int, dict[str, str], str]:
    return "Invalid", 201, {"x": "a"}, "extra"


def test_extract_response_status_headers_two_elements() -> None:
    body, code, headers = extract_response_status_headers(("hello", 404))
    assert isinstance(body, str)
    assert body == "hello"
    assert code == 404
    assert headers is None


def test_extract_response_status_headers_three_elements() -> None:
    _, _, headers = extract_response_status_headers(("hello", 200, {"x": "1"}))
    assert headers is not None and headers["x"] == "1"


def test_extract_response_status_headers_invalid_tuple() -> None:
    with pytest.raises(ValueError):
        extract_response_status_headers(("x", 1, {}, "extra"))


def test_ludic_response_render() -> None:
    response = LudicResponse(DummyElement())
    assert b"<p>Hello World</p>" in response.body


async def plain_view(request: Request) -> Response:
    return await prepare_response(lambda: "Hello plain", request)


async def tuple_view(request: Request) -> Response:
    return await prepare_response(lambda: ("Hi", 203), request)


async def element_view(request: Request) -> Response:
    return await prepare_response(lambda: DummyElement(), request)


app = Starlette(
    routes=[
        Route("/plain", plain_view),
        Route("/tuple", tuple_view),
        Route("/element", element_view),
    ]
)

client = TestClient(app)


def test_prepare_response_plaintext() -> None:
    response = client.get("/plain")
    assert response.status_code == 200
    assert response.text == "Hello plain"


def test_prepare_response_tuple() -> None:
    response = client.get("/tuple")
    assert response.status_code == 203
    assert response.text == "Hi"


def test_prepare_response_ludic_element() -> None:
    response = client.get("/element")
    assert response.status_code == 200
    assert "<p>Hello World</p>" in response.text


def test_extract_response_status_headers_invalid_length() -> None:
    with pytest.raises(ValueError):
        extract_response_status_headers(("a",))
    with pytest.raises(ValueError):
        extract_response_status_headers(("a", 1, {}, "extra"))


def test_prepare_response_invalid_type() -> None:
    async def handler() -> Any:
        return object()

    async def route_handler(req: Request) -> Response:
        return await prepare_response(handler, req)

    app = Starlette(routes=[Route("/invalid", route_handler)])
    client = TestClient(app)
    with pytest.raises(ValueError):
        client.get("/invalid")


def test_prepare_response_none() -> None:
    async def handler() -> None:
        return None

    async def route_handler(req: Request) -> Response:
        return await prepare_response(handler, req)

    app = Starlette(routes=[Route("/none", route_handler)])
    client = TestClient(app)
    resp = client.get("/none")
    assert resp.status_code == 204


def test_extract_from_request_issubclass_typeerror() -> None:
    def handler(x: int) -> int:
        return x

    param = list(inspect.signature(handler).parameters.values())[0]
    param = param.replace(annotation=123)
    result = asyncio.run(extract_from_request(lambda x: x, DummyRequest()))

    assert isinstance(result, dict)


def test_extract_from_request_invalid_union() -> None:
    def handler(x: Request | bytes) -> Any:
        return x

    with pytest.raises(TypeError):
        asyncio.run(extract_from_request(handler, DummyRequest()))


def test_extract_from_request_empty_annotation() -> None:
    def handler(x: Any) -> Any:
        return x

    result = asyncio.run(extract_from_request(handler, DummyRequest()))
    assert isinstance(result, dict)


def test_extract_from_request_unknown_type() -> None:
    class Unknown:
        pass

    def handler(x: Unknown) -> Unknown:
        return x

    result = asyncio.run(extract_from_request(handler, DummyRequest()))
    assert isinstance(result, dict)


def test_extract_from_request_all_types() -> None:
    def handler(
        ws: WebSocket,
        parser: DummyParser,
        form: FormData,
        req: Request,
        qp: QueryParams,
        hdr: Headers,
    ) -> None:
        return None

    request = DummyRequest()
    request.__class__.__name__ = "WebSocket"
    result = asyncio.run(extract_from_request(handler, request))
    assert set(result.keys()) == {"parser", "form", "req", "qp", "hdr"}

    websocket_request = DummyWebSocket()
    websocket_result = asyncio.run(extract_from_request(handler, websocket_request))
    assert set(websocket_result.keys()) == {"ws"}


def test_prepare_response_handler_exception() -> None:
    def handler() -> None:
        raise RuntimeError("fail")

    async def route_handler(req: Request) -> Response:
        return await prepare_response(handler, req)

    app = Starlette(routes=[Route("/fail", route_handler)])
    client = TestClient(app)

    with pytest.raises(RuntimeError):
        client.get("/fail")


@pytest.mark.parametrize(
    "response",
    [
        (404, DummyElement()),
        (DummyElement(), DummyElement()),
        (DummyElement(), {"x": "a"}, 404),
        (DummyElement(), "404"),
        (DummyElement(), 404, DummyElement()),
        (DummyElement(),),
        (),
    ],
)
def test_wrong_tuple_says_the_right_order(response: Any) -> None:
    with pytest.raises(ValueError) as info:
        extract_response_status_headers(response)
    types = ", ".join(type(item).__name__ for item in response)
    assert str(info.value) == (
        f"Invalid response tuple: ({types}). Return (element, status), "
        "(element, headers) or (element, status, headers) in this order, "
        "and Blank(...) for several elements."
    )


def test_right_tuples() -> None:
    headers = Headers({"x": "a"})
    for response, status, has_headers in (
        (("a", HTTPStatus.CREATED), 201, False),
        (("a", None), None, False),
        (("a", headers), None, True),
        (("a", 201, headers), 201, True),
        (("a", None, {"x": "a"}), None, True),
        (("a", 201, None), 201, False),
    ):
        body, code, result = extract_response_status_headers(response)
        assert body == "a"  # type: ignore[comparison-overlap]
        assert code == status
        assert bool(result) == has_headers


class RequestMethod(Component[NoChildren, NoAttrs]):
    @override
    def render(self) -> li:
        return li(self.context["request"].method)


def numbers() -> Iterator[li]:
    yield li(1)
    yield li(2)


class Rows(Endpoint[NoAttrs]):
    @classmethod
    def get(cls) -> list[li]:
        return [li("a"), li("b")]

    @override
    def render(self) -> li:
        return li()


@pytest.mark.parametrize(
    ("result", "status", "text"),
    [
        (lambda: t"{b('x')} {'<'}", 200, "<b>x</b> &lt;"),
        (lambda: (t"{b('x')}", 422), 422, "<b>x</b>"),
        (lambda: [li("a"), "<", None, t"{b('x')}"], 200, "<li>a</li>&lt;<b>x</b>"),
        (
            lambda: [[li("a")], (li(i) for i in "bc")],
            200,
            "<li>a</li><li>b</li><li>c</li>",
        ),
        (lambda: ([li("a")], 201), 201, "<li>a</li>"),
        (lambda: Safe("<b>x</b>"), 200, "<b>x</b>"),
        (lambda: (Safe("<b>x</b>"), 404), 404, "<b>x</b>"),
        (lambda: li("<").to_html(), 200, "<li>&lt;</li>"),
        (lambda: str(li("<")), 200, "<li>&lt;</li>"),
        (lambda: (li("<").to_html(), 404), 404, "<li>&lt;</li>"),
        (lambda: [Safe("<b>x</b>"), "<"], 200, "<b>x</b>&lt;"),
        (lambda: (numbers(), 201, {"X-A": "b"}), 201, "<li>1</li><li>2</li>"),
        (lambda: (li(i) for i in "ab"), 200, "<li>a</li><li>b</li>"),
        (lambda: [RequestMethod()], 200, "<li>GET</li>"),
        (list, 200, ""),
        (lambda: iter(()), 200, ""),
        (lambda: [None], 200, ""),
        (numbers, 200, "<li>1</li><li>2</li>"),
        (Rows, 200, "<li>a</li><li>b</li>"),
    ],
)
def test_lists_and_tstrings(result: Any, status: int, text: str) -> None:
    app = LudicApp()
    if result is Rows:
        app.add_route("/", Rows)
    else:

        def sync_handler() -> Any:
            return result()

        async def async_handler() -> Any:
            return result()

        app.get("/")(sync_handler)
        app.get("/async")(async_handler)
        assert TestClient(app).get("/async").text == text
    response = TestClient(app).get("/")
    assert (response.status_code, response.text) == (status, text)
    assert response.headers["content-type"] == "text/html; charset=utf-8"


@pytest.mark.parametrize("result", [{"a": 1}, b"x", ["a"], [{"a": 1}], count()])
def test_other_types_say_what_to_return(result: Any) -> None:
    app = LudicApp()
    app.get("/")(lambda: result)
    with pytest.raises(ValueError, match=r"Return an element.* JSONResponse"):
        TestClient(app).get("/")


def test_exception_handler_with_a_list() -> None:
    app = LudicApp()

    @app.exception_handler(404)
    def not_found() -> list[li]:
        return [li("a"), li("b")]

    response = TestClient(app).get("/")
    assert (response.status_code, response.text) == (404, "<li>a</li><li>b</li>")


@pytest.mark.parametrize(
    ("status", "sent"),
    [
        (404, 404),
        (HTTPStatus.CONFLICT, 409),
        *((x, 500) for x in (None, "404", "N/A", 0, 99, 600, -1, 404.0, True)),
    ],
)
def test_status_of_an_exception(status: Any, sent: int) -> None:
    class ServiceError(Exception):
        status_code = status

    app = LudicApp()

    @app.get("/")
    def home() -> li:
        raise ServiceError

    @app.exception_handler(ServiceError)
    def show(error: ServiceError) -> li:
        return li("The service is not there.")

    response = TestClient(app).get("/")
    assert response.status_code == sent
    assert response.text == "<li>The service is not there.</li>"


def test_content_of_ludic_response() -> None:
    assert LudicResponse(t"{b('x')} {'<'}").body == b"<b>x</b> &lt;"
    assert LudicResponse("<b>").body == b"&lt;b&gt;"
    assert LudicResponse(Safe("<b>")).body == b"<b>"
    assert LudicResponse(li("<").to_html()).body == b"<li>&lt;</li>"
    assert LudicResponse(li("a").to_html() + "<").body == b"&lt;li&gt;a&lt;/li&gt;&lt;"
    assert LudicResponse(5).body == b"5"
    assert LudicResponse(b"<b>").body == b"<b>"
    assert LudicResponse(memoryview(b"<b>")).body == b"<b>"
    assert LudicResponse([li("a"), None, li("b")]).body == b"<li>a</li><li>b</li>"
    assert LudicResponse(None).body == LudicResponse("").body == b""


@pytest.mark.parametrize(
    ("result", "status"),
    [
        (None, 204),
        ((None, 404), 404),
        ((None, 200), 200),
        ((None, {"X-A": "b"}), 204),
        ((None, 404, {"X-A": "b"}), 404),
    ],
)
def test_status_of_none(result: Any, status: int) -> None:
    app = LudicApp()
    app.get("/")(lambda: result)
    response = TestClient(app).get("/")
    assert (response.status_code, response.text) == (status, "")
    assert response.headers.get("X-A") == ("b" if "X-A" in str(result) else None)


@pytest.mark.parametrize(
    ("result", "method", "is_htmx", "status"),
    [
        (None, "DELETE", True, 200),
        ((None, {"HX-Trigger": "deleted"}), "DELETE", True, 200),
        ((None, 204), "DELETE", True, 204),
        ((None, 404), "DELETE", True, 404),
        (None, "DELETE", False, 204),
        (None, "POST", True, 204),
        (None, "GET", True, 204),
    ],
)
def test_none_for_htmx(result: Any, method: str, is_htmx: bool, status: int) -> None:
    app = LudicApp()
    app.add_route("/", lambda: result, methods=[method])
    headers = {"HX-Request": "true"} if is_htmx else {}
    response = TestClient(app).request(method, "/", headers=headers)
    assert (response.status_code, response.text) == (status, "")
    has_trigger = "HX-Trigger" in str(result)
    assert response.headers.get("HX-Trigger") == ("deleted" if has_trigger else None)


def test_texts_that_are_not_html() -> None:
    for text in ("<b>x</b>", li("x").to_html() + "<b>", JavaScript("alert('x')")):
        app = LudicApp()
        app.add_route("/", lambda text=text: text)
        response = TestClient(app).get("/")
        assert response.headers["content-type"] == "text/plain; charset=utf-8"
        assert response.text == text


@pytest.mark.parametrize(
    ("content_type", "template", "text"),
    [
        (
            "text/javascript",
            t"f('{"');g('"}')",
            "f('\\u0027\\u0029\\u003bg\\u0028\\u0027')",
        ),
        ("Text/JavaScript; charset=utf-8", t"f({'a'})", 'f("a")'),
        ("application/json", t"{ {'a': True} }", '{"a": true}'),
        ("text/css", t"a {{ color: {'red}b{'} }}", "a { color: red\\7d b\\7b  }"),
        ("text/plain", t"{'<'}", "&lt;"),
    ],
)
def test_templates_with_a_content_type(
    content_type: str, template: Template, text: str
) -> None:
    headers = {"Content-Type": content_type}
    app = LudicApp()
    app.add_route("/template", lambda: (template, headers))
    app.add_route("/list", lambda: ([template], 201, headers))
    app.add_route("/headers", lambda: LudicResponse(template, headers=headers))
    app.add_route("/type", lambda: LudicResponse(template, media_type=content_type))
    with TestClient(app) as client:
        for path in ("/template", "/list", "/headers", "/type"):
            assert client.get(path).text == text


NOSNIFF = "x-content-type-options"


@pytest.mark.parametrize(
    ("result", "is_expected"),
    [
        (lambda: t"{'a'}", True),
        (lambda: (t"{'a'}", 404), True),
        (lambda: [li("a"), t"{'a'}"], True),
        (lambda: [li("a"), (t"{x}" for x in "ab")], True),
        (lambda: (t"{'a'}", {"Content-Type": "text/plain"}), True),
        (lambda: (t"{'a'}", {"Content-Type": "image/svg+xml"}), True),
        (lambda: LudicResponse(t"{'a'}"), True),
        (lambda: LudicResponse(t"{x}" for x in "ab"), True),
        (lambda: (t"{'a'}", {"Content-Type": "text/javascript"}), False),
        (lambda: (t"{'a'}", {"Content-Type": "application/json"}), False),
        (lambda: LudicResponse(t"{'a'}", media_type="text/css"), False),
        (lambda: li("a"), False),
        (lambda: li(t"{'a'}"), False),
        (lambda: Blank(t"{'a'}"), False),
        (lambda: [li("a"), "a"], False),
        (lambda: Safe("a"), False),
        (lambda: li("a").to_html(), False),
        (lambda: "a", False),
        (lambda: LudicResponse("a"), False),
    ],
)
def test_browsers_do_not_run_a_template_without_its_type(
    result: Any, is_expected: bool
) -> None:
    app = LudicApp()
    app.add_route("/", result)
    headers = TestClient(app).get("/").headers
    assert headers.get_list(NOSNIFF) == (["nosniff"] if is_expected else [])


def test_own_header_wins_over_nosniff() -> None:
    app = LudicApp()
    own = {"X-Content-Type-Options": "own"}
    app.add_route("/tuple", lambda: (t"{'a'}", own))
    app.add_route("/response", lambda: LudicResponse(t"{'a'}", headers=own))
    for path in ("/tuple", "/response"):
        assert TestClient(app).get(path).headers.get_list(NOSNIFF) == ["own"]
