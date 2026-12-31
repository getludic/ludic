"""``LudicApp`` and ``LinkedStyles`` serve the styles and pages link to them."""

import gc
import re
import subprocess
import sys
from collections.abc import AsyncGenerator, AsyncIterator, Awaitable, Callable, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast, override

import pytest
from fastapi import FastAPI
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.requests import Request as StarletteRequest
from starlette.responses import RedirectResponse, StreamingResponse
from starlette.routing import Mount as StarletteMount
from starlette.testclient import TestClient
from starlette.websockets import WebSocket

from ludic.attrs import NoAttrs
from ludic.catalog.pages import DARK_STYLES_ID, Body, ColorSchemeToggle, Head, HtmlPage
from ludic.components import COMPONENT_REGISTRY, Component
from ludic.contrib.fastapi import LinkedStyles, LudicRoute
from ludic.html import div, p, style
from ludic.styles import format_styles, from_loaded, get_default_theme, linked, themes
from ludic.styles.linked import StartupStyles
from ludic.styles.themes import (
    Colors,
    DarkTheme,
    LightTheme,
    Theme,
    set_default_theme,
)
from ludic.styles.types import BaseSize, Color, GlobalStyles, Size
from ludic.types import AnyChildren
from ludic.web import LudicApp, LudicResponse, Request
from ludic.web.responses import Response
from ludic.web.routing import Mount

pytestmark = pytest.mark.usefixtures("new_process")

IMMUTABLE = "private, max-age=31536000, immutable"


@dataclass
class ShopTheme(LightTheme):
    name: str = "my shop/1"
    measure: BaseSize = field(default_factory=lambda: Size(33, "ch"))


class TenantTheme(LightTheme):
    """A theme that cannot be created without arguments."""

    def __init__(self, name: str) -> None:
        super().__init__(name=name, colors=themes.Colors(primary=Color("#123456")))


@pytest.fixture
def default_theme() -> Iterator[None]:
    theme = get_default_theme()
    yield
    set_default_theme(theme)


@pytest.fixture
def late_component() -> Iterator[Callable[[], None]]:
    def load() -> None:
        class LateLinked(Component[AnyChildren, NoAttrs]):
            styles = style.use({".late-linked": {"color": "red"}})

            @override
            def render(self) -> div:
                return div(*self.children)

    yield load
    COMPONENT_REGISTRY.pop("LateLinked", None)


def page(**attrs: Any) -> HtmlPage:
    return HtmlPage(Head(**attrs), Body("Hi"), lang="en")


def create_app(theme: Callable[[], Theme] | None = None, **kwargs: Any) -> LudicApp:
    app = LudicApp(**kwargs)

    @app.get("/")
    def index() -> HtmlPage:
        return page(theme=theme()) if theme else page()

    return app


type App = FastAPI | Starlette


def create_fastapi(line: bool = True) -> FastAPI:
    app = FastAPI()
    app.router.route_class = LudicRoute
    if line:
        app.add_middleware(LinkedStyles)
    app.get("/")(lambda: page())
    app.get("/by-hand")(lambda: div(page().to_html()))
    app.get("/json")(lambda: {"a": 1})
    return app


def create_starlette(line: bool = True) -> Starlette:
    app = Starlette()
    if line:
        app.add_middleware(LinkedStyles)
    app.add_route("/", lambda request: LudicResponse(page()))
    app.add_route("/by-hand", lambda request: LudicResponse(div(page().to_html())))
    app.add_route("/json", lambda request: Response('{"a":1}'))
    return app


@pytest.fixture(params=[create_app, create_fastapi, create_starlette])
def create_any_app(request: pytest.FixtureRequest) -> Callable[..., App]:
    create: Callable[..., App] = request.param
    return create


def stylesheets(html: str) -> list[str]:
    return re.findall(r'<link rel="stylesheet" href="([^"]*)"', html)


def is_inline(html: str) -> bool:
    return "<style" in html and not stylesheets(html)


def test_page_links_to_served_styles() -> None:
    with TestClient(create_app()) as client:
        html = client.get("/").text
        [url] = stylesheets(html)
        response = client.get(url)
        head = client.head(url)

    assert "<style" not in html
    assert re.fullmatch(r"/_ludic/styles/light-[0-9a-f]{16}\.css", url)
    assert response.text == format_styles(from_loaded())
    assert response.headers["content-type"] == "text/css; charset=utf-8"
    assert response.headers["cache-control"] == IMMUTABLE
    assert head.status_code == 200
    assert head.content == b""
    assert head.headers == response.headers


def test_own_layouts_in_linked_styles() -> None:
    """The space between plain elements is taken away as in a page with its styles."""
    rule = "<style>\n:where(.own) > * { margin: 0; }\n</style>"
    own = style({".own": {"display": "flex"}})

    class LinkedLayout(Component[AnyChildren, NoAttrs]):
        styles = {".linked-layout": {"display": "grid"}}

    app = LudicApp()
    app.get("/")(lambda: HtmlPage(Head(own), Body("Hi")))
    try:
        with TestClient(app) as client:
            html = client.get("/").text
            [url] = stylesheets(html)
            css = client.get(url).text
        inline = HtmlPage(Head(own), Body("Hi")).to_html()
        elsewhere = Head(own, styles_url="/my.css").to_html()
        loaded = format_styles(from_loaded())
    finally:
        COMPONENT_REGISTRY.pop("LinkedLayout", None)

    assert css == loaded
    assert ", .linked-layout) > * { margin: 0; }" in css
    assert css in inline
    for page_ in (html, inline, elsewhere):
        assert page_.count(rule) == 1
        assert page_.index(rule) < page_.index(own.to_html())
    assert html.index(url) < html.index(rule)
    assert elsewhere.index("/my.css") < elsewhere.index(rule)


def test_theme_used_for_the_page() -> None:
    app = LudicApp()
    app.get("/")(lambda: DarkTheme().use(page()))

    with TestClient(app) as client:
        [url] = stylesheets(client.get("/").text)
        assert client.get(url).text == format_styles(from_loaded(theme=DarkTheme()))


def get_dark_styles(html: str) -> str:
    """Get what the element with the dark styles in the page has."""
    pattern = rf'<style media="[^"]*" id="{DARK_STYLES_ID}".*?>\n(.*?)\n</style>'
    [css] = re.findall(pattern, html, re.DOTALL)
    return str(css)


def test_dark_theme(
    create_any_app: Callable[..., App], new_process: Callable[[], None]
) -> None:
    def index(request: StarletteRequest) -> LudicResponse:
        head = Head(theme=LightTheme(), dark_theme=DarkTheme())
        return LudicResponse(HtmlPage(head, Body(ColorSchemeToggle())))

    def create() -> TestClient:
        app = create_any_app()
        app.router.add_route("/dark", index)
        return TestClient(app)

    client = create()
    html = client.get("/dark").text
    light, dark = stylesheets(html)
    [script] = re.findall(r'<script src="([^"]*)"></script>', html)
    assert "<style" not in html
    assert "<script>" not in html
    assert (
        f'<link rel="stylesheet" href="{dark}" blocking="render" '
        f'media="(prefers-color-scheme: dark)" id="{DARK_STYLES_ID}">'
    ) in html
    assert html.index(light) < html.index(dark) < html.index(script)
    assert client.get(light).text == format_styles(from_loaded(theme=LightTheme()))

    # Another process has the same
    new_process()
    client = create()
    inline = page(theme=LightTheme(), dark_theme=DarkTheme()).to_html()
    for url, type_, text in (
        (dark, "text/css", get_dark_styles(inline)),
        (script, "text/javascript", re.findall("<script>(.*?)</script>", inline)[0]),
    ):
        response = client.get(url)
        assert response.text == text
        assert response.headers["content-type"] == f"{type_}; charset=utf-8"
        assert response.headers["cache-control"] == IMMUTABLE
        old = client.get(re.sub("[0-9a-f]{16}", "0" * 16, url))
        assert old.status_code == 200
        assert old.headers["cache-control"] == "no-store"
    # Only the values
    assert client.get(dark).text.startswith(":root { --ludic-color-scheme: dark; ")
    assert ".btn" not in client.get(dark).text


@pytest.mark.parametrize("styled", [True, False])
def test_dark_theme_with_the_styles_of_the_light_one(
    styled: bool, new_process: Callable[[], None]
) -> None:
    light = LightTheme(styles={".own": {"color": "red"}, ".b": {"top": 0}})
    dark = DarkTheme(measure="50ch", styles={".own": {"color": "blue"}})

    def create() -> Any:
        return page(theme=light, dark_theme=dark, style_plain_elements=styled)

    app = LudicApp()
    app.get("/")(create)
    client = TestClient(app)
    html = client.get("/").text
    assert "<style" not in html
    css = client.get(stylesheets(html)[1]).text
    assert css == get_dark_styles(create().to_html())
    assert ".own { color: blue; }" in css


def test_when_the_dark_theme_stays_in_the_page() -> None:
    made = DarkTheme()
    app = LudicApp()
    app.get("/handler")(lambda: page(dark_theme=DarkTheme(measure="7ch")))
    app.get("/light")(lambda: page(theme=LightTheme(measure="7ch"), dark_theme=made))
    app.get("/inline")(lambda: page(dark_theme=made, styles_url=""))
    client = TestClient(app)
    for path in ("/handler", "/light", "/inline"):
        html = client.get(path).text
        assert "--ludic-color-scheme: dark; " in get_dark_styles(html)
        assert len(stylesheets(html)) == (path != "/inline")
    assert "<script>" in client.get("/inline").text

    other = LudicApp(link_styles=False)
    other.get("/")(lambda: page(dark_theme=made))
    html = TestClient(other).get("/").text
    assert "<script>" in html
    assert is_inline(html)
    assert get_dark_styles(html) == get_dark_styles(page(dark_theme=made).to_html())


def test_dark_themes_do_not_fill_the_memory() -> None:
    app = LudicApp()

    @app.get("/{i:int}")
    def index(i: int) -> HtmlPage:
        return page(dark_theme=DarkTheme(name=f"dark-{i}", measure=f"{i}ch"))

    client = TestClient(app)
    client.get("/1")
    startup: Any = linked._STARTUP
    count = len(startup._styles)
    for i in range(2, 50):
        assert len(stylesheets(client.get(f"/{i}").text)) == 1
    assert len(startup._styles) == count
    assert startup.get_changes.cache_info().currsize == 0
    assert startup.get_changes.cache_info().maxsize == 64


def test_link_with_two_looks() -> None:
    """No page has it, but a visitor can write it."""
    label = LightTheme(name="label", look="label")
    app = create_app(lambda: label)
    app.get("/dark")(lambda: page(dark_theme=DarkTheme()))
    client = TestClient(app)
    [url] = stylesheets(client.get("/").text)
    _, dark = stylesheets(client.get("/dark").text)
    name = url.removeprefix("/_ludic/styles/")
    response = client.get(f"{dark.partition('.')[0]}.{name}")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"


def test_theme_with_the_values_of_the_default_one() -> None:
    html = TestClient(create_app(lambda: LightTheme(name="shop"))).get("/").text
    assert stylesheets(html)
    assert "<style" not in html


@pytest.mark.parametrize("theme", [None, DarkTheme()])
def test_page_without_the_look_of_plain_elements(theme: Theme | None) -> None:
    app = LudicApp()

    @app.get("/{styled}")
    def index(styled: str) -> HtmlPage:
        return page(theme=theme, style_plain_elements=styled == "on")

    with TestClient(app) as client:
        [on], [off] = (stylesheets(client.get(x).text) for x in ("/on", "/off"))
        with_look, without_look = client.get(on).text, client.get(off).text

    default = theme or LightTheme()
    assert with_look == format_styles(from_loaded(theme=default))
    assert without_look == format_styles(
        from_loaded(theme=default.with_plain_elements(False))
    )
    assert "\n:where(table)" in with_look
    assert "\n:where(table)" not in without_look


def test_only_pages_of_the_app_link_to_the_styles() -> None:
    fastapi, starlette = FastAPI(), Starlette()
    fastapi.router.route_class = LudicRoute
    fastapi.get("/")(lambda: LudicResponse(page()))
    starlette.add_route("/", lambda request: LudicResponse(page()))
    # Something else than LudicApp handles requests, so it can load components sooner.
    mounted = Starlette(routes=[StarletteMount("/", create_app())])

    app = create_app()
    constant = page()

    @app.get("/by-hand")
    def by_hand() -> LudicResponse:
        return LudicResponse(div(page().to_html()))

    app.get("/response")(lambda: LudicResponse(page()))
    app.get("/constant")(lambda: constant)

    for other in (fastapi, starlette, mounted):
        assert is_inline(TestClient(other).get("/").text)
    with TestClient(app) as client:
        assert "&lt;style" in client.get("/by-hand").text
        assert stylesheets(client.get("/response").text)
        assert stylesheets(client.get("/constant").text)
    assert is_inline(constant.to_html())
    assert is_inline(TestClient(mounted).get("/").text)


def test_explicit_attributes_win() -> None:
    app = LudicApp()
    app.get("/url")(lambda: page(styles_url="/my.css"))
    app.get("/inline")(lambda: page(styles_url=""))
    app.get("/nothing")(lambda: page(load_styles=False))

    with TestClient(app) as client:
        assert "/my.css?theme=light" in client.get("/url").text
        assert is_inline(client.get("/inline").text)
        nothing = client.get("/nothing").text
    assert "<style" not in nothing
    assert not stylesheets(nothing)


def test_switch_for_the_whole_app() -> None:
    app = create_app(link_styles=False)
    app.get("/{path:path}")(lambda: "mine")

    with TestClient(app) as client:
        assert is_inline(client.get("/").text)
        assert client.get("/_ludic/styles/light-0123456789abcdef.css").text == "mine"

    outer = LudicApp(routes=[Mount("/inner", create_app(link_styles=False))])
    assert is_inline(TestClient(outer).get("/inner/").text)


@pytest.mark.parametrize("theme", [LightTheme, DarkTheme, ShopTheme])
def test_another_process_has_the_styles(
    theme: type[Theme], new_process: Callable[[], None]
) -> None:
    [url] = stylesheets(TestClient(create_app(theme)).get("/").text)
    expected = format_styles(from_loaded(theme=theme()))

    new_process()
    response = TestClient(create_app()).get(url)
    assert response.text == expected
    assert response.headers["cache-control"] == IMMUTABLE


def test_default_theme_with_arguments(
    default_theme: None, new_process: Callable[[], None]
) -> None:
    set_default_theme(LightTheme(measure=Size(12, "ch")))
    [url] = stylesheets(TestClient(create_app()).get("/").text)

    new_process()
    response = TestClient(create_app()).get(url)
    assert "--ludic-measure: 12ch" in response.text
    assert response.headers["cache-control"] == IMMUTABLE


def test_themes_with_the_same_name(default_theme: None) -> None:
    changed = LightTheme(measure=Size(12, "ch"))
    set_default_theme(changed)
    app = LudicApp()
    app.get("/default")(page)
    app.get("/light")(lambda: page(theme=LightTheme()))
    app.get("/other")(lambda: page(theme=LightTheme(measure=Size(7, "ch"))))

    with TestClient(app) as client:
        urls = [stylesheets(client.get(p).text)[0] for p in ("/default", "/light")]
        responses = [client.get(url) for url in urls]
        other = client.get("/other").text

    assert urls[0] != urls[1]
    for response, theme in zip(responses, (changed, LightTheme()), strict=True):
        assert response.text == format_styles(from_loaded(theme=theme))
        assert response.headers["cache-control"] == IMMUTABLE
    # Other processes might not have this one
    assert get_values(other).startswith(":root { --ludic-measure: 7ch; ")
    assert stylesheets(other) == [urls[0]]


def get_values(html: str) -> str:
    """Get the only styles in the page."""
    [css] = re.findall(r'<style type="text/css">\n(.*?)\n</style>', html, re.DOTALL)
    return str(css)


def test_values_of_a_theme_unknown_to_other_processes_stay_in_the_page() -> None:
    app = create_app(lambda: TenantTheme("tenant"))
    app.get("/default")(page)
    with TestClient(app) as client:
        html = client.get("/").text
        assert "--ludic-colors-primary: #123456; " in get_values(html)
        assert stylesheets(html) == stylesheets(client.get("/default").text)
        # The rules are in the file
        assert ".btn" not in html


def test_values_of_a_changed_theme_stay_in_the_page() -> None:
    html = TestClient(create_app(lambda: ShopTheme(measure=Size(7, "ch")))).get("/")
    assert "--ludic-measure: 7ch; " in get_values(html.text)
    assert stylesheets(html.text)


def test_dark_theme_after_a_theme_created_in_a_handler() -> None:
    app = LudicApp()
    colors = Colors(primary=Color("#123456"), light=DarkTheme().colors.light)

    @app.get("/")
    def index() -> HtmlPage:
        theme = LightTheme(name="tenant", colors=colors)
        return page(theme=theme, dark_theme=DarkTheme())

    with TestClient(app) as client:
        html = client.get("/").text
    values, dark = html.split(DARK_STYLES_ID, 1)
    # Both are complete: what the page has already is not there again
    assert "--ludic-colors-light: #43392f; " in values
    assert "--ludic-colors-light: " not in dark
    assert "--ludic-colors-primary: #bd7b5b; " in dark


def test_long_changes_of_the_dark_theme_are_linked() -> None:
    class Long(Component[AnyChildren, NoAttrs]):
        styles = style.use(
            lambda theme: {
                f".long-{i}": {"order": f"{i if theme.color_scheme == 'dark' else 0}"}
                for i in range(1000)
            }
        )

    try:
        app = LudicApp()
        app.get("/")(lambda: page(dark_theme=DarkTheme()))
        with TestClient(app) as client:
            [_, dark] = stylesheets(client.get("/").text)
            css = client.get(dark).text
        assert ".long-999 { order: 999; }" in css
        assert ".btn" not in css
    finally:
        del COMPONENT_REGISTRY["Long"]


def test_default_theme_changed_in_one_process(default_theme: None) -> None:
    set_default_theme(ShopTheme())
    with TestClient(create_app()) as client:
        get_default_theme().measure = Size(5, "ch")
        html = client.get("/").text
    assert is_inline(html)
    assert "--ludic-measure: 5ch" in html


def test_component_imported_later(late_component: Callable[[], None]) -> None:
    with TestClient(create_app()) as client:
        [url] = stylesheets(client.get("/").text)
        late_component()
        html = client.get("/").text
        # The pages sent before are still served what they link to.
        assert client.get(url).headers["cache-control"] == IMMUTABLE

    assert is_inline(html)
    assert ".late-linked { color: red; }" in html


def test_component_imported_later_outside_of_the_app(
    late_component: Callable[[], None],
) -> None:
    assert ".late-linked" not in page().to_html()
    late_component()
    assert ".late-linked" in page().to_html()


@pytest.mark.parametrize(
    ("name", "theme"), [("light", None), ("dark", DarkTheme()), ("removed", None)]
)
def test_page_of_another_version(name: str, theme: Theme | None) -> None:
    url = f"/_ludic/styles/{name}-0123456789abcdef.css"
    response = TestClient(create_app()).get(url)
    assert response.status_code == 200
    assert response.text == format_styles(from_loaded(theme=theme))
    assert response.headers["cache-control"] == "no-store"
    assert "0123456789abcdef" not in f"{response.headers}{response.text}"


def test_separate_processes() -> None:
    code = """
import sys
from starlette.testclient import TestClient
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.styles.themes import DarkTheme
from ludic.web import LudicApp

app = LudicApp()

@app.get("/")
def index() -> HtmlPage:
    return HtmlPage(Head(dark_theme=DarkTheme()), Body("Hi"))

response = TestClient(app).get(sys.argv[1])
print(response.headers.get("cache-control"))
print(response.text)
"""

    def request(url: str) -> str:
        return subprocess.run(  # noqa: S603
            [sys.executable, "-c", code, url],
            check=True,
            capture_output=True,
            text=True,
            cwd=Path(__file__).parents[2],
        ).stdout

    urls = stylesheets(request("/"))
    for url, text in zip(urls, ("body { ", "--ludic-color-scheme: dark"), strict=True):
        cache_control, _, css = request(url).partition("\n")
        assert cache_control == IMMUTABLE
        assert text in css


@pytest.mark.parametrize("prefix", ["", "/prefix", "/my shop"])
def test_mounted_app_behind_a_path_prefix(prefix: str) -> None:
    app = LudicApp(routes=[Mount("/shop", create_app(), name="shop")])

    with TestClient(app, root_path=prefix) as client:
        [url] = stylesheets(client.get(f"{prefix}/shop/").text)
        # The server adds the prefix that the proxy removed
        assert client.get(url).headers["cache-control"] == IMMUTABLE
    assert url.startswith(f"{prefix.replace(' ', '%20')}/_ludic/styles/light-")


def test_other_routes_on_the_same_path() -> None:
    app = create_app()
    app.get("/_ludic/{path:path}")(lambda: "mine")
    app.get("/{path:path}")(lambda: "catch-all")

    with TestClient(app) as client:
        [url] = stylesheets(client.get("/").text)
        assert client.get(url).headers["content-type"].startswith("text/css")
        assert client.get("/_ludic/styles/light.css").text == "mine"
        assert client.get("/other").text == "catch-all"
        assert client.post(url).status_code == 405
    assert len(app.routes) == 3
    assert app.user_middleware == []


async def check_login(
    request: StarletteRequest,
    call_next: Callable[[StarletteRequest], Awaitable[Response]],
) -> Response:
    if request.url.path != "/login" and "user" not in request.cookies:
        return RedirectResponse("/login")
    return await call_next(request)


@pytest.mark.parametrize("has_gzip", [False, True])
@pytest.mark.parametrize("is_added", [False, True])
@pytest.mark.parametrize("prefix", ["", "/inner"])
def test_login_does_not_stop_the_styles(
    has_gzip: bool, is_added: bool, prefix: str
) -> None:
    login = Middleware(BaseHTTPMiddleware, dispatch=check_login)
    zips = [Middleware(GZipMiddleware)] if has_gzip else []
    if is_added:
        app = LudicApp()
        app.add_middleware(BaseHTTPMiddleware, dispatch=check_login)
        if has_gzip:
            app.add_middleware(GZipMiddleware)
    else:
        app = LudicApp(middleware=[*zips, login])
    app.get("/login")(lambda: page(dark_theme=DarkTheme()))
    if prefix:
        app.mount(prefix, create_app())
    else:
        app.get("/")(lambda: page())

    client = TestClient(app, follow_redirects=False)
    text = client.get("/login").text
    assert "<style" not in text
    [script] = re.findall(r'src="(/_ludic/styles/[^"]*)"', text)
    urls = stylesheets(text)
    for url in (*urls, script):
        response = client.get(url)
        assert response.headers["cache-control"] == IMMUTABLE
        assert response.headers["content-encoding"] == "gzip"  # And not twice
    assert client.get(urls[0]).headers["content-type"].startswith("text/css")

    # Everything else is behind the login, also next to the styles
    others = ["/_ludic/", "/_ludic/styles/", "/_ludic/styles/light.css"]
    paths = [f"{prefix}/", "/missing", f"{urls[0]}/", f"{urls[0]}/../../..", *others]
    for path in paths:
        response = client.get(path)
        assert (response.status_code, response.headers["location"]) == (307, "/login")
    assert client.post(urls[0]).status_code == 307

    client.cookies.set("user", "1")
    assert stylesheets(client.get(f"{prefix}/").text) == [urls[0]]
    assert len(app.user_middleware) == 1 + has_gzip


def test_login_of_a_mounted_app() -> None:
    inner = create_app()
    inner.add_middleware(BaseHTTPMiddleware, dispatch=check_login)
    inner.get("/login")(lambda: page())
    outer = create_app()
    outer.mount("/inner", inner)

    client = TestClient(outer, follow_redirects=False)
    [url] = stylesheets(client.get("/").text)
    assert client.get(url).status_code == 200
    assert client.get("/inner/").status_code == 307


def test_styles_stay_in_the_page_without_links_and_with_a_login() -> None:
    app = create_app(link_styles=False)
    app.add_middleware(BaseHTTPMiddleware, dispatch=check_login)
    app.get("/login")(lambda: page())
    [url] = stylesheets(TestClient(create_app()).get("/").text)
    client = TestClient(app, follow_redirects=False)
    assert is_inline(client.get("/login").text)
    assert client.get(url).status_code == 307


def test_error_pages_fragments_and_websockets() -> None:
    app = LudicApp()

    @app.exception_handler(404)
    async def not_found(request: Request, exc: HTTPException) -> HtmlPage:
        return page(title="Not found")

    @app.exception_handler(500)
    async def failed(request: Request, exc: Exception) -> HtmlPage:
        return page(title="Failed")

    @app.get("/fails")
    async def fails() -> None:
        raise RuntimeError

    app.get("/fragment")(lambda: p("Hi"))

    async def websocket(socket: WebSocket) -> None:
        await socket.accept()
        await socket.send_text(page().to_html())
        await socket.close()

    app.router.add_websocket_route("/ws", websocket)

    with TestClient(app, raise_server_exceptions=False) as client:
        for path, status in (("/missing", 404), ("/fails", 500)):
            response = client.get(path)
            assert response.status_code == status
            [url] = stylesheets(response.text)
            assert client.get(url).status_code == 200
        assert client.get("/fragment").text == "<p>Hi</p>"
        with client.websocket_connect("/ws") as ws:
            assert is_inline(ws.receive_text())


@pytest.fixture(params=[create_fastapi, create_starlette])
def other_app(request: pytest.FixtureRequest) -> Callable[..., App]:
    create: Callable[..., App] = request.param
    return create


def test_one_line_in_another_framework(
    other_app: Callable[..., App], new_process: Callable[[], None]
) -> None:
    with TestClient(other_app()) as client:
        html = client.get("/").text
        [url] = stylesheets(html)
        response = client.get(url)
        head = client.head(url)
        assert client.post(url).status_code == 404
        assert client.get("/_ludic/styles/light.css").status_code == 404
        assert client.get("/json").json() == {"a": 1}
        assert "&lt;style" in client.get("/by-hand").text

    assert "<style" not in html
    assert response.text == format_styles(from_loaded())
    assert response.headers["content-type"] == "text/css; charset=utf-8"
    assert response.headers["cache-control"] == IMMUTABLE
    assert head.content == b""
    assert head.headers == response.headers

    new_process()
    client = TestClient(other_app())
    assert client.get(url).headers["cache-control"] == IMMUTABLE
    old = client.get(re.sub("[0-9a-f]{16}", "0" * 16, url))
    assert old.headers["cache-control"] == "no-store"
    assert is_inline(TestClient(other_app(line=False)).get("/").text)


@pytest.mark.parametrize("prefix", ["", "/prefix"])
def test_nested_apps(other_app: Callable[..., App], prefix: str) -> None:
    """The outer app serves the styles for all apps in it."""
    for outer, inner in (
        (other_app(), other_app()),
        (other_app(), other_app(line=False)),
        (other_app(), create_app()),
        (LudicApp(), other_app()),
    ):
        outer.mount("/inner", inner)
        with TestClient(outer, root_path=prefix) as client:
            [url] = stylesheets(client.get(f"{prefix}/inner/").text)
            assert url.startswith(f"{prefix}/_ludic/styles/light-")
            assert client.get(url).headers["cache-control"] == IMMUTABLE


def test_only_the_inner_app_has_the_line(other_app: Callable[..., App]) -> None:
    """Something else can load components before its first request."""
    outer = other_app(line=False)
    outer.mount("/inner", other_app())
    assert is_inline(TestClient(outer).get("/inner/").text)

    switched_off = LudicApp(link_styles=False)
    switched_off.mount("/inner", other_app())
    assert is_inline(TestClient(switched_off).get("/inner/").text)
    # The line says more than the default
    app = create_app(link_styles=False, middleware=[Middleware(LinkedStyles)])
    assert stylesheets(TestClient(app).get("/").text)


def test_fastapi_with_its_own_root_path() -> None:
    app = FastAPI(root_path="/api")
    app.router.route_class = LudicRoute
    app.add_middleware(LinkedStyles)
    app.get("/")(lambda: page())
    client = TestClient(app)
    [url] = stylesheets(client.get("/").text)
    assert url.startswith("/api/_ludic/styles/")
    for path in (url, url.removeprefix("/api")):
        assert client.get(path).headers["cache-control"] == IMMUTABLE


def test_order_of_the_line_and_the_login(other_app: Callable[..., App]) -> None:
    async def login(request: StarletteRequest, call_next: Any) -> Response:
        if request.url.path == "/login":
            return LudicResponse(page())
        return RedirectResponse("/login")

    before, after = other_app(line=False), other_app()
    before.add_middleware(BaseHTTPMiddleware, dispatch=login)
    before.add_middleware(LinkedStyles)
    before.add_middleware(GZipMiddleware)
    after.add_middleware(BaseHTTPMiddleware, dispatch=login)

    client = TestClient(before, follow_redirects=False)
    [url] = stylesheets(client.get("/login").text)
    response = client.get(url)
    assert response.status_code == 200
    assert response.headers["content-encoding"] == "gzip"
    assert client.get("/").status_code == 307

    client = TestClient(after, follow_redirects=False)
    # The path is blocked, but so are the pages that link to it
    assert client.get(url).status_code == 307
    assert is_inline(client.get("/login").text)


def test_lifespan_streams_and_websockets(other_app: Callable[..., App]) -> None:
    app = other_app()
    sent: list[str] = []

    async def stream(request: StarletteRequest) -> StreamingResponse:
        async def parts() -> AsyncIterator[str]:
            for part in ("a", "b", page().to_html()):
                sent.append(part)
                yield part

        return StreamingResponse(parts())

    async def websocket(socket: WebSocket) -> None:
        await socket.accept()
        await socket.send_text(page().to_html())
        await socket.close()

    app.router.add_route("/stream", stream)
    app.router.add_websocket_route("/ws", websocket)
    with TestClient(app) as client:
        assert client.get("/stream").text == "".join(sent)
        assert is_inline(sent[-1])
        with client.websocket_connect("/ws") as ws:
            assert is_inline(ws.receive_text())
        assert stylesheets(client.get("/").text)


def test_lifespan_comes_after_the_styles_are_remembered(
    late_component: Callable[[], None],
) -> None:
    """What the lifespan loads can depend on a database, so it is not known."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        late_component()
        yield

    app = FastAPI(lifespan=lifespan)
    app.router.route_class = LudicRoute
    app.add_middleware(LinkedStyles)
    app.get("/")(lambda: page())
    with TestClient(app) as client:
        assert is_inline(client.get("/").text)


@pytest.mark.parametrize("create", [create_app, create_fastapi, create_starlette])
def test_theme_made_before_the_first_request(
    create: Callable[..., App], new_process: Callable[[], None]
) -> None:
    def make() -> LightTheme:
        # So many rules that they would not be only a change of the default ones
        rules: GlobalStyles = {f".rule-{i}": {"order": f"{i}"} for i in range(1000)}
        return LightTheme(colors=Colors(primary="#5b21b6"), styles=rules)

    def get(app: App, theme: Theme) -> TestClient:
        def mine(request: StarletteRequest) -> LudicResponse:
            return LudicResponse(page(theme=theme))

        app.router.add_route("/mine", mine)
        return TestClient(app)

    theme = make()
    html = get(create(), theme).get("/mine").text
    [url] = stylesheets(html)
    assert "<style" not in html

    # Another process makes the same one
    new_process()
    theme = make()
    client = get(create(), theme)
    response = client.get(url)
    assert response.text == format_styles(from_loaded(theme=theme))
    assert response.headers["cache-control"] == IMMUTABLE

    # A theme made later stays in the page
    client = get(create(), LightTheme(styles=make().styles, measure="7ch"))
    assert is_inline(client.get("/mine").text)


def test_mistake_in_one_theme_breaks_only_its_pages(
    default_theme: None, create_any_app: Callable[..., App]
) -> None:
    """The themes of customers can come from a database."""

    def health(request: StarletteRequest) -> Response:
        return Response("ok")

    broken = LightTheme(name="broken", colors=Colors(primary=Color("rebeccapurple")))
    # The default theme and one with its name are made before the first request
    for default in (LightTheme(), broken):
        set_default_theme(default)
        app: Any = create_any_app()
        app.add_route("/health", health)
        client = TestClient(app, raise_server_exceptions=False)
        for _ in range(2):
            assert client.get("/health").text == "ok"
            is_right = default is not broken
            assert client.get("/").status_code == (200 if is_right else 500)
        response = client.get("/_ludic/styles/other-0123456789abcdef.css")
        assert response.status_code == (200 if is_right else 404)
        linked._STARTUP = None


def test_changes_belong_to_their_base() -> None:
    """Another thread can ask for those of another theme at any time."""
    dark, first, second = (
        from_loaded(cache=True, theme=x)
        for x in (DarkTheme(), LightTheme(), LightTheme(measure="7ch"))
    )
    expected = [dark.get_changes(x) for x in (first, second)]
    assert expected[0] != expected[1]

    class Changes(tuple[Any, ...]):
        """The other thread is always between the two steps."""

        def __getitem__(self, index: Any) -> Any:
            dark._changes = Changes((second, expected[1]))
            return super().__getitem__(index)

    dark._changes = cast(Any, Changes((first, expected[0])))
    assert dark.get_changes(first) == expected[0]


def test_themes_that_are_remembered() -> None:
    first = LightTheme(name="first", measure="1ch")
    others = [LightTheme(name=f"other-{i}") for i in range(100)]
    names = [theme.name for theme in StartupStyles().themes]
    # Each of them needs time and memory. The classes of other tests are also there
    assert 0 < sum(name.startswith("other-") for name in names) <= 40
    del others
    gc.collect()
    startup = StartupStyles()
    names = [theme.name for theme in startup.themes]
    assert "other-1" not in names
    assert (
        names.count(first.name) == 2
    )  # With the look of plain elements and without it
    assert len(startup.get("first")) == 2
