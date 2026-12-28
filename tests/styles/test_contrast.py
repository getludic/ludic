"""The text of the catalog must be readable on its background in both themes."""

import pkgutil
from importlib import import_module
from itertools import product
from typing import Any

import pytest

import ludic.catalog
from ludic.components import COMPONENT_REGISTRY
from ludic.styles.collect import from_components
from ludic.styles.themes import DarkTheme, LightTheme, Theme
from ludic.styles.types import Color

for module in pkgutil.iter_modules(ludic.catalog.__path__):
    import_module(f"ludic.catalog.{module.name}")

THEMES = [LightTheme(), DarkTheme()]
HOVER = "linear-gradient(rgb(0 0 0 / 10%), rgb(0 0 0 / 10%))"

# These use the colors of the theme as they are and need a different palette.
KNOWN_FAILURES = {
    ("light", "a"),
    ("light", "a.anchor"),
    ("dark", "a.anchor"),
    ("light", ".code-block > .code-block-label"),
    ("dark", ".code"),
    ("dark", "nav.navigation .active .btn"),
}


def luminance(rgb: tuple[float, ...]) -> float:
    channels = [value / 255 for value in rgb]
    red, green, blue = (
        value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        for value in channels
    )
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(text: tuple[float, ...], background: tuple[float, ...]) -> float:
    darker, lighter = sorted((luminance(text), luminance(background)))
    return (lighter + 0.05) / (darker + 0.05)


def catalog_styles(theme: Theme) -> dict[str, dict[str, Any]]:
    components = [
        component
        for registered in COMPONENT_REGISTRY.values()
        for component in registered
        if component.__module__.startswith("ludic.catalog.")
    ]
    result: dict[str, dict[str, Any]] = {}
    styles: Any = from_components(*components, theme=theme)
    for key, rule in styles.items():
        for selector in (key,) if isinstance(key, str) else key:
            result.setdefault(selector, {}).update(rule)
    return result


def text_pairs() -> list[tuple[str, str, Color, Color]]:
    """Find the text colors and what is behind them, which is the page by default."""
    return [
        (theme.name, selector, color, background)
        for theme in THEMES
        for selector, rule in catalog_styles(theme).items()
        if isinstance(color := rule.get("color"), Color)
        and isinstance(
            background := rule.get("background-color", theme.colors.white), Color
        )
    ]


def test_text_pairs_are_found() -> None:
    assert len(text_pairs()) > 40
    assert {(name, selector) for name, selector, *_ in text_pairs()} >= KNOWN_FAILURES


@pytest.mark.parametrize(
    ("theme", "selector", "color", "background"),
    [pytest.param(*pair, id=f"{pair[0]} {pair[1]}") for pair in text_pairs()],
)
def test_catalog_contrast(
    theme: str, selector: str, color: Color, background: Color
) -> None:
    ratio = contrast(color.rgb, background.rgb)
    # If a known failure is fixed, remove it from the list.
    assert (ratio < 4.5) == ((theme, selector) in KNOWN_FAILURES), f"{ratio:.2f}:1"


@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: theme.name)
def test_button_contrast_on_hover(theme: Theme) -> None:
    styles = catalog_styles(theme)
    for state in (".btn:hover", ".btn:focus"):
        assert styles[state]["background-image"] == HOVER
        assert "filter" not in styles[state]

    buttons = {
        name: rule
        for name, rule in styles.items()
        if name.endswith(".btn") or name.startswith(".btn.")
        if "color" in rule and "background-color" in rule and "nav" not in name
    }
    assert len(buttons) == 9
    # A plain button has a darker background than a link that looks like a button.
    buttons[":not(a).btn"] = styles[".btn"] | styles[":not(a).btn"]

    for name, rule in buttons.items():
        background = tuple(value * 0.9 for value in Color(rule["background-color"]).rgb)
        assert contrast(Color(rule["color"]).rgb, background) >= 4.5, name


def test_readable_text_has_enough_contrast_on_any_color() -> None:
    for red, green, blue in product(range(0, 256, 5), repeat=3):
        color = Color(f"#{red:02x}{green:02x}{blue:02x}")
        text = color.readable()
        assert text in ("#000", "#fff")
        assert contrast(text.rgb, color.rgb) >= 4.5, color


def test_readable_prefers_white() -> None:
    # Both pass on this red, white by 4.55:1 and black by 4.62:1.
    assert Color("#e32929").readable() == "#fff"


@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: theme.name)
def test_focused_field_is_visible(theme: Theme) -> None:
    styles = catalog_styles(theme)
    for name in ("input", "textarea", "select"):
        rule = styles[f".form-field {name}:focus-visible"]
        color = Color(rule["border-color"])
        assert rule["outline"] == f"{theme.borders.thin} solid {color}"
        # The field and the page are white, a box is light
        for background in (theme.colors.white, theme.colors.light):
            assert contrast(color.rgb, background.rgb) >= 3
        assert "outline" not in styles.get(f".form-field {name}:focus", {})
