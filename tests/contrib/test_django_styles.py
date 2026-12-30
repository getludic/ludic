"""With ``LinkedStyles``, pages link to the styles, with WSGI and with ASGI."""

import asyncio
import os
import re
import subprocess
import sys
import threading
import warnings
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.contrib")

import django
from django.core.handlers.asgi import ASGIHandler
from django.core.handlers.wsgi import WSGIHandler
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.test import override_settings
from django.urls import set_script_prefix

from ludic.checks import UnlinkedStylesWarning
from ludic.contrib.django import LinkedStyles, responses
from ludic.styles import format_styles, from_loaded

from .urls import index

django.setup()

pytestmark = pytest.mark.usefixtures("new_process")

LUDIC = "ludic.contrib.django.LinkedStyles"
COMMON = "django.middleware.common.CommonMiddleware"
CONDITIONAL = "django.middleware.http.ConditionalGetMiddleware"
GZIP = "django.middleware.gzip.GZipMiddleware"
LOGIN = "django.contrib.auth.middleware.LoginRequiredMiddleware"
IMMUTABLE = "private, max-age=31536000, immutable"

type Get = Callable[..., httpx.Response]


class Visitor:
    """Sets a visitor that is not logged in."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: Any) -> HttpResponse:
        request.user = SimpleNamespace(is_authenticated=False)
        return self.get_response(request)


class OldLogin(Visitor):
    """A login from the time before Django 5.1, which stops every request."""

    def __call__(self, request: HttpRequest) -> HttpResponse:
        return HttpResponseRedirect("/login")


class Page(Visitor):
    """Sends a page instead of all others, for example during the maintenance."""

    def __call__(self, request: HttpRequest) -> HttpResponse:
        return index(request)


PAGE = f"{__name__}.Page"
VISITOR = f"{__name__}.Visitor"
OLD_LOGIN = f"{__name__}.OldLogin"


@pytest.fixture(autouse=True)
def restore_script_prefix() -> Iterator[None]:
    yield
    set_script_prefix("/")


@pytest.fixture(params=["wsgi", "asgi"])
def get(request: pytest.FixtureRequest) -> Get:
    """Send a request to an application with these classes in the middleware."""

    def send(
        path: str, *middleware: str, method: str = "get", **options: Any
    ) -> httpx.Response:
        url = f"http://test{path}"
        with override_settings(MIDDLEWARE=middleware or (LUDIC,)):
            if request.param == "wsgi":
                wsgi = httpx.WSGITransport(WSGIHandler())
                with httpx.Client(transport=wsgi) as client:
                    return client.request(method, url, **options)

            async def send_async() -> httpx.Response:
                app: Any = ASGIHandler()
                asgi = httpx.ASGITransport(app)
                async with httpx.AsyncClient(transport=asgi) as client:
                    return await client.request(method, url, **options)

            return asyncio.run(send_async())

    return send


def stylesheets(response: httpx.Response) -> list[str]:
    return re.findall(r'<link rel="stylesheet" href="([^"]*)"', response.text)


def is_inline(response: httpx.Response) -> bool:
    return b"<style" in response.content and not stylesheets(response)


@pytest.mark.parametrize("path", ["/", "/async"])
def test_page_links_to_served_styles(get: Get, path: str) -> None:
    response = get(path)
    [url] = stylesheets(response)
    assert b"<style" not in response.content
    assert re.fullmatch(r"/_ludic/styles/light-[0-9a-f]{16}\.css", url)

    styles = get(url)
    assert styles.text == format_styles(from_loaded())
    assert styles.headers["Content-Type"] == "text/css; charset=utf-8"
    assert styles.headers["Cache-Control"] == IMMUTABLE
    assert get(url, method="head").headers == styles.headers
    assert get(url, method="post").status_code == 404


def test_pages_that_do_not_link(get: Get) -> None:
    assert b"&lt;style" in get("/by-hand").content
    assert is_inline(get("/inline"))
    assert is_inline(get("/", "django.middleware.common.CommonMiddleware"))
    changed = get("/changed")
    assert stylesheets(changed) == stylesheets(get("/"))
    assert b":root { --ludic-measure: 7ch; }" in changed.content


def test_dark_theme(get: Get) -> None:
    response = get("/dark")
    _, dark = stylesheets(response)
    [script] = re.findall(r'<script src="([^"]*)"></script>', response.text)
    assert "<style" not in response.text
    assert "<script>" not in response.text
    for url, type_, text in (
        (dark, "text/css", ":root { --ludic-color-scheme: dark; "),
        (script, "text/javascript", "(() => {const key = "),
    ):
        served = get(url)
        assert served.text.startswith(text)
        assert served.headers["Content-Type"] == f"{type_}; charset=utf-8"
        assert served.headers["Cache-Control"] == IMMUTABLE


def test_page_of_another_version(get: Get) -> None:
    response = get("/_ludic/styles/dark-0123456789abcdef.css")
    assert b"--ludic-color-scheme: dark" in response.content
    assert response.headers["Cache-Control"] == "no-store"
    assert get("/_ludic/styles/light.css").status_code == 404


def test_error_pages(get: Get) -> None:
    for path, status in (("/missing", 404), ("/fails", 500)):
        response = get(path)
        assert response.status_code == status
        [url] = stylesheets(response)
        assert get(url).status_code == 200


@pytest.mark.parametrize("prefix", ["/shop", "/my shop/"])
def test_path_prefix(get: Get, prefix: str) -> None:
    with override_settings(FORCE_SCRIPT_NAME=prefix):
        [url] = stylesheets(get("/"))
        assert re.match(r"/(my%20)?shop/_ludic/styles/light-", url)
        # A proxy removes the prefix
        response = get(url[url.index("/_ludic") :])
    assert response.headers["Cache-Control"] == IMMUTABLE


def test_login(get: Get) -> None:
    [url] = stylesheets(get("/"))
    for names in ((VISITOR, LUDIC, LOGIN), (VISITOR, LOGIN, LUDIC)):
        assert get("/", *names).status_code == 302
        assert get(url, *names).status_code == 200
    assert get(url, LUDIC, OLD_LOGIN).status_code == 200
    assert get(url, OLD_LOGIN, LUDIC).status_code == 302


def test_old_middleware_does_nothing_in_any_place(get: Get) -> None:
    """In 1.6, its docstring had it as the last one, also after a login."""
    old = "ludic.contrib.django.LudicMiddleware"
    for names in ((old,), (VISITOR, LOGIN, old), (old, VISITOR, LOGIN)):
        assert is_inline(get("/inline", *names)) or len(names) > 1
        assert not stylesheets(get("/", *names))
        assert get("/_ludic/styles/light-0123456789abcdef.css", *names).text[0] != ":"
    assert is_inline(get("/", old))
    assert stylesheets(get("/", LUDIC, old)) == stylesheets(get("/", old, LUDIC)) != []


def test_gzip(get: Get) -> None:
    [url] = stylesheets(get("/"))
    response = get(url, GZIP, LUDIC, headers={"accept-encoding": "gzip"})
    assert response.headers["Content-Encoding"] == "gzip"
    assert response.headers["Cache-Control"] == IMMUTABLE


@pytest.mark.parametrize(
    "names",
    [(LUDIC,), (GZIP, LUDIC), (LUDIC, GZIP), (CONDITIONAL, GZIP, LUDIC)],
)
def test_files_are_compressed_once(get: Get, names: tuple[str, ...]) -> None:
    text = get("/dark", *names).text
    urls = re.findall(r'(?:href|src)="(/_ludic/[^"]*)"', text)
    assert len(urls) == 3
    for url in urls:
        plain = get(url, *names, headers={"accept-encoding": "identity"})
        assert "Content-Encoding" not in plain.headers
        assert plain.headers["Vary"] == "Accept-Encoding"
        response = get(url, *names, headers={"accept-encoding": "gzip"})
        assert response.headers["Content-Encoding"] == "gzip"
        assert response.headers["Vary"] == "Accept-Encoding"
        assert response.content == plain.content  # It is read only once
        head = get(url, *names, method="head", headers={"accept-encoding": "gzip"})
        # ``ConditionalGetMiddleware`` adds an ``ETag`` only for ``GET``
        response.headers.pop("ETag", None)
        assert head.headers == response.headers


def test_etag_of_compressed_files(get: Get) -> None:
    names = (CONDITIONAL, GZIP, LUDIC)
    [url] = stylesheets(get("/", *names))
    etags = {}
    for accept in ("identity", "gzip"):
        headers = {"accept-encoding": accept}
        etags[accept] = etag = get(url, *names, headers=headers).headers["ETag"]
        assert etag[0] == '"'
        headers["if-none-match"] = etag
        same = get(url, *names, headers=headers)
        assert (same.status_code, same.content) == (304, b"")
        assert same.headers["Vary"] == "Accept-Encoding"
    assert etags["identity"] != etags["gzip"]
    # The browser has the other one
    headers = {"accept-encoding": "gzip", "if-none-match": etags["identity"]}
    assert get(url, *names, headers=headers).status_code == 200


def get_warnings(get: Get, *args: Any, debug: bool = True, **kwargs: Any) -> list[str]:
    with warnings.catch_warnings(record=True) as found, override_settings(DEBUG=debug):
        warnings.simplefilter("always")
        get(*args, **kwargs)
    return [str(x.message) for x in found if x.category is UnlinkedStylesWarning]


@pytest.fixture
def forget(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(responses, "_warned", [])


@pytest.mark.usefixtures("forget")
@pytest.mark.parametrize("path", ["/", "/async", "/dark"])
def test_warning_once(get: Get, path: str) -> None:
    assert not get_warnings(get, path, LUDIC)
    [message] = get_warnings(get, path, COMMON)
    assert "'ludic.contrib.django.LinkedStyles' to MIDDLEWARE" in message
    assert not get_warnings(get, path, COMMON)


@pytest.mark.usefixtures("forget")
def test_pages_without_a_warning(get: Get) -> None:
    for path in ("/inline", "/by-hand", "/data"):
        assert not get_warnings(get, path, COMMON)
    assert not get_warnings(get, "/", COMMON, headers={"HX-Request": "true"})
    assert not get_warnings(get, "/", COMMON, debug=False)
    # The middleware is there, but another one before it sent the page
    assert not get_warnings(get, "/", PAGE, LUDIC)
    with warnings.catch_warnings(), override_settings(DEBUG=True):
        warnings.simplefilter("error")
        index(HttpRequest()).close()  # In a test of the application
    assert get_warnings(get, "/", COMMON)


def test_asgi_without_another_thread() -> None:
    threads: list[threading.Thread] = []

    async def get_response(request: HttpRequest) -> HttpResponse:
        threads.append(threading.current_thread())
        return HttpResponse()

    async def call() -> None:
        middleware: Any = LinkedStyles(get_response)
        await middleware(HttpRequest())
        assert threads == [threading.current_thread()]

    asyncio.run(call())
    assert threads


def test_separate_processes() -> None:
    """Each process has the components of the views before its first request."""
    code = """
import sys
import django
django.setup()
from django.test import Client, override_settings

with override_settings(MIDDLEWARE=["ludic.contrib.django.LinkedStyles"]):
    response = Client().get(sys.argv[1])
print(response.headers.get("Cache-Control"))
print(response.content.decode())
"""

    def request(url: str) -> str:
        return subprocess.run(  # noqa: S603
            [sys.executable, "-c", code, url],
            check=True,
            capture_output=True,
            text=True,
            cwd=Path(__file__).parents[2],
            env={**os.environ, "DJANGO_SETTINGS_MODULE": "tests.contrib"},
        ).stdout

    [url] = re.findall(r'<link rel="stylesheet" href="([^"]*)"', request("/"))
    cache_control, _, css = request(url).partition("\n")
    assert cache_control == IMMUTABLE
    assert "body { background-color:" in css
