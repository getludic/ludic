"""The warning about styles in every page, and the compressed files with the styles."""

import gzip
import re
import warnings
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi import APIRouter, FastAPI
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.requests import Request
from starlette.responses import HTMLResponse
from starlette.routing import Mount, Route
from starlette.testclient import TestClient

from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.checks import UnlinkedStylesWarning, check_attributes
from ludic.contrib.fastapi import LudicRoute, add_ludic
from ludic.html import div
from ludic.styles import format_styles, from_loaded
from ludic.styles.themes import DarkTheme
from ludic.web import LinkedStyles, LudicApp, LudicResponse

pytestmark = pytest.mark.usefixtures("new_process")


@pytest.fixture(autouse=True)
def turn_checks_off() -> Iterator[None]:
    """Applications with ``debug`` turn them on for the whole program."""
    yield
    check_attributes(False)


LINE = "app.add_middleware(LinkedStyles)"


def page(**attrs: Any) -> HtmlPage:
    return HtmlPage(Head(**attrs), Body("Hi"), lang="en")


def index(request: Request) -> LudicResponse:
    return LudicResponse(page())


def inline(request: Request) -> LudicResponse:
    return LudicResponse(page(styles_url=""))


def without(request: Request) -> LudicResponse:
    return LudicResponse(page(load_styles=False))


def by_hand(request: Request) -> LudicResponse:
    return LudicResponse(div(page().to_html()))


def html(request: Request) -> HTMLResponse:
    return HTMLResponse(page().to_html())


def fails(request: Request) -> LudicResponse:
    raise RuntimeError


def failed(request: Request, exc: Exception) -> LudicResponse:
    return LudicResponse(page(), 500)


ROUTES = [
    Route(f"/{function.__name__}", function)
    for function in (index, inline, without, by_hand, html, fails)
]


def starlette(*middleware: Any, debug: bool = True, **kwargs: Any) -> Starlette:
    classes = [Middleware(cls) for cls in middleware]
    return Starlette(debug, routes=[*ROUTES], middleware=classes, **kwargs)


def get_warnings(app: Any, *paths: str, **headers: str) -> list[str]:
    with warnings.catch_warnings(record=True) as found:
        warnings.simplefilter("always")
        with TestClient(app, raise_server_exceptions=False) as client:
            for path in paths:
                client.get(
                    path, headers={k.replace("_", "-"): headers[k] for k in headers}
                )
    return [str(x.message) for x in found if x.category is UnlinkedStylesWarning]


def test_starlette_warns_once_for_each_application() -> None:
    first, second = starlette(), starlette()
    [message] = get_warnings(first, "/index", "/index")
    size = len(format_styles(from_loaded()).encode())
    assert f"contains {size / 1000:.0f} kB of styles" in message
    assert LINE in message
    assert "Middleware(LinkedStyles)" in message
    assert "mounted" not in message
    assert not get_warnings(first, "/index")
    assert get_warnings(second, "/index") == [message]


def test_the_line_removes_the_warning() -> None:
    app = starlette()
    app.add_middleware(LinkedStyles)
    assert not get_warnings(app, "/index")
    assert not get_warnings(starlette(LinkedStyles), "/index")
    app = FastAPI(debug=True)
    add_ludic(app)
    app.get("/")(page)
    assert not get_warnings(app, "/")


@pytest.mark.parametrize("path", ["/inline", "/without", "/by_hand", "/html"])
def test_pages_without_a_warning(path: str) -> None:
    app = starlette()
    assert not get_warnings(app, path)
    assert get_warnings(app, "/index")  # It was not counted


def test_no_warning_for_htmx() -> None:
    app = starlette()
    assert not get_warnings(app, "/index", hx_request="true")
    assert get_warnings(app, "/index")


def test_no_warning_for_a_response_that_is_not_sent() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        index(Request({"type": "http"}))


def test_warning_needs_debug_or_the_checks() -> None:
    app = starlette(debug=False)
    assert not get_warnings(app, "/index")
    check_attributes(True)
    assert get_warnings(app, "/index")


def test_debug_turns_no_other_checks_on() -> None:
    def unknown(request: Request) -> LudicResponse:
        return LudicResponse(div("x", clas="y"))  # type: ignore[call-arg]

    app = Starlette(True, routes=[Route("/", unknown)])
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        with TestClient(app) as client:
            assert client.get("/").status_code == 200


def test_choice_of_an_application() -> None:
    app = LudicApp(debug=False, routes=[*ROUTES], link_styles=False)
    app.debug = True
    assert not get_warnings(app, "/index")
    assert not get_warnings(Starlette(True, routes=[Mount("/a", app)]), "/a/index")


@pytest.mark.parametrize("kind", ["ludic", "fastapi", "starlette"])
def test_mounted_application_needs_the_line_outside(kind: str) -> None:
    """An application that links alone cannot do it inside of another one."""

    def create() -> Any:
        app: Any
        if kind == "ludic":
            app = LudicApp(routes=[*ROUTES])
        elif kind == "fastapi":
            app = FastAPI(routes=[*ROUTES])
            add_ludic(app)
        else:
            app = starlette(LinkedStyles, debug=False)
        app.debug = True
        return app

    assert not get_warnings(create(), "/index", "/fails")
    outer = Starlette(routes=[Mount("/a", create())])
    [message] = get_warnings(outer, "/a/index")
    assert "in which this one is mounted: " + LINE in message
    outer = Starlette(routes=[Mount("/a", create())])
    outer.add_middleware(LinkedStyles)
    assert not get_warnings(outer, "/a/index")


def test_plain_application_in_another_one() -> None:
    outer = Starlette(routes=[Mount("/a", starlette())])
    [message] = get_warnings(outer, "/a/index")
    assert "mounted in another one, add it to that one" in message


@pytest.mark.parametrize("cls", [LinkedStyles, type("Own", (LinkedStyles,), {})])
def test_page_of_an_error_outside_of_the_middleware(cls: Any) -> None:
    handlers: Any = {Exception: failed}
    app = starlette(cls, debug=False, exception_handlers=handlers)
    check_attributes(True)
    assert not get_warnings(app, "/fails")
    app = FastAPI(routes=[*ROUTES], exception_handlers=handlers)
    add_ludic(app)
    assert not get_warnings(app, "/fails")


def test_fastapi_without_its_line() -> None:
    app = FastAPI(debug=True)
    router = APIRouter(route_class=LudicRoute)

    @router.get("/")
    def home() -> HtmlPage:
        return page()

    app.include_router(router)
    with warnings.catch_warnings(record=True) as found:
        warnings.simplefilter("always")
        with TestClient(app) as client:
            client.get("/")
    [warning] = [x for x in found if x.category is UnlinkedStylesWarning]
    assert "add_ludic(app)" in str(warning.message)
    assert "LinkedStyles" not in str(warning.message)
    # The function, and not a file of FastAPI
    assert warning.filename == __file__
    assert warning.lineno == home.__code__.co_firstlineno


# The compressed files


def zipped(app: Any) -> Any:
    app.add_middleware(GZipMiddleware)
    return app


def zipped_inside() -> Any:
    app = starlette(GZipMiddleware)
    app.add_middleware(LinkedStyles)
    return app


APPS: dict[str, Callable[[], Any]] = {
    "alone": lambda: starlette(LinkedStyles),
    "gzip first": lambda: zipped(starlette(LinkedStyles)),
    "gzip last": zipped_inside,
    "ludic": lambda: LudicApp(routes=[*ROUTES]),
    "ludic gzip": lambda: zipped(LudicApp(routes=[*ROUTES])),
}


@pytest.fixture(params=APPS)
def client(request: pytest.FixtureRequest) -> Iterator[TestClient]:
    app = APPS[request.param]()

    def dark(request: Request) -> LudicResponse:
        return LudicResponse(page(dark_theme=DarkTheme()))

    app.add_route("/dark", dark)
    with TestClient(app) as client:
        yield client


def read(client: TestClient, url: str, accept: str) -> tuple[bytes, Any]:
    """Get the body as it was sent."""
    with client.stream("GET", url, headers={"accept-encoding": accept}) as response:
        assert response.status_code == 200
        return b"".join(response.iter_raw()), response.headers


def test_files_are_compressed_once(client: TestClient) -> None:
    text = client.get("/dark").text
    urls = re.findall(r'(?:href|src)="(/_ludic/[^"]*)"', text)
    assert [x.rpartition(".")[2] for x in urls] == ["css", "css", "js"]
    for url in (*urls, "/_ludic/styles/light-0123456789abcdef.css"):
        plain, headers = read(client, url, "identity")
        assert "content-encoding" not in headers
        # Starlette adds it to a plain file again
        assert set(headers["vary"].lower().split(", ")) == {"accept-encoding"}
        assert int(headers["content-length"]) == len(plain)
        body, headers = read(client, url, "br, gzip")
        assert headers["content-encoding"] == "gzip"
        assert headers["vary"].lower() == "accept-encoding"
        assert int(headers["content-length"]) == len(body) < len(plain)
        assert gzip.decompress(body) == plain

        accept = {"accept-encoding": "gzip"}
        head = client.head(url, headers=accept)
        assert head.headers == headers
        assert not head.content


def test_work_is_done_once(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []
    compress = gzip.compress

    def count(data: bytes, **kwargs: Any) -> bytes:
        calls.append(len(data))
        return compress(data, **kwargs)

    monkeypatch.setattr(gzip, "compress", count)
    with TestClient(starlette(LinkedStyles)) as client:
        [url] = re.findall(r'href="(/_ludic/[^"]*)"', client.get("/index").text)
        bodies = {read(client, url, "gzip")[0] for _ in range(3)}
    assert len(calls) == len(bodies) == 1


@pytest.mark.parametrize(
    ("accept", "expected"),
    [
        ("gzip", True),
        ("deflate, GZip;q=0.5, br", True),
        ("gzip ; q=1.0", True),
        ("gzip;q=0", False),
        ("gzip; q=0.000", False),
        ("br, x-gzipped", False),
        ("*", False),
        ("", False),
    ],
)
def test_accepted_encodings(accept: str, expected: bool) -> None:
    with TestClient(starlette(LinkedStyles)) as client:
        [url] = re.findall(r'href="(/_ludic/[^"]*)"', client.get("/index").text)
        _, headers = read(client, url, accept)
    assert ("content-encoding" in headers) is expected
