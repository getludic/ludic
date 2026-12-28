"""Plain elements in a page look like the catalog, and everything else is stronger."""

from typing import Any

import pytest

from ludic.base import BaseElement
from ludic.catalog import looks
from ludic.catalog.buttons import Button
from ludic.catalog.forms import Form, InputField
from ludic.catalog.layouts import Box, Center, Cluster, Stack
from ludic.catalog.navigation import NavBar
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.catalog.tables import Table, TableHead, TableRow
from ludic.html import (
    a,
    b,
    button,
    div,
    fieldset,
    form,
    h1,
    img,
    input,
    label,
    main,
    p,
    section,
    span,
    table,
    tbody,
    td,
    th,
    thead,
    tr,
)
from ludic.styles import format_styles
from ludic.styles.collect import from_components
from ludic.styles.themes import DarkTheme, LightTheme, Theme
from ludic.types import AnyChildren

from .cascade import Node, get_specificity, match, parse_declarations, parse_html

THEMES = [LightTheme(), DarkTheme()]
COMPONENTS: list[type[BaseElement]] = [
    HtmlPage,
    Box,
    Button,
    Center,
    Cluster,
    Form,
    InputField,
    NavBar,
    Stack,
    Table,
]


def get_rules(css: str) -> list[tuple[str, dict[str, str]]]:
    rules = []
    for line in css.splitlines():
        selector, _, declarations = line.partition(" { ")
        if not selector.startswith("@"):
            rules.append((selector, parse_declarations(declarations.rstrip(" }"))))
    return sorted(rules, key=lambda rule: get_specificity(rule[0]))


RULES = get_rules(format_styles(from_components(*COMPONENTS, theme=THEMES[0])))
SPACE = f"{THEMES[0].sizes.l} {THEMES[0].sizes.xxl}"
GAP = str(THEMES[0].sizes.xl)


def get_page(*children: AnyChildren) -> Node:
    page = HtmlPage(Head(load_styles=False), Body(*children))
    return parse_html(page.to_html())


def find(root: Node, tag: str, index: int = 0) -> Node:
    return [node for node in root.walk() if node.tag == tag][index]


def get_style(node: Node, name: str) -> str:
    """Get the value of a property, which is not inherited."""
    value = ""
    for selector, declarations in RULES:
        if name in declarations and match(node, selector):
            value = declarations[name]
    return parse_declarations(node.attrs.get("style", "")).get(name, value)


def get_inherited(node: Node | None, name: str) -> str:
    while node:
        if value := get_style(node, name):
            return value
        node = node.parent
    return ""


def get_space(node: Node) -> str:
    """Get the space around the content of the element, without the variables."""
    value = get_style(node, "padding")
    if value.startswith("var(--ludic-gutter"):
        return get_inherited(node, "--ludic-gutter")
    return value


@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: theme.name)
def test_rules_have_no_specificity(theme: Theme) -> None:
    rules: Any = looks.get_plain_elements(theme)
    assert len(rules) > 30
    for selector in (*rules, *looks.get_narrow_elements(theme)):
        assert isinstance(selector, str)
        before, colons, _ = selector.partition("::")
        assert get_specificity(selector) == (0, 0, 1 if colons else 0), selector
        # In parentheses, a browser would skip the whole rule
        assert before.count("(") == before.count(")") or not colons, selector
    assert "!important" not in str(rules)


def test_switch_does_not_leave_anything_behind() -> None:
    theme = LightTheme()
    off = theme.with_plain_elements(False)
    css = format_styles(from_components(*COMPONENTS, theme=off))
    assert ":where(table" not in css
    assert "--ludic" not in css
    assert "blockquote," not in css
    assert "img { width: 100%; }" in css
    assert "\nul { padding-inline-start: " in css
    [everything] = [x for x in css.splitlines() if x.startswith("* {")]
    assert "font-family" in everything
    assert "line-height" in everything
    assert theme.style_plain_elements is True


def test_switch_in_head() -> None:
    on, unset, off = (
        Head(style_plain_elements=value).to_html() for value in (True, None, False)
    )
    assert on == unset == Head().to_html()
    assert ":where(table)" in on
    assert ":where(table)" not in off

    without = LightTheme(style_plain_elements=False)
    assert Head(theme=without).to_html() == off
    assert Head(theme=without, style_plain_elements=None).to_html() == off
    assert Head(theme=without, style_plain_elements=True).to_html() == on
    both = Head(theme=LightTheme(), dark_theme=DarkTheme(), style_plain_elements=False)
    assert ":where(table)" not in both.to_html()


def test_theme_is_copied() -> None:
    theme = DarkTheme()
    off = theme.with_plain_elements(False)
    assert type(off) is DarkTheme
    assert off is not theme
    assert off.colors is theme.colors
    assert theme.with_plain_elements(True) is theme


@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: theme.name)
def test_same_values_as_in_the_catalog(theme: Theme) -> None:
    rules: dict[Any, Any] = {}
    for key, rule in from_components(*COMPONENTS, theme=theme).items():
        for selector in (key,) if isinstance(key, str) else key:
            rules.setdefault(selector, {}).update(rule)

    plain: Any = looks.get_plain_elements(theme)
    table_rule = rules[".table > table"]
    assert table_rule.items() >= plain[":where(table)"].items()
    assert table_rule["thead"] == plain[":where(thead)"]
    assert table_rule["tr td"] == plain[":where(th, td)"]
    assert rules[".btn"].items() >= looks.get_button(theme).items()


def test_mistakes_of_plain_pages() -> None:
    root = get_page(
        main(
            h1("Orders ", span("5")),
            p("Error: ", b("the date"), style={"color": "red"}),
            p("Second"),
        )
    )
    # The span has the font of the heading and the bold text the color of the error
    assert get_inherited(find(root, "span"), "font-family") == get_style(
        find(root, "h1"), "font-family"
    )
    assert get_inherited(find(root, "b"), "color") == "red"
    assert get_style(find(root, "p", 1), "margin-block-start") == GAP
    assert get_space(find(root, "main")) == SPACE


def test_space_is_only_once() -> None:
    root = get_page(main(section(p("One")), section(p("Two"))))
    assert get_style(find(root, "body"), "padding") == "0"
    assert get_style(find(root, "main"), "padding") == "0"
    assert get_space(find(root, "section")) == SPACE

    root = get_page(main(h1("Title"), section(p("One")), div(p("Two"))))
    assert get_space(find(root, "main")) == SPACE
    assert get_space(find(root, "section")) == "0"
    assert get_space(find(root, "div")) == "0"


def test_layouts_have_their_own_space() -> None:
    root = get_page(Center(Stack(h1("Title"), p("Text"))))
    center, stack = find(root, "div"), find(root, "div", 1)
    assert get_style(find(root, "body"), "padding") == "0"
    assert get_inherited(center, "--ludic-center") == ""
    assert get_space(stack) == "0"

    # With plain elements around, the space of the page is enough
    root = get_page(main(h1("Title"), Center(p("Text"))))
    assert get_space(find(root, "main")) == SPACE
    assert get_inherited(find(root, "div"), "--ludic-center") == "0px"


def test_nothing_changes_inside_of_components() -> None:
    root = get_page(
        div(div(span("One")), div(a("Two", href="#"), table()), class_="mine"),
        Cluster(p("One"), p("Two")),
    )
    for index in (1, 2):
        assert get_style(find(root, "div", index), "margin-block-start") in ("", "0")
        assert get_space(find(root, "div", index)) == "0"
    assert get_style(find(root, "table"), "margin-block-start") == ""
    assert get_style(find(root, "p", 1), "margin-block-start") == ""


def test_class_of_the_user_wins() -> None:
    root = get_page(main(table(class_="mine"), button("Save", class_="mine")))
    for tag, name in (("table", "inline-size"), ("button", "background-color")):
        node = find(root, tag)
        assert get_style(node, name)
        mine = ".mine"
        winner = max(
            [*(x for x, rule in RULES if name in rule and match(node, x)), mine],
            key=get_specificity,
        )
        assert winner == mine


def test_forms() -> None:
    root = get_page(
        main(
            form(
                label("Name ", input(name="name")),
                input(name="mail", aria_invalid="true"),
                span("Wrong"),
                label(input(name="many", aria_invalid="true")),
                span("Wrong too"),
                fieldset(input(type="checkbox", id="x"), label("Yes", for_="x")),
                input(type="submit", value="Save"),
            ),
            table(thead(tr(th("Name"))), tbody(tr(td("Ann")))),
        )
    )
    wrapping, _, choice = (find(root, "label", index) for index in range(3))
    assert get_style(wrapping, "display") == "block"
    assert get_style(wrapping, "margin-block-end") == "0"
    assert get_style(choice, "display") == ""
    # The next choice starts on a new line, so its box is not next to this label
    [after] = [x for x, rule in RULES if x.endswith("::after") and "content" in rule]
    assert match(choice, after.removesuffix("::after"))

    error = str(looks.get_error(THEMES[0])["color"])
    assert get_style(find(root, "span"), "color") == error
    assert get_style(find(root, "span", 1), "color") == error
    field, submit = find(root, "input"), find(root, "input", 4)
    assert get_style(field, "inline-size") == "100%"
    assert get_style(submit, "inline-size") == ""
    assert get_style(submit, "cursor") == "pointer"


def test_pictures_keep_their_size() -> None:
    root = get_page(
        main(
            img(src="ann.png", alt="Ann", width=32),
            a(img(src="logo.png", alt="Home"), href="/", class_="logo"),
        )
    )
    picture, logo = find(root, "img"), find(root, "img", 1)
    assert get_style(picture, "width") == ""
    assert get_style(picture, "max-inline-size") == "100%"
    assert get_style(logo, "max-inline-size") == THEMES[0].measure


def test_wide_tables_scroll_on_phones() -> None:
    [selector] = looks.get_narrow_elements(LightTheme())
    assert isinstance(selector, str)
    css = format_styles(from_components(HtmlPage, theme=LightTheme()))
    [media] = [line for line in css.splitlines() if line.startswith("@media")]
    assert selector in media
    root = get_page(main(table()), Table(TableHead("A"), TableRow("1")))
    assert match(find(root, "table"), selector)
    # The component has an element around that scrolls
    assert not match(find(root, "table", 1), selector)


def test_module_of_values_has_no_components() -> None:
    """Importing the pages must not add styles of other components to every page."""
    assert not [x for x in vars(looks).values() if hasattr(x, "styles")]
