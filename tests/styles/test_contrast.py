"""The text of the catalog must be readable on its background in both themes."""

import pkgutil
from importlib import import_module
from itertools import product
from typing import Any

import pytest

import ludic.catalog
from ludic.base import BaseElement
from ludic.catalog.buttons import (
    Button,
    ButtonDanger,
    ButtonInfo,
    ButtonLink,
    ButtonPrimary,
    ButtonSecondary,
    ButtonSuccess,
    ButtonWarning,
)
from ludic.catalog.cards import Card
from ludic.catalog.forms import (
    ChoiceField,
    Form,
    InputField,
    Option,
    SelectField,
    TextAreaField,
)
from ludic.catalog.headers import H1, H2, H3, H4
from ludic.catalog.items import Pairs
from ludic.catalog.layouts import Box
from ludic.catalog.loaders import Loading
from ludic.catalog.messages import (
    Message,
    MessageDanger,
    MessageInfo,
    MessageSuccess,
    MessageWarning,
    Title,
)
from ludic.catalog.navigation import (
    NavBar,
    NavHeader,
    Navigation,
    NavItem,
    NavSection,
    TableOfContents,
)
from ludic.catalog.pages import Body, ColorSchemeToggle, Head, HtmlPage
from ludic.catalog.quotes import Quote
from ludic.catalog.tables import Table, TableHead, TableRow
from ludic.catalog.tabs import Tab, Tabs
from ludic.catalog.typography import Code, CodeBlock, Link, Paragraph
from ludic.components import COMPONENT_REGISTRY
from ludic.html import b, h3
from ludic.styles.collect import format_styles, from_components
from ludic.styles.themes import DarkTheme, LightTheme, Theme
from ludic.styles.types import Color
from ludic.types import AnyChildren

from .cascade import STATES, Page, parse_css, parse_html

for module in pkgutil.iter_modules(ludic.catalog.__path__):
    import_module(f"ludic.catalog.{module.name}")

THEMES = [LightTheme(), DarkTheme()]
HOVER = "linear-gradient(rgb(0 0 0 / 10%), rgb(0 0 0 / 10%))"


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


def catalog_components() -> list[type[BaseElement]]:
    return [
        component
        for registered in COMPONENT_REGISTRY.values()
        for component in registered
        if component.__module__.startswith("ludic.catalog.")
    ]


def catalog_styles(theme: Theme) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    styles: Any = from_components(*catalog_components(), theme=theme)
    for key, rule in styles.items():
        for selector in (key,) if isinstance(key, str) else key:
            result.setdefault(selector, {}).update(rule)
    return result


def get_content() -> list[AnyChildren]:
    """Get the components of the catalog with a text."""
    code = "@cache\ndef hello(name: str = 'x') -> int:\n    return 1  # text"
    title = ("Title ", b("bold"), " ", Link("link", to="#"), " ", Code("code"))
    messages = (Message, MessageSuccess, MessageInfo, MessageWarning, MessageDanger)
    buttons = (ButtonPrimary, ButtonSecondary, ButtonSuccess, ButtonInfo)
    return [
        Paragraph("Text ", b("bold"), " ", Link("link", to="#"), " ", Code("code")),
        *(create("Title", anchor=True) for create in (H1, H2, H3, H4)),
        Quote("Text ", Link("link", to="#"), Code("code"), source_url="/"),
        *(create(Title(*title), *title) for create in messages),
        *(create("Button") for create in (Button, *buttons)),
        *(create("Button") for create in (ButtonWarning, ButtonDanger)),
        ButtonLink("Button", to="#"),
        CodeBlock(code),
        CodeBlock(code, language="python", label="hello.py", copy_button=True),
        Card(h3("Title"), *title),
        Card(h3("Title"), "Text", to="#"),
        Table(TableHead("Name", Link("link", to="#")), TableRow("Text", "Text")),
        Tabs(Tab("Text", label="One"), Tab("Text", label="Two")),
        Pairs(items=[("name", "Text")]),
        Navigation(
            NavSection(NavHeader("Title"), NavItem("Item", to="#")),
            NavItem("Item", to="#"),
            NavItem("Active", to="#", active=True),
        ),
        NavBar(Link("link", to="#"), ColorSchemeToggle()),
        TableOfContents(H2("Title", id="title"), label="Title"),
        Form(
            InputField(label="Label", value="Text", placeholder="Placeholder"),
            TextAreaField("Text", label="Label", placeholder="Placeholder"),
            SelectField(Option("Text", value="1"), label="Label"),
            ChoiceField(label="Label", name="x", choices=[("1", "Text")]),
        ),
        Loading(),
    ]


def get_page(theme: Theme, state: str) -> Page:
    boxes = [["transparent"], [], ["invert"]]
    page = HtmlPage(
        Head(load_styles=False),
        Body(
            *get_content(),
            *(Box(*get_content(), classes=classes) for classes in boxes),
            Box(Box(*get_content()), classes=["invert"]),
        ),
    )
    css = format_styles(from_components(*catalog_components(), theme=theme))
    return Page(parse_html(theme.use(page).to_html()), parse_css(css), state)


@pytest.mark.parametrize("state", ["", "hover", "focus"])
@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: theme.name)
def test_catalog_contrast(theme: Theme, state: str) -> None:
    page = get_page(theme, state)
    failures = {}
    count = 0
    for node in page.root.walk():
        if node.text and node.tag not in ("root", "title", "script"):
            count += 1
            ratio = contrast(page.text(node), page.background(node))
            if ratio < 4.5:
                failures[repr(node)] = round(ratio, 2)

    assert count > 400
    assert failures == {}


@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: theme.name)
def test_highlighted_code_contrast(theme: Theme) -> None:
    assert not isinstance(theme.code.style, str)
    failures = {}
    for token, token_style in theme.code.style:
        text = Color(f"#{token_style['color'] or theme.code.color.lstrip('#')}")
        background = Color(token_style["bgcolor"] or theme.code.background_color)
        if (ratio := contrast(text.rgb, background.rgb)) < 4.5:
            failures[str(token)] = round(ratio, 2)
    assert failures == {}


def test_all_colors_of_the_catalog_are_checked() -> None:
    """A component with a new color must be added to ``get_content``."""
    css = format_styles(from_components(*catalog_components(), theme=DarkTheme()))
    selectors = {selector for selector, style in parse_css(css) if "color" in style}
    used = set[str]().union(*(get_page(DarkTheme(), s).used for s in ("", *STATES)))
    assert selectors - used == set()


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
