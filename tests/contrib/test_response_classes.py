"""Response classes that iterate over their content get the HTML of an element."""

import os
import sys
from collections.abc import Callable
from types import ModuleType
from typing import Any

import pytest
from django.http import HttpRequest, HttpResponse, StreamingHttpResponse
from fastapi import FastAPI
from fastapi.responses import StreamingResponse as FastAPIStreamingResponse
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response, StreamingResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from ludic.attrs import GlobalAttrs
from ludic.base import RESPONSE_MODULES, BaseElement
from ludic.components import Blank, Component
from ludic.contrib.django import LudicResponse as DjangoLudicResponse
from ludic.contrib.fastapi import LudicRoute
from ludic.html import b, div, p, ul
from ludic.types import AnyChildren
from ludic.web import LudicApp
from ludic.web.responses import LudicResponse

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.contrib")

# These frameworks are not dependencies of the tests, so the following modules are only
# stand-ins. They have the name of the original module and iterate over the content in
# the same way, everything else is left out. ``send`` returns the whole body.
WERKZEUG = """
def _iter_encoded(iterable):
    for item in iterable:
        yield item.encode() if isinstance(item, str) else item


class Response:  # Also the parent of the one in Flask
    def __init__(self, response):
        self.response = response

    def iter_encoded(self):
        return _iter_encoded(self.response)

    def make_sequence(self):
        self.response = list(self.iter_encoded())

    def get_data(self):
        self.make_sequence()
        return b"".join(self.iter_encoded())


def send(content):
    return Response(content).get_data()
"""

FLASK = """
def stream_with_context(generator_or_function):
    gen = iter(generator_or_function)

    def generator():
        yield None
        yield from gen

    wrapped_g = generator()
    next(wrapped_g)
    return wrapped_g


def send(content):
    return b"".join(item.encode() for item in stream_with_context(content))
"""

QUART = """
class IterableBody:  # The original is asynchronous
    def __init__(self, iterable):
        self.iter = iter(iterable)


class Response:
    def __init__(self, response):
        self.response = IterableBody(response)

    def get_data(self):
        return b"".join(item.encode() for item in self.response.iter)


def send(content):
    return Response(content).get_data()
"""

BOTTLE = """
import itertools


def _cast(out):
    if not out:
        return []
    iout = iter(out)
    first = next(iout)
    while not first:
        first = next(iout)
    if not isinstance(first, str):
        raise TypeError(f"Unsupported response type: {type(first)}")
    return map(lambda x: x.encode(), itertools.chain([first], iout))


def send(content):
    return b"".join(_cast(content))
"""

# It sends every item as a part of one message, so the text of a child would be HTML.
# The original is asynchronous.
WEBSOCKETS = """
from collections.abc import Iterable


def _encode(data):
    if not isinstance(data, str):
        raise TypeError("data must be str or bytes-like")
    return data.encode()


def send(message):
    if isinstance(message, str):
        return _encode(message)
    if not isinstance(message, Iterable):
        raise TypeError("data must be str, bytes-like, or iterable")
    chunks = iter(message)
    return b"".join([_encode(next(chunks)), *map(_encode, chunks)])
"""


class Greeting(Component[AnyChildren, GlobalAttrs]):
    def render(self) -> div:
        return div(b("Hi "), *self.children, **self.attrs)


def get(app: Any) -> bytes:
    """Get the whole body that a client receives from the application."""
    return bytes(TestClient(app).get("/").content)


def get_starlette(response: Response) -> bytes:
    return get(Starlette(routes=[Route("/", lambda request: response)]))


def send_django(element: Any) -> bytes:
    return bytes(HttpResponse(element).content)


def send_django_content(element: Any) -> bytes:
    response = HttpResponse("before")
    response.content = element
    return bytes(response.content)


def send_django_streaming(element: Any) -> bytes:
    return b"".join(StreamingHttpResponse(element))


def send_django_ludic(element: BaseElement) -> bytes:
    return bytes(DjangoLudicResponse(element).content)


def send_starlette_streaming(element: BaseElement) -> bytes:
    return get_starlette(StreamingResponse(element))


def send_starlette_ludic(element: BaseElement) -> bytes:
    return get_starlette(LudicResponse(element))


def send_fastapi_streaming(element: BaseElement) -> bytes:
    app = FastAPI()

    @app.get("/")
    def index() -> FastAPIStreamingResponse:
        return FastAPIStreamingResponse(element)

    return get(app)


def send_fastapi_ludic(element: BaseElement) -> bytes:
    app = FastAPI()
    app.router.route_class = LudicRoute

    @app.get("/")
    def index() -> BaseElement:
        return element

    return get(app)


def send_ludic_app(element: BaseElement) -> bytes:
    app = LudicApp()

    @app.get("/")
    def index() -> BaseElement:
        return element

    return get(app)


def send_stand_in(name: str, code: str, element: BaseElement) -> bytes:
    module = ModuleType(name)
    exec(code, module.__dict__)  # noqa: S102
    return bytes(module.send(element))


def send_werkzeug(element: BaseElement) -> bytes:
    return send_stand_in("werkzeug.wrappers.response", WERKZEUG, element)


def send_flask_stream_with_context(element: BaseElement) -> bytes:
    return send_stand_in("flask.helpers", FLASK, element)


def send_quart(element: BaseElement) -> bytes:
    return send_stand_in("quart.wrappers.response", QUART, element)


def send_bottle(element: BaseElement) -> bytes:
    return send_stand_in("bottle", BOTTLE, element)


def send_websockets(element: BaseElement) -> bytes:
    [content] = {
        send_stand_in(f"websockets.{name}", WEBSOCKETS, element)
        for name in ("asyncio.connection", "sync.connection", "legacy.protocol")
    }
    return content


@pytest.mark.parametrize(
    "send",
    [
        send_django,
        send_django_content,
        send_django_streaming,
        send_django_ludic,
        send_starlette_streaming,
        send_starlette_ludic,
        send_fastapi_streaming,
        send_fastapi_ludic,
        send_ludic_app,
        send_werkzeug,
        send_flask_stream_with_context,
        send_quart,
        send_bottle,
        send_websockets,
    ],
)
@pytest.mark.parametrize(
    ("create", "expected"),
    [
        (lambda: p("1 < 2 > 0 & č"), "<p>1 &lt; 2 &gt; 0 &amp; č</p>"),
        (lambda: p("a", id="x"), '<p id="x">a</p>'),
        (lambda: p(), "<p></p>"),
        (
            lambda: Greeting("A & B", id="x"),
            '<div id="x"><b>Hi </b>A &amp; B</div>',
        ),
        (
            lambda: div(p("a < b", b("c > d")), Greeting("e")),
            "<div><p>a &lt; b<b>c &gt; d</b></p><div><b>Hi </b>e</div></div>",
        ),
        (
            lambda: p(f"1 < 2 & 3 {b('4 > 3')}"),
            "<p>1 &lt; 2 &amp; 3 <b>4 &gt; 3</b></p>",
        ),
        (lambda: p("a < b", 1, " & ", 2.5), "<p>a &lt; b1 &amp; 2.5</p>"),
        (lambda: Blank("a & b", p("c")), "a &amp; b<p>c</p>"),
    ],
    ids=[
        "text",
        "attribute",
        "empty",
        "component",
        "nested",
        "f-string",
        "several children",
        "blank",
    ],
)
def test_response_has_the_whole_element(
    send: Callable[[BaseElement], bytes],
    create: Callable[[], BaseElement],
    expected: str,
) -> None:
    element = create()
    if send is send_bottle and not element:
        expected = ""  # Bottle sends an empty page for everything that is false
    assert send(element).decode() == expected


def test_websockets_would_send_the_children_without_the_fix(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The text of a visitor would be HTML if the modules were not known."""
    element = p("<script>alert(1)</script>")
    escaped = b"<p>&lt;script&gt;alert(1)&lt;/script&gt;</p>"
    assert send_websockets(element) == escaped

    modules = {name for name in RESPONSE_MODULES if not name.startswith("websockets.")}
    monkeypatch.setattr("ludic.base.RESPONSE_MODULES", modules)
    assert len(RESPONSE_MODULES) - len(modules) == 3
    assert send_websockets(element) == b"<script>alert(1)</script>"


def test_websockets_get_no_marks_of_fstrings() -> None:
    """The f-string in ``render`` runs only when the library asks for the HTML."""

    class Message(Component[AnyChildren, GlobalAttrs]):
        def render(self) -> p:
            return p(f"{b('Jane')}: {Blank(*self.children)}")

    element = Message(f"1 < 2 {b('3 > 2')}")
    expected = "<p><b>Jane</b>: 1 &lt; 2 <b>3 &gt; 2</b></p>"
    assert send_websockets(element).decode() == expected


def read_children(element: Any) -> str:
    """Read the children in every way that calls ``__iter__`` or ``__len__``."""
    unpacked = [*element]
    looped = []
    for child in element:
        looped.append(child)
    first, *rest = element
    assert unpacked == looped == list(element) == [first, *rest] == ["a < b", b("c")]
    assert len(element) == 2
    return ul(*element).to_html()


def test_views_can_iterate_over_children() -> None:
    element, expected = p("a < b", b("c")), "<ul>a &lt; b<b>c</b></ul>"
    assert read_children(element) == expected

    def django_view(request: HttpRequest) -> HttpResponse:
        return HttpResponse(read_children(element))

    assert django_view(HttpRequest()).content.decode() == expected

    class ChildrenResponse(HttpResponse):
        def __init__(self, content: BaseElement) -> None:
            super().__init__(read_children(content))

    assert ChildrenResponse(element).content.decode() == expected

    def starlette_view(request: Request) -> PlainTextResponse:
        return PlainTextResponse(read_children(element))

    starlette = Starlette(routes=[Route("/", starlette_view)])
    assert TestClient(starlette).get("/").text == expected

    fastapi = FastAPI()

    @fastapi.get("/")
    def fastapi_view() -> str:
        return read_children(element)

    assert TestClient(fastapi).get("/").json() == expected


def test_iterating_works_when_the_caller_is_not_known(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    element = p("a", b("c"))

    with monkeypatch.context() as patch:
        patch.setattr(sys, "_getframemodulename", lambda depth: None)
        assert [*element] == ["a", b("c")]
        patch.delattr(sys, "_getframemodulename")
        assert [*element] == ["a", b("c")]
