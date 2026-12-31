"""Serving the collected styles from their own URL, see ``Head(styles_url=...)``."""

import re
import sys
import threading
from collections.abc import Iterator
from html import unescape
from typing import Any, override

import pytest
from starlette.testclient import TestClient

from ludic.attrs import NoAttrs
from ludic.catalog.pages import DARK_STYLES_ID, Body, Head, HtmlPage
from ludic.components import COMPONENT_REGISTRY, Component
from ludic.html import div, style
from ludic.styles import format_styles, from_loaded, get_default_theme
from ludic.styles.themes import DarkTheme, LightTheme, Theme, set_default_theme
from ludic.types import AnyChildren
from ludic.web import LudicApp, Request
from ludic.web.responses import Response
from ludic.web.routing import Mount

THEMES: dict[str, Theme] = {"light": LightTheme(), "dark": DarkTheme()}


def create_app(**kwargs: Any) -> LudicApp:
    app = LudicApp(**kwargs)

    @app.get("/styles.css")
    def styles(theme: str | None) -> Response:
        return Response(
            format_styles(from_loaded(theme=THEMES.get(theme or ""))),
            media_type="text/css",
            headers={"Cache-Control": "max-age=3600"},
        )

    @app.get("/")
    def index(request: Request) -> HtmlPage:
        url = request.url_for("styles").path
        return HtmlPage(
            Head(theme=LightTheme(), dark_theme=DarkTheme(), styles_url=url),
            Body("Hi"),
        )

    return app


def stylesheets(page: str) -> list[str]:
    return [
        unescape(href)
        for href in re.findall(r'<link rel="stylesheet" href="([^"]*)"', page)
    ]


def get_dark_styles(page: str) -> str:
    return (
        page.partition(f'id="{DARK_STYLES_ID}"')[2]
        .partition(">")[2]
        .partition("</style>")[0]
        .strip()
    )


@pytest.fixture
def late_component() -> Iterator[type[Component[AnyChildren, NoAttrs]]]:
    class LateComponent(Component[AnyChildren, NoAttrs]):
        styles = style.use({".late-component": {"color": "red"}})

        @override
        def render(self) -> div:
            return div(*self.children)

    yield LateComponent
    del COMPONENT_REGISTRY["LateComponent"]


def test_page_links_to_the_styles_of_both_themes() -> None:
    """There is no style element, which a Content Security Policy could block."""
    with TestClient(create_app()) as client:
        page = client.get("/").text
        light, dark = stylesheets(page)
        light_css, dark_css = client.get(light), client.get(dark)

    assert "<style" not in page
    assert re.fullmatch(r"/styles\.css\?theme=light&v=[0-9a-f]{16}", light)
    assert re.fullmatch(r"/styles\.css\?theme=dark&v=[0-9a-f]{16}", dark)
    # ColorSchemeToggle changes the media of the element with this id.
    assert f'media="(prefers-color-scheme: dark)" id="{DARK_STYLES_ID}">' in page
    assert page.index(DARK_STYLES_ID) < page.index("<script>")

    assert light_css.headers["content-type"] == "text/css; charset=utf-8"
    assert light_css.text == format_styles(from_loaded(theme=LightTheme()))
    assert dark_css.text == format_styles(from_loaded(theme=DarkTheme()))
    assert light_css.text != dark_css.text


@pytest.mark.parametrize("size", [1, 1000])
def test_styles_of_the_light_theme_are_for_the_dark_one_too(size: int) -> None:
    """The application makes the CSS of every theme without the other one."""
    rules: Any = {f".rule-{i}": {"content": "'long text'"} for i in range(size)}
    light = LightTheme(styles={".btn": {"border-radius": "0"}, "h1": {"top": "0"}})
    dark = DarkTheme(styles=rules)
    page = Head(theme=light, dark_theme=dark, styles_url="/styles.css").to_html()
    [url] = stylesheets(page)
    assert "theme=light" in url
    css = get_dark_styles(page)
    # Either only the changes, or everything if it is long, but not without the rule
    is_complete = "--ludic-measure: 70ch;" in css  # Both have the same one
    assert is_complete == (size > 1)
    assert (".btn { border-radius: 0; }" in css) == is_complete
    assert css.count(".rule-") == size


def test_both_themes_with_the_same_styles_have_links() -> None:
    styles: Any = {".btn": {"border-radius": "0"}}
    themes: Any = {
        "theme": LightTheme(styles=styles),
        "dark_theme": DarkTheme(styles=styles),
    }
    page = Head(styles_url="/styles.css", **themes).to_html()
    assert ["theme=light" in url for url in stylesheets(page)] == [True, False]
    assert "<style" not in page


def test_mounted_app_behind_a_path_prefix() -> None:
    app = LudicApp(routes=[Mount("/shop", create_app(), name="shop")])

    with TestClient(app, root_path="/prefix") as client:
        for url in stylesheets(client.get("/prefix/shop/").text):
            assert url.startswith("/prefix/shop/styles.css?theme=")
            assert client.get(url).status_code == 200


def test_default_theme_and_url_with_a_query() -> None:
    def render() -> str:
        [url] = stylesheets(Head(styles_url="/styles.css?a=1").to_html())
        return url

    default = get_default_theme()
    try:
        assert render().startswith("/styles.css?a=1&theme=light&v=")
        set_default_theme(DarkTheme())
        assert render().startswith("/styles.css?a=1&theme=dark&v=")
    finally:
        set_default_theme(default)


def test_load_styles_false_wins() -> None:
    page = Head(load_styles=False, styles_url="/styles.css").to_html()
    assert not stylesheets(page)


def test_late_component_changes_the_url(request: pytest.FixtureRequest) -> None:
    head = Head(styles_url="/styles.css")
    before = head.to_html()
    assert head.to_html() == before

    request.getfixturevalue("late_component")
    assert head.to_html() != before
    with TestClient(create_app()) as client:
        [url] = stylesheets(head.to_html())
        assert ".late-component { color: red; }" in client.get(url).text


def test_threads_do_not_mix_themes() -> None:
    expected = {
        name: format_styles(from_loaded(theme=theme)) for name, theme in THEMES.items()
    }
    mixed: list[str] = []

    def collect(name: str) -> None:
        for _ in range(20):
            if format_styles(from_loaded(theme=THEMES[name])) != expected[name]:
                mixed.append(name)

    interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    try:
        threads = [threading.Thread(target=collect, args=[name]) for name in THEMES]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    finally:
        sys.setswitchinterval(interval)
    assert not mixed
