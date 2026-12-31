"""The values of a theme are CSS variables, the styles are the same for all."""

import re
import sys
import tracemalloc
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any

import pytest

from ludic.attrs import NoAttrs
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.components import Component
from ludic.html import style
from ludic.styles import format_styles, from_components, from_loaded
from ludic.styles.collect import (
    CachedStyles,
    _collect,
    collect_styles,
    get_loaded_components,
)
from ludic.styles.themes import (
    Buttons,
    CodeBlock,
    Colors,
    DarkTheme,
    Fonts,
    LightTheme,
    Theme,
)
from ludic.styles.types import Color, ColorRange, Size, SizeClamp
from ludic.styles.variables import name_values
from ludic.types import AnyChildren, Safe

BRAND = LightTheme(
    name="brand",
    colors=Colors(
        primary=ColorRange(["#5b21b6", "#7c3aed", "#ede9fe"]),
        light=Color("#f3e8ff"),
    ),
    fonts=Fonts(primary="'My Font', sans-serif"),
    buttons=Buttons(color=Color("#fff"), background_color=Color("#5b21b6")),
    measure=Size(50, "ch"),
    line_height=1.7,
)
THEMES = (LightTheme(), DarkTheme(), BRAND)


def with_values(components: Any, theme: Theme) -> str:
    """Write the values back into the CSS, as it was without variables."""
    named, variables = name_values(theme)
    css = format_styles(_collect(components, theme, named, variables))
    for name in sorted(variables.texts, key=len, reverse=True):
        css = css.replace(name, variables.texts[name])
    return css


@pytest.mark.parametrize(
    "theme",
    [*THEMES, *(theme.with_plain_elements(False) for theme in THEMES)],
    ids=lambda theme: f"{theme.name}-{theme.style_plain_elements}",
)
def test_the_catalog_has_the_same_values(theme: Theme) -> None:
    components = [x for x in get_loaded_components() if x.__module__[:5] == "ludic"]
    styles = collect_styles(components, theme)
    expected = format_styles(from_components(*components, theme=theme))
    assert with_values(components, theme) == expected
    for name in re.findall(r"var\(--ludic-([\w-]+)\)", styles.rules.css):
        assert name in styles.variables


@pytest.mark.parametrize("styled", [True, False])
def test_themes_of_the_catalog_differ_only_in_the_values(styled: bool) -> None:
    components = [x for x in get_loaded_components() if x.__module__[:5] == "ludic"]
    light, *others = (
        collect_styles(components, theme.with_plain_elements(styled))
        for theme in THEMES
    )
    for other in others:
        assert other.rules == light.rules
        changes = other.get_changes(light)
        assert changes and re.fullmatch(r":root \{ [^{}]* \}", changes)
        assert len(changes) < 2700
    assert light.get_changes(light) == ""


def test_names() -> None:
    values = from_loaded(theme=LightTheme())[(":root",)]
    names: Any = {
        "--ludic-measure": "70ch",
        "--ludic-line-height": "1.5",
        "--ludic-colors-primary": "#1f6f69",
        "--ludic-colors-primary-text": "#1f6f69",
        "--ludic-colors-line": "#e5e5e5",
        "--ludic-colors-text": "#2a2d30",
        "--ludic-colors-background": "#fff",
        "--ludic-sizes-m": "clamp(1rem, 1rem + 0.3vw, 1.16rem)",
        "--ludic-headers-h1-size": "clamp(1.8rem, 1.8rem + 0.9vw, 2.75rem)",
        "--ludic-layouts-sidebar-content-min-width": "60%",
        "--ludic-code-background-color": "#f2f2f2",
    }
    assert values.items() >= names.items()
    assert "--ludic-name" not in values


def collect(
    get_styles: Callable[[Any], Any], theme: Theme | None = None
) -> CachedStyles:
    cls: Any = type("Own", (), {"styles": style.use(get_styles)})
    return collect_styles([cls], theme or LightTheme())


def get_css(get_styles: Callable[[Any], Any], theme: Theme | None = None) -> str:
    return collect(get_styles, theme).rules.css


@pytest.mark.parametrize(
    ("get_value", "expected"),
    [
        (lambda theme: theme.colors.dark, "var(--ludic-colors-dark)"),
        (lambda theme: str(theme.colors.dark), "var(--ludic-colors-dark)"),
        (
            lambda theme: f"1px solid {theme.colors.dark}",
            "1px solid var(--ludic-colors-dark)",
        ),
        (
            lambda theme: t"1px solid {theme.colors.dark}",
            "1px solid var(--ludic-colors-dark)",
        ),
        (
            lambda theme: t"{t'{theme.borders.thin}'} solid",
            "var(--ludic-borders-thin) solid",
        ),
        (lambda theme: theme.sizes.m * 2, "calc(var(--ludic-sizes-m) * 2)"),
        (lambda theme: theme.sizes.m * 2 * 0.25, "calc(var(--ludic-sizes-m) * 0.5)"),
        (
            lambda theme: f"0 {theme.sizes.m * -1}",
            "0 calc(var(--ludic-sizes-m) * -1)",
        ),
        (
            lambda theme: theme.colors.primary.darken(1).readable(),
            "var(--ludic-colors-primary-darken-1-readable)",
        ),
        (lambda theme: theme.line_height, "var(--ludic-line-height)"),
        (
            lambda theme: f"{theme.layouts.frame.numerator}/2",
            "var(--ludic-layouts-frame-numerator)/2",
        ),
        (
            lambda theme: Safe(f"{theme.colors.dark} !important"),
            "var(--ludic-colors-dark) !important",
        ),
        # Python computes with the values
        (lambda theme: theme.measure + 10, "80ch"),
        (lambda theme: theme.measure - 10, "60ch"),
        (lambda theme: theme.layouts.switcher.limit + 1, "5"),
        (lambda theme: theme.line_height * 2, "3.0"),
        (lambda theme: f"{theme.line_height:.3f}", "1.500"),
        (lambda theme: f"{theme.layouts.grid.cell_size.value:.0f}px", "250px"),
        (lambda theme: f"rgb{theme.colors.white.rgb}", "rgb(255, 255, 255)"),
        (lambda theme: "a" if theme.colors.white == "#fff" else "b", "a"),
        (lambda theme: "a" if isinstance(theme.colors.info, ColorRange) else "b", "a"),
        (lambda theme: "a" if type(theme.color_scheme) is bool else "b", "b"),
        (lambda theme: "#" + theme.colors.dark[1:], "#2a2d30"),
        (lambda theme: str(theme.colors.dark).lstrip("#"), "2a2d30"),
        (lambda theme: theme.colors.dark.replace("#", "%23"), "%232a2d30"),
        (lambda theme: " ".join([theme.borders.thin, "0"]), "0.1rem 0"),
        (lambda theme: "%s 0" % theme.measure, "70ch 0"),  # noqa: UP031
        # A variable is a whole value
        (lambda theme: f"{theme.colors.dark}80", "#2a2d3080"),
        (lambda theme: f"-{theme.borders.thin}", "-0.1rem"),
        (lambda theme: f"{theme.layouts.switcher.limit}px", "4px"),
        (
            lambda theme: f"url(\"data:,%3Cpath fill='{theme.colors.dark}'/%3E\")",
            "url(\"data:,%3Cpath fill='#2a2d30'/%3E\")",
        ),
        (lambda theme: f"url({theme.colors.dark})", "url(#2a2d30)"),
    ],
)  # fmt: skip
def test_values(get_value: Any, expected: str) -> None:
    css = get_css(lambda theme: {".a": {"color": get_value(theme)}})
    assert css == f".a {{ color: {expected}; }}"


@pytest.mark.parametrize(
    ("get_styles", "expected"),
    [
        (
            lambda theme: {
                f"@media (max-width: {theme.measure * 2})": {
                    f".a:nth-child({theme.layouts.switcher.limit})": {
                        "width": theme.measure
                    }
                }
            },
            "@media (max-width: 140ch) "
            "{ .a:nth-child(4) { width: var(--ludic-measure); } }",
        ),
        (
            lambda theme: {(f".{theme.layouts.cover.element}", "b"): {"top": 0}},
            ".h1 { top: 0; }\nb { top: 0; }",
        ),
        (
            lambda theme: {".a": {f"&.{theme.color_scheme}": {"top": 0}}},
            ".a.light { top: 0; }",
        ),
        (
            lambda theme: {"@page": {"margin": theme.sizes.m * 2}},
            "@page { margin: clamp(2rem, 2rem + 0.6vw, 2.32rem); }",
        ),
        (
            lambda theme: {"@font-face": {"font-family": f"{theme.fonts.monospace}"}},
            "@font-face { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, "
            "monospace; }",
        ),
        (
            lambda theme: {"@keyframes x": {"to": {"color": theme.colors.dark}}},
            "@keyframes x { to { color: var(--ludic-colors-dark); } }",
        ),
        (
            lambda theme: {"dialog::backdrop": {"background": theme.colors.dark}},
            "dialog::backdrop { background: #2a2d30; }",
        ),
    ],
)
def test_places_without_variables(get_styles: Any, expected: str) -> None:
    assert get_css(get_styles) == expected


@dataclass
class OwnTheme(LightTheme):
    a_b: str = "1px"
    a: Any = field(default_factory=lambda: {"b": "2px", "c": Color("#123")})
    bad: str = "red; } * { color: red"
    empty: str = ""
    keyword: str = "inherit"
    exact: Size = field(default_factory=lambda: Size(1.004))
    pixels: Size = field(default_factory=lambda: Size(1.4, "px"))

    @property
    def brand(self) -> Color:
        return self.colors.primary.darken(1)


def test_own_themes() -> None:
    def get_value(get: Any) -> str:
        styles = collect(lambda theme: {"a": {"--x": get(theme)}}, OwnTheme())
        return styles.rules.css[len("a { --x: ") : -len("; }")]

    assert get_value(lambda t: t.a["c"]) == "var(--ludic-a-c)"
    assert get_value(lambda t: t.brand) == "var(--ludic-colors-primary-darken-1)"
    # Two values cannot have one name
    assert get_value(lambda t: t.a_b) == "var(--ludic-a-b)"
    assert get_value(lambda t: t.a["b"]) == "2px"
    # They would mean something else in a variable
    assert get_value(lambda t: t.keyword) == "inherit"
    assert get_value(lambda t: t.empty) == ""
    assert "}" not in get_value(lambda t: t.bad)
    # The text is rounded, so CSS would compute with another number
    assert get_value(lambda t: t.exact * 100) == "100.4rem"
    assert get_value(lambda t: t.pixels * 10) == "14px"
    assert get_value(lambda t: t.exact) == "var(--ludic-exact)"
    assert "bad" not in collect(lambda _: {}, OwnTheme()).variables


def test_theme_is_not_changed() -> None:
    theme = OwnTheme()
    values = str(theme)
    collect(lambda theme: {"a": {"color": theme.colors.primary.darken(1)}}, theme)
    assert str(theme) == values
    assert theme == OwnTheme()
    assert f"{theme.colors.primary}" == "#1f6f69"
    assert type(theme.colors.primary) is ColorRange


def test_components_read_values_from_their_theme() -> None:
    seen: list[str] = []

    class Reader(Component[AnyChildren, NoAttrs]):
        def render(self) -> style[Any]:
            seen.append(f"{self.theme.colors.dark} {self.theme.sizes.m * 2}")
            return style({"a": {"top": "0"}})

    HtmlPage(Head(theme=DarkTheme()), Body(Reader())).to_html()
    assert seen == ["#cab8a5 clamp(2rem, 2rem + 0.6vw, 2.32rem)"]


def get_changes(get_styles: Any) -> str | None:
    light, dark = (collect(get_styles, theme) for theme in (LightTheme(), DarkTheme()))
    changes = dark.get_changes(light)
    return changes and changes.partition("\n")[2]


def test_other_rules_have_the_same_order_as_in_complete_styles() -> None:
    def get_styles(theme: Any) -> Any:
        is_dark = theme.color_scheme == "dark"
        return {
            ".first": {"color": theme.colors.dark},
            ".other": {"color": "red" if is_dark else "blue"},
            **({".added": {"top": 0}} if is_dark else {}),
            # It is stronger than the one above and has to stay so
            ".last": {"color": "green"},
        }

    assert get_changes(get_styles) == (
        ".other { color: red; }\n.added { top: 0; }\n.last { color: green; }"
    )


@pytest.mark.parametrize(
    "get_styles",
    [
        lambda is_dark: {} if is_dark else {"b": {"top": 0}},
        lambda is_dark: {"b": {"color": "red"} if is_dark else {"top": 0}},
        lambda is_dark: {"@media print": {} if is_dark else {"b": {"top": 0}}},
    ],
)
def test_rules_that_are_only_in_the_base_need_complete_styles(get_styles: Any) -> None:
    def get_all(theme: Any) -> Any:
        return {"a": {"top": 1}, **get_styles(theme.color_scheme == "dark")}

    light, dark = (collect(get_all, theme) for theme in (LightTheme(), DarkTheme()))
    assert dark.get_changes(light) is None


def test_colors_nearly_black() -> None:
    for text in ("#010100", "#020000", "#000002", "#010101", "#000"):
        color = Color(text)
        assert color.darken(1).rgb <= (2, 2, 2)
        assert max(color.lighten(1).rgb) < 40


def test_memory_of_themes_created_in_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    cache: list[Any] = []
    monkeypatch.setattr("ludic.styles.collect.GLOBAL_STYLES_CACHE", cache)

    def load(number: int) -> int:
        color = Color(f"#{0x405060 + number:06x}")
        theme = LightTheme(name=f"customer-{number}", colors=Colors(primary=color))
        return len(from_loaded(cache=True, theme=theme).css)

    load(0)
    tracemalloc.start()
    try:
        for number in range(1, 200):
            load(number)
        size, _ = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert len(cache) == 64
    # It depends on the number of components that other tests have loaded
    assert size / len(cache) < 40_000
    assert sys.getrefcount(cache[0].styles.rules) > 64


def test_sizes_are_exact_with_other_units() -> None:
    theme = replace(LightTheme(), measure=SizeClamp(10, 5, 90, "px"))
    css = get_css(lambda theme: {"a": {"width": theme.measure * 2}}, theme)
    assert css == "a { width: calc(var(--ludic-measure) * 2); }"
    code = CodeBlock(font_size=Size(0.333))
    css = get_css(
        lambda theme: {"a": {"width": theme.code.font_size * 3}}, LightTheme(code=code)
    )
    assert css == "a { width: 1rem; }"
