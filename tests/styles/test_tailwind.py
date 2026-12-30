"""With Tailwind 4 in the page, the styles of Ludic are in its layer for components."""

import re
from typing import Any

import pytest
from starlette.testclient import TestClient

from ludic.catalog.pages import DARK_STYLES_ID, Body, Head, HtmlPage
from ludic.components import Blank
from ludic.html import link, script, style
from ludic.styles import format_styles, from_loaded
from ludic.styles.tailwind import LAYERS, import_in_layer
from ludic.styles.themes import DarkTheme, LightTheme
from ludic.types import Safe
from ludic.web import LudicApp

CDN = "https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4"
START = f"<style>\n{LAYERS}\n</style>"
OWN = style(".own { display: flex }")


def get_import(url: str) -> str:
    return f'>\n@import url("{url}") layer(components);\n</style>'


@pytest.mark.parametrize(
    ("child", "is_tailwind"),
    [
        (script(src=CDN), True),
        (script(src=f"{CDN}.1.13/dist/index.global.js"), True),
        (script(src="https://unpkg.com/@tailwindcss/browser@^4"), True),
        (script(src="https://unpkg.com/@tailwindcss/browser@latest"), True),
        (script(src="https://unpkg.com/@tailwindcss/browser"), True),
        (script(src="/node_modules/@tailwindcss/browser/dist/index.global.js"), True),
        (script(src=t"{'https://unpkg.com'}/@tailwindcss/browser@{4}"), True),
        (
            script(
                src="https://cdnjs.cloudflare.com/ajax/libs/tailwindcss-browser/4.1.13"
                "/index.global.min.js"
            ),
            True,
        ),
        (Safe(f'<script src="{CDN}"></script>'), True),
        (Blank(script(src=CDN)), True),
        ([script(src=CDN)], True),
        (script(src="https://cdn.tailwindcss.com"), False),
        (script(src="https://cdn.tailwindcss.com/3.4.17"), False),
        (script(src="https://unpkg.com/@tailwindcss/browser@5"), False),
        (script(src="https://unpkg.com/@tailwindcss/browser@40"), False),
        (script(src="https://unpkg.com/@tailwindcss/browser-other"), False),
        (script(src="/static/app.js"), False),
        (script(f"load('{CDN}')"), False),
        (Safe(f"<!-- {CDN} -->"), False),
        (link(rel="stylesheet", href="/static/tailwind.css"), False),
    ],
)
def test_script_is_found(child: Any, is_tailwind: bool) -> None:
    html = Head(child).to_html()
    assert (START in html) is is_tailwind
    assert ("@layer" in html) is is_tailwind
    assert Head(child, tailwind=None).to_html() == html
    assert START in Head(child, tailwind=True).to_html()
    assert "@layer" not in Head(child, tailwind=False).to_html()


def test_styles_in_the_page() -> None:
    before = Head(OWN).to_html()
    html = Head(OWN, tailwind=True).to_html()
    css = format_styles(from_loaded())
    layer = f"@layer components {{\n{css}\n}}"
    own = ":where(.own) > * { margin: 0; }"
    assert html.count(layer) == 1
    assert html.count(f"@layer components {{\n{own}\n}}") == 1
    # The order of the layers is first, and what the application wrote is not changed
    parts = [START, layer, own, OWN.to_html()]
    positions = [html.index(part) for part in parts]
    assert positions == sorted(positions)
    # There is nothing else
    changed = html.replace(START, "")
    changed = re.sub(
        r"@layer components \{\n(.*?)\n\}\n<", r"\1\n<", changed, flags=re.S
    )
    assert changed == before


@pytest.mark.parametrize(
    "value",
    [
        "}}html{color:red}",
        "'}}html{color:red}",
        ")}}html{color:red}",
        "}@layer utilities{html{color:red}}",
        "",
        "/*",
        "\\",
        "</style>",
    ],
)
def test_values_stay_in_their_rule_and_layer(value: str) -> None:
    def get_children(value: str) -> list[Any]:
        flex: Any = {"display": "flex", "color": value, "--c": value}
        text = t".u-{value} {{ display: flex; color: {value}; content: '{value}' }}"
        styles: Any = {t".u-{value}": {**flex, t"&-{value}": flex}}
        return [style(text), style(styles)]

    def get_shape(html: str) -> str:
        """Get only the signs outside of texts, comments and escapes."""
        html = re.sub(r"\\(?:[0-9a-f]{1,6} ?|.)|/\*.*?\*/", "", html, flags=re.S)
        return re.sub(r"'[^']*'|\"[^\"]*\"|[^{}@;<>]", "", html)

    html = Head(*get_children(value), tailwind=True).to_html()
    harmless = Head(*get_children("a"), tailwind=True).to_html()
    assert get_shape(html) == get_shape(harmless)
    # The rules without space for both styles are in the layer too
    assert html.count("@layer components {\n:where(.u-") == 2


def test_dark_styles() -> None:
    html = Head(dark_theme=DarkTheme(), tailwind=True).to_html()
    light, dark = (from_loaded(cache=True, theme=x()) for x in (LightTheme, DarkTheme))
    changes = dark.get_changes(light)
    assert changes and changes.startswith(":root { --ludic-color-scheme: dark; ")
    assert (
        f'<style media="(prefers-color-scheme: dark)" id="{DARK_STYLES_ID}" '
        f'type="text/css">\n@layer components {{\n{changes}\n}}\n</style>'
    ) in html
    assert html.count(LAYERS) == 1


def test_styles_url() -> None:
    before = Head(OWN, styles_url="/my.css", dark_theme=DarkTheme()).to_html()
    html = Head(
        OWN, styles_url="/my.css", dark_theme=DarkTheme(), tailwind=True
    ).to_html()
    urls = re.findall(r'<link rel="stylesheet" href="([^"]*)"', before)
    assert len(urls) == 2
    assert "<link" not in html
    for url in urls:
        assert html.count(get_import(url.replace("&amp;", "&"))) == 1
    assert (
        f'<style blocking="render" media="(prefers-color-scheme: dark)" '
        f'id="{DARK_STYLES_ID}">\n@import'
    ) in html
    assert html.index(START) < html.index("@import")


def test_url_stays_in_quotes() -> None:
    assert import_in_layer('/a"b\\c\n.css') == (
        '@import url("/a\\22 b\\5c c\\a .css") layer(components);'
    )
    html = Head(styles_url="/</style><script>", tailwind=True).to_html()
    assert "</style><script>" not in html


def test_linked_styles(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("ludic.styles.linked._STARTUP", None)
    app = LudicApp()
    heads: dict[str, Any] = {
        "without": Head(OWN),
        "script": Head(OWN, script(src=CDN)),
        "file": Head(OWN, tailwind=True),
        "never": Head(OWN, script(src=CDN), tailwind=False),
    }

    @app.get("/{name}")
    def index(name: str) -> HtmlPage:
        return HtmlPage(heads[name], Body("Hi"))

    with TestClient(app) as client:
        pages = {name: client.get(f"/{name}").text for name in heads}
        [url] = re.findall(r'<link rel="stylesheet" href="([^"]*)"', pages["without"])
        css = client.get(url).text

    assert css == format_styles(from_loaded())
    assert "@layer" not in css
    for name in ("script", "file"):
        assert START in pages[name]
        assert get_import(url) in pages[name]
        assert "<link" not in pages[name]
        assert "@layer components {\n:where(.own) > *" in pages[name]
    for name in ("without", "never"):
        assert "@layer" not in pages[name]
        assert f'href="{url}"' in pages[name]


def test_page_without_styles() -> None:
    assert "<style" not in Head(load_styles=False, tailwind=True).to_html()


def test_plain_elements_can_be_off() -> None:
    off = LightTheme(style_plain_elements=False)
    html = Head(OWN, style_plain_elements=False, tailwind=True).to_html()
    assert format_styles(from_loaded(theme=off)) in html
    assert ":where(.own)" not in html
