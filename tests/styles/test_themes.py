import copy
import pickle
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import fields, is_dataclass
from typing import Any, override

import pytest

from ludic.attrs import GlobalAttrs
from ludic.base import BaseElement
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.components import Blank, Component
from ludic.html import a, b, div, style
from ludic.styles.collect import from_components
from ludic.styles.highlight import LudicLight
from ludic.styles.themes import (
    CodeBlock,
    Colors,
    DarkTheme,
    Fonts,
    LightTheme,
    Sizes,
    get_default_theme,
    set_default_theme,
)
from ludic.styles.types import Color, ColorRange, Size, SizeClamp

from . import BarTheme, FooTheme


def test_theme_colors() -> None:
    theme = FooTheme(
        colors=Colors(
            primary=Color("#c2e7fd"),
            white=Color("#fff"),
            light=Color("#eee"),
            dark=Color("#333"),
            black=Color("#000"),
        )
    )

    assert theme.colors.primary.rgb == (194, 231, 253)
    assert theme.colors.white.rgb == (255, 255, 255)
    assert theme.colors.light.rgb == (238, 238, 238)
    assert theme.colors.dark.rgb == (51, 51, 51)
    assert theme.colors.black.rgb == (0, 0, 0)

    assert theme.colors.white.darken(10).rgb == (127, 127, 127)
    assert theme.colors.white.darken(20).rgb == (1, 1, 1)
    assert theme.colors.black.lighten(10).rgb == (127, 127, 127)
    assert theme.colors.black.lighten(20).rgb == (255, 255, 255)

    assert theme.colors.light.darken(10).rgb == (119, 119, 119)
    assert theme.colors.dark.lighten(10).rgb == (153, 153, 153)

    assert theme.colors.primary.darken(10).rgb == (97, 115, 126)


def test_color_for_text() -> None:
    shades = ["#111", "#222", "#333"]
    assert Color("#123456").text == "#123456"
    assert ColorRange(shades).text == "#222"

    color = ColorRange(shades, text="#444")
    assert color == "#222"
    assert color.text == "#444"
    assert color.darken().text == "#111"


def test_links_have_the_color_for_text() -> None:
    def get_link_color(colors: Colors) -> object:
        styles = from_components(HtmlPage, theme=LightTheme(colors=colors))
        return dict(styles)[":where(a)"]["color"]

    shades = ["#111", "#222", "#333"]
    assert get_link_color(Colors(primary=ColorRange(shades))) == "#222"
    assert get_link_color(Colors(primary=ColorRange(shades, text="#444"))) == "#444"


def test_defaults_for_other_themes_do_not_change() -> None:
    """Other themes combine them with their own colors, so they must stay the same."""
    assert Colors().primary.text == "#4ecdc4"
    assert CodeBlock().color == "#414549"
    assert CodeBlock().line_number_color == "#c2c2c2"
    assert CodeBlock().style is LudicLight


def test_theme_font_sizes() -> None:
    theme = FooTheme(fonts=Fonts(size=Size(10, "px")))

    assert theme.fonts.size == "10px"
    assert theme.fonts.primary == (
        "-apple-system, Segoe UI, Roboto, system-ui, Arial, sans-serif"
    )

    assert theme.fonts.size - 1 == "9px"
    assert theme.fonts.size + 5 == "15px"
    assert theme.fonts.size * 2 == "20px"

    assert theme.fonts.size + "2" == "10px"
    assert theme.fonts.size - "ab" == "10px"


def test_theme_sizes() -> None:
    theme = FooTheme(sizes=Sizes(m=SizeClamp(1, 1.2, 3)))

    assert theme.sizes.m == "clamp(1rem, 1rem + 1.2vw, 3rem)"

    assert theme.sizes.m - 0.1 == "clamp(0.9rem, 0.9rem + 1.1vw, 2.9rem)"
    assert theme.sizes.m + 0.5 == "clamp(1.5rem, 1.5rem + 1.7vw, 3.5rem)"
    assert theme.sizes.m * 0.2 == "clamp(0.2rem, 0.2rem + 0.24vw, 0.6rem)"

    assert theme.sizes.m + "2" == "clamp(1rem, 1rem + 1.2vw, 3rem)"
    assert theme.sizes.m - "ab" == "clamp(1rem, 1rem + 1.2vw, 3rem)"


def test_themes_switching() -> None:
    foo, bar = FooTheme(), BarTheme()

    set_default_theme(foo)
    assert get_default_theme() == foo
    set_default_theme(bar)
    assert get_default_theme() == bar


def test_theme_of_a_function_in_a_style_element() -> None:
    light, foo, bar = LightTheme(), FooTheme(), BarTheme()

    def create(**attrs: Any) -> style:
        return style(lambda theme: {"a": {"color": theme.name}}, **attrs)

    class Page(Component[str, GlobalAttrs]):
        @override
        def render(self) -> div:
            return div(create())

    # Nothing is set, so the default theme is used like in components
    set_default_theme(light)
    assert "color: light;" in create().to_html()
    assert "color: light;" in div(create()).to_html()
    assert "color: light;" in Page().to_html()
    assert create()["a"] == {"color": "light"}
    set_default_theme(bar)
    assert "color: bar;" in create().to_html()

    # The theme of the page and of the element itself are preferred, in this order
    assert "color: foo;" in foo.use(div(create())).to_html()
    assert "color: foo;" in foo.use(Page()).to_html()
    assert "color: foo;" in create(theme=foo).to_html()
    assert "color: foo;" in div(create(theme=foo)).to_html()


class ThemeName(Component[str, GlobalAttrs]):
    @override
    def render(self) -> div:
        names = style(lambda theme: {"b": {"color": theme.name}})
        return div(self.theme.name, names)


def get_themes(page: BaseElement) -> tuple[str, str]:
    """Get the theme of the styles in the head and of a component in the body."""
    styles, content = page.to_html().split("<body>")
    (inside,) = re.findall(r"<div>(\w+)<style>", content)
    assert f"color: {inside};" in content  # The function in the style has the same one
    name = "dark" if "color-scheme: dark" in styles else "light"
    return name, inside


def test_theme_of_a_page() -> None:
    light, dark = LightTheme(), DarkTheme()

    def page(**attrs: Any) -> HtmlPage:
        return HtmlPage(Head(**attrs), Body(ThemeName()))

    for default in (light, dark):
        set_default_theme(default)
        assert get_themes(page()) == (default.name, default.name)
        assert get_themes(page(theme=None)) == (default.name, default.name)
        for theme in (light, dark):
            assert get_themes(theme.use(page())) == (theme.name, theme.name)
            assert get_themes(theme.use(Blank(page()))) == (theme.name, theme.name)
            assert get_themes(page(theme=theme)) == (theme.name, theme.name)

    # The head keeps its own theme, everything else has the one of the page
    assert get_themes(light.use(page(theme=dark))) == ("dark", "light")
    # The theme of a part wins over both
    for part in (Body(light.use(ThemeName())), light.use(Body(ThemeName()))):
        assert get_themes(HtmlPage(Head(theme=dark), part)) == ("dark", "light")
        assert get_themes(dark.use(HtmlPage(Head(), part))) == ("dark", "light")
    # Also the theme of a style element
    names = style(lambda theme: {"b": {"color": theme.name}}, theme=light)
    assert "color: light;" in dark.use(div(names)).to_html()
    set_default_theme(light)
    page_of_parts = HtmlPage(dark.use(Head()), Body(ThemeName()))
    assert get_themes(page_of_parts) == ("dark", "light")


def test_theme_of_a_page_in_its_head() -> None:
    names = style(lambda theme: {"b": {"color": theme.name}})
    attrs: Any = {"load_styles": False}
    set_default_theme(LightTheme())

    page = HtmlPage(Head(names, theme=DarkTheme(), **attrs), Body())
    assert "color: dark;" in page.to_html()
    page = DarkTheme().use(HtmlPage(Head(names, **attrs), Body()))
    assert "color: dark;" in page.to_html()
    assert "color: light;" in HtmlPage(Head(names, **attrs), Body()).to_html()


def test_theme_of_a_page_does_not_stay_on_its_parts() -> None:
    light, dark = LightTheme(), DarkTheme()
    set_default_theme(light)
    plain, with_theme, content = Head(), Head(theme=dark), Body(ThemeName())
    pages: list[tuple[Callable[[], BaseElement], tuple[str, str]]] = [
        (lambda: dark.use(HtmlPage(plain, content)), ("dark", "dark")),
        (lambda: HtmlPage(plain, content), ("light", "light")),
        (lambda: HtmlPage(with_theme, content), ("dark", "dark")),
        (lambda: light.use(HtmlPage(with_theme, content)), ("dark", "light")),
    ]
    pages *= 5
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(lambda item: get_themes(item[0]()), pages))
    assert found == [expected for _, expected in pages]

    page = HtmlPage(with_theme, content)
    page.to_html()
    assert not (page.context or with_theme.context or content.context)


def test_element_theme_switching() -> None:
    foo = FooTheme()
    bar = BarTheme()

    set_default_theme(bar)

    class C1(Component[str, GlobalAttrs]):
        styles = style.use(
            lambda theme: {
                "#c1 a": {"color": theme.colors.warning},
            }
        )

        @override
        def render(self) -> div:
            return div(
                b("Hello, ", style={"color": self.theme.colors.secondary}),
                a(*self.children, href="https://example.com"),
                id="c1",
            )

    class C2(Component[str, GlobalAttrs]):
        styles = style.use(
            lambda theme: {
                "#c2 a": {"color": theme.colors.danger},
            }
        )

        @override
        def render(self) -> div:
            return div(
                foo.use(C1(*self.children)),
                id="c2",
                style={"background-color": self.theme.colors.primary},
            )

    assert C2("World").to_html() == (
        f'<div id="c2" style="background-color:{bar.colors.primary}">'
          '<div id="c1">'
            f'<b style="color:{foo.colors.secondary}">Hello, </b>'
            '<a href="https://example.com">World</a>'
          "</div>"
        "</div>"
    )  # fmt: skip
    assert style.from_components(C1, C2).to_html() == (
        '<style type="text/css">\n'
          f"#c1 a {{ color: {bar.colors.warning}; }}\n"
          f"#c2 a {{ color: {bar.colors.danger}; }}\n"
        "</style>"
    )  # fmt: skip

    set_default_theme(foo)

    assert style.from_components(C1, C2).to_html() == (
        '<style type="text/css">\n'
          f"#c1 a {{ color: {foo.colors.warning}; }}\n"
          f"#c2 a {{ color: {foo.colors.danger}; }}\n"
        "</style>"
    )  # fmt: skip


class Pixels(Size):
    """A size with other arguments than its base class."""

    def __new__(cls, *, pixels: int) -> Any:
        return super().__new__(cls, pixels, "px")


def _get_values(value: Any) -> Any:
    """Get the type, the text and all attributes of a style value or a theme."""
    if is_dataclass(value):
        return type(value), [_get_values(getattr(value, f.name)) for f in fields(value)]
    return type(value), value, getattr(value, "__dict__", None)


@pytest.mark.parametrize(
    "duplicate",
    [
        copy.copy,
        copy.deepcopy,
        *(
            lambda value, protocol=protocol: pickle.loads(pickle.dumps(value, protocol))  # noqa: S301
            for protocol in range(pickle.HIGHEST_PROTOCOL + 1)
        ),
    ],
)
@pytest.mark.parametrize(
    "value",
    [
        Color("#123456"),
        ColorRange(["#111", "#222", "#333"], 0),
        Size(1.234, "px"),
        SizeClamp(1, 2, 3, "em", "vh"),
        Pixels(pixels=5),
        LightTheme(),
        DarkTheme(measure=Size(5, "ch")),
    ],
    ids=lambda value: type(value).__name__,
)
def test_copy_and_pickle(value: Any, duplicate: Callable[[Any], Any]) -> None:
    assert _get_values(duplicate(value)) == _get_values(value)


def test_calculation_with_a_copied_size() -> None:
    assert copy.deepcopy(Size(1.5, "em")) * 2 == "3em"
    assert copy.deepcopy(SizeClamp(1, 2, 3)) + 1 == SizeClamp(1, 2, 3) + 1


def test_changed_deep_copy_of_a_theme() -> None:
    theme = LightTheme()
    changed = copy.deepcopy(theme)
    changed.colors.primary = Color("#123456")
    assert theme.colors.primary == LightTheme().colors.primary


@pytest.mark.parametrize("color", ["#0000ff", "#ff0000", "#00f", "#010000"])
def test_shades_are_colors(color: str) -> None:
    for shift in range(-20, 21):
        for shade in (Color(color).darken(shift), Color(color).lighten(shift)):
            assert re.fullmatch("#[0-9a-f]{6}", shade)
            assert shade.readable() in ("#fff", "#000")
