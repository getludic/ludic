"""``LudicApp`` serves the styles and its pages link to them."""

import re
import subprocess
import sys
from collections.abc import Awaitable, Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, override

import pytest
from fastapi import FastAPI
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.requests import Request as StarletteRequest
from starlette.responses import RedirectResponse
from starlette.routing import Mount as StarletteMount
from starlette.testclient import TestClient
from starlette.websockets import WebSocket

from ludic.attrs import NoAttrs
from ludic.catalog.pages import DARK_STYLES_ID, Body, ColorSchemeToggle, Head, HtmlPage
from ludic.components import COMPONENT_REGISTRY, Component
from ludic.contrib.fastapi import LudicRoute
from ludic.html import div, p, style
from ludic.styles import format_styles, from_loaded, get_default_theme, themes
from ludic.styles.themes import DarkTheme, LightTheme, Theme, set_default_theme
from ludic.styles.types import BaseSize, Color, Size
from ludic.types import AnyChildren
from ludic.web import LudicApp, LudicResponse, Request
from ludic.web.responses import Response
from ludic.web.routing import Mount

IMMUTABLE = "private, max-age=31536000, immutable"


@dataclass
class ShopTheme(LightTheme):
    name: str = "my shop/1"
    measure: BaseSize = field(default_factory=lambda: Size(33, "ch"))


class TenantTheme(LightTheme):
    """A theme that cannot be created without arguments."""

    def __init__(self, name: str) -> None:
        super().__init__(name=name, colors=themes.Colors(primary=Color("#123456")))


@pytest.fixture(autouse=True)
def new_process(monkeypatch: pytest.MonkeyPatch) -> Callable[[], None]:
    """Forget what the previous test loaded, or what another process did."""

    def forget() -> None:
        monkeypatch.setattr("ludic.styles.linked._STARTUP", None)
        monkeypatch.setattr("ludic.styles.collect.GLOBAL_STYLES_CACHE", {})

    forget()
    return forget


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


def test_dark_theme() -> None:
    app = LudicApp()

    @app.get("/")
    def index() -> HtmlPage:
        return HtmlPage(
            Head(theme=LightTheme(), dark_theme=DarkTheme()),
            Body(ColorSchemeToggle()),
        )

    with TestClient(app) as client:
        html = client.get("/").text
        light, dark = stylesheets(html)
        assert client.get(light).text == format_styles(from_loaded(theme=LightTheme()))
        assert client.get(dark).text == format_styles(from_loaded(theme=DarkTheme()))
    assert (
        f'blocking="render" media="(prefers-color-scheme: dark)" id="{DARK_STYLES_ID}">'
        in html
    )
    assert html.index(DARK_STYLES_ID) < html.index("<script>")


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
    assert ":where(table)" in with_look
    assert ":where(table)" not in without_look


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
    assert "max-inline-size: 12ch" in response.text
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
    assert is_inline(other)
    assert "max-inline-size: 7ch" in other


def test_theme_unknown_to_other_processes_stays_in_the_page() -> None:
    html = TestClient(create_app(lambda: TenantTheme("tenant"))).get("/").text
    assert is_inline(html)
    assert "#123456" in html


def test_changed_theme_stays_in_the_page() -> None:
    html = TestClient(create_app(lambda: ShopTheme(measure=Size(7, "ch")))).get("/")
    assert is_inline(html.text)
    assert "max-inline-size: 7ch" in html.text


def test_default_theme_changed_in_one_process(default_theme: None) -> None:
    set_default_theme(ShopTheme())
    with TestClient(create_app()) as client:
        get_default_theme().measure = Size(5, "ch")
        html = client.get("/").text
    assert is_inline(html)
    assert "max-inline-size: 5ch" in html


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
    assert len(urls) == 2
    for url in urls:
        cache_control, _, css = request(url).partition("\n")
        assert cache_control == IMMUTABLE
        assert "body { background-color:" in css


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


def test_middleware_of_the_user_runs_first() -> None:
    async def login(
        request: StarletteRequest,
        call_next: Callable[[StarletteRequest], Awaitable[Response]],
    ) -> Response:
        if request.url.path != "/" and "user" not in request.cookies:
            return RedirectResponse("/")
        return await call_next(request)

    middleware = [
        Middleware(GZipMiddleware),
        Middleware(BaseHTTPMiddleware, dispatch=login),
    ]
    client = TestClient(create_app(middleware=middleware), follow_redirects=False)
    [url] = stylesheets(client.get("/").text)
    assert client.get(url).status_code == 307

    client.cookies.set("user", "1")
    response = client.get(url)
    assert response.status_code == 200
    assert response.headers["content-encoding"] == "gzip"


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
