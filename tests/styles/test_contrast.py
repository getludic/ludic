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
from ludic.catalog.lists import Item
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
from ludic.html import (
    a,
    b,
    blockquote,
    button,
    caption,
    code,
    dd,
    details,
    div,
    dl,
    dt,
    fieldset,
    figcaption,
    figure,
    footer,
    form,
    h1,
    h3,
    header,
    input,
    kbd,
    label,
    legend,
    li,
    mark,
    nav,
    option,
    p,
    pre,
    select,
    small,
    span,
    summary,
    table,
    tbody,
    td,
    textarea,
    th,
    thead,
    tr,
    ul,
)
from ludic.styles.collect import format_styles, from_components
from ludic.styles.themes import DarkTheme, LightTheme, Theme
from ludic.styles.types import Color
from ludic.types import AnyChildren

from .cascade import STATES, Node, Page, parse_css, parse_html

for module in pkgutil.iter_modules(ludic.catalog.__path__):
    import_module(f"ludic.catalog.{module.name}")

INLINE = {"b", "code", "span"}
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
    source = "@cache\ndef hello(name: str = 'x') -> int:\n    return 1  # text"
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
        CodeBlock(source),
        CodeBlock(source, language="python", label="hello.py", copy_button=True),
        Card(h3("Title"), Paragraph(*title)),
        Item("Text ", Link("link", to="#")),
        dl(dt("Text ", Link("link", to="#")), dd("Text ", Link("link", to="#"))),
        table(caption("Text ", Link("link", to="#"))),
        figure(figcaption("Text ", Link("link", to="#"))),
        label("Text ", Link("link", to="#")),
        Table(TableHead("Text"), TableRow(t"Text {Link('link', to='#')}")),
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
            InputField(label="Label", error="Text"),
            TextAreaField("Text", label="Label", placeholder="Placeholder"),
            SelectField(Option("Text", value="1"), label="Label"),
            ChoiceField(label="Label", name="x", choices=[("1", "Text")]),
        ),
        Loading(),
    ]


def get_plain_content() -> list[AnyChildren]:
    """Get elements without a class, which a page makes look like the catalog."""
    link = a("link", href="#")
    text = ("Text ", b("bold"), " ", link, " ", code("code"), kbd("K"), mark("mark"))
    return [
        h1("Title ", span("5"), small("small"), code("code")),
        p(*text),
        blockquote("Text ", link, code("code"), p(*text)),
        pre("text ", code("code")),
        table(
            thead(tr(th("Text ", link, code("code"), mark("mark")))),
            tbody(tr(td(*text, button("Button"), input(value="Text")))),
        ),
        form(
            label("Label ", input(value="Text", placeholder="Placeholder")),
            input(value="Text", aria_invalid="true"),
            p("Error ", b("bold")),
            textarea("Text", placeholder="Placeholder"),
            select(option("Text")),
            fieldset(legend("Text"), label(input(type="checkbox"), "Text")),
            input(type="submit", value="Button"),
            button("Button ", b("bold")),
        ),
        details(summary("Text"), p(*text)),
        nav(ul(li(link))),
    ]


def get_page(theme: Theme, state: str) -> Page:
    boxes = [["transparent"], [], ["invert"]]
    content = [*get_content(), *get_plain_content()]
    page = HtmlPage(
        Head(load_styles=False),
        Body(
            *content,
            *(Box(*content, classes=classes) for classes in boxes),
            Box(Box(*content), classes=["invert"]),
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

    assert count > 700
    assert failures == {}


def get_text(node: Node, without: Node) -> list[Node]:
    """Get the parts of the text of a block, without the given element and links."""
    result = [node] if node.text else []
    for child in node.children:
        if child is not without and child.tag in INLINE:
            result += get_text(child, without)
    return result


@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: theme.name)
def test_links_in_a_text_can_be_told_from_it(theme: Theme) -> None:
    """Color alone is not enough below 3:1, see the technique G183 of WCAG."""
    page, hover, focus = (get_page(theme, state) for state in ("", "hover", "focus"))
    failures = {}
    count = 0
    for node, hovered, focused in zip(
        page.root.walk(), hover.root.walk(), focus.root.walk(), strict=True
    ):
        block = node.parent
        while block and block.tag in INLINE:
            block = block.parent
        if node.tag != "a" or not block or not (texts := get_text(block, node)):
            continue
        count += 1
        color = page.text(node)
        ratio = min(contrast(color, page.text(text)) for text in texts)
        if ratio < 3 and not page.underline(node):
            failures[repr(node)] = round(ratio, 2)
        assert page.underline(node) == "1px"
        assert hover.underline(hovered) == focus.underline(focused) == "2px"

    assert failures == {}
    assert count > 80


def test_links_in_menus_are_not_underlined() -> None:
    link = Link("link", to="#")
    menu = ul(li(link))
    page = HtmlPage(
        Head(load_styles=False),
        Body(
            Navigation(NavItem("Item", to="#")),
            NavBar(link, menu),
            TableOfContents(H2("Title", id="title")),
            H2("Title", anchor=True),
            Card(Paragraph("Text"), to="#"),
            Paragraph("Text ", ButtonLink("Button", to="#")),
            nav(menu),
            header(menu),
            footer(Paragraph(link)),
            div(menu, role="navigation"),
            div(link),
            Paragraph(a("Not a link, only a target", id="target")),
        ),
    )
    css = format_styles(from_components(*catalog_components(), theme=LightTheme()))
    root = parse_html(page.to_html())
    links = [node for node in root.walk() if node.tag == "a"]
    assert len(links) == 13
    for link_node in links:
        assert not Page(root, parse_css(css)).underline(link_node), link_node


def test_a_class_can_turn_the_underline_off() -> None:
    page = HtmlPage(
        Head(load_styles=False),
        Body(
            Paragraph(a("link", href="#", class_="plain")),
            ul(li(a("link", href="#"))),
            Quote("Text", source_url="/"),
        ),
    )
    css = format_styles(from_components(*catalog_components(), theme=LightTheme()))
    root = parse_html(page.to_html())
    links = [node for node in root.walk() if node.tag == "a"]
    assert [Page(root, parse_css(css)).underline(link) for link in links] == ["1px"] * 3

    # In any order, also before the styles of Ludic
    for rule, expected in (
        (".plain { text-decoration: none; }", ["", "1px", "1px"]),
        ("body a { text-decoration: none; }", ["", "", ""]),
    ):
        result = Page(root, parse_css(f"{rule}\n{css}"))
        assert [result.underline(link) for link in links] == expected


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
