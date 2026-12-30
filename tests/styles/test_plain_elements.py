"""Plain elements in a page look like the catalog, and everything else is stronger."""

import re
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from itertools import pairwise
from typing import Any, cast

import pytest

from ludic.base import BaseElement
from ludic.catalog import shared
from ludic.catalog.buttons import Button, ButtonLink
from ludic.catalog.cards import Card
from ludic.catalog.forms import Form, InputField
from ludic.catalog.layouts import (
    Band,
    Box,
    Center,
    Cluster,
    Cover,
    Grid,
    Hero,
    Reel,
    Sidebar,
    Stack,
    Switcher,
    WithSidebar,
)
from ludic.catalog.messages import Message
from ludic.catalog.navigation import NavBar, Pagination
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.catalog.quotes import Quote
from ludic.catalog.stats import Stat
from ludic.catalog.tables import Table, TableHead, TableRow
from ludic.catalog.tabs import Tabs
from ludic.components import COMPONENT_REGISTRY, Blank, Component
from ludic.contexts import format_css_name
from ludic.html import (
    a,
    article,
    b,
    blockquote,
    button,
    dd,
    div,
    dl,
    dt,
    fieldset,
    figcaption,
    figure,
    footer,
    form,
    h1,
    h2,
    h3,
    header,
    img,
    input,
    label,
    li,
    main,
    meter,
    nav,
    output,
    p,
    pre,
    progress,
    script,
    section,
    select,
    small,
    span,
    style,
    svg,
    table,
    tbody,
    td,
    textarea,
    th,
    thead,
    tr,
    ul,
)
from ludic.styles import format_styles
from ludic.styles.collect import collect_styles, from_components
from ludic.styles.own_layouts import (
    _MAX_CACHED,
    OWN_LAYOUTS,
    _find_layouts,
    find_layouts,
)
from ludic.styles.themes import DarkTheme, Headers, LightTheme, Theme
from ludic.types import AnyChildren, Safe

from .cascade import (
    Node,
    get_parts,
    get_specificity,
    match,
    parse_declarations,
    parse_html,
    split_list,
    split_selector,
)

THEMES = [LightTheme(), DarkTheme()]
COMPONENTS: list[type[BaseElement]] = [
    HtmlPage,
    Band,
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
            rule = parse_declarations(declarations.rstrip(" }"))
            if margin := rule.get("margin"):
                sides = "margin-block-start", "margin-inline-start", "margin-inline-end"
                rule = dict.fromkeys(sides, margin) | rule
            rules.append((selector, rule))
    return sorted(rules, key=lambda rule: get_specificity(rule[0]))


RULES = get_rules(format_styles(from_components(*COMPONENTS, theme=THEMES[0])))
SIZES = THEMES[0].sizes
SPACE = f"{SIZES.m} {shared.get_edge(THEMES[0])}"
MAIN_SPACE = f"{SIZES.xxl} {shared.get_side(SIZES.xxl)} {SIZES.xxxxl}"
GAP = str(THEMES[0].sizes.xl)
TEXT_GAP = str(THEMES[0].sizes.m)  # Before a paragraph and after a heading
LIMIT = "max-inline-size"
FILLED = str(THEMES[0].colors.primary)


@contextmanager
def component(styles: Any) -> Generator[type[BaseElement]]:
    """Define a component of an application with the styles."""
    name = "OwnLayout"
    try:
        yield type(name, (Component,), {"styles": styles, "__module__": __name__})
    finally:
        COMPONENT_REGISTRY.pop(name, None)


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


def get_inherited_name(value: str) -> tuple[str, str]:
    """Get the name of the variable and the value without it."""
    found = re.fullmatch(r"var\((--[\w-]+), (.*)\)", value)
    assert found, value
    return found[1], found[2]


def get_value(node: Node, name: str) -> str:
    """Get the value of a property, with the values of variables in it."""
    value = get_style(node, name)
    while found := re.fullmatch(r"var\((--[\w-]+)(?:, (.*))?\)", value):
        value = get_inherited(node, found[1])
        if value in ("", "initial"):
            value = found[2] or ""
    if found := re.fullmatch(r"(min|max)\((.+), (var\(.+\))\)", value):
        # The second one is the larger one, unless a component sets it to 0
        name, other = get_inherited_name(found[3])
        second = get_inherited(node, name) or other
        is_first = (second == "0px") == (found[1] == "max") or second == found[2]
        return found[2] if is_first else second
    return value


def get_space(node: Node) -> str:
    """Get the space around the content of the element."""
    return get_value(node, "padding")


def get_gap(node: Node) -> str:
    return get_value(node, "margin-block-start")


def get_selectors(theme: Theme) -> Iterator[str]:
    for rules in (
        shared.get_plain_elements(theme),
        shared.get_narrow_elements(theme),
        shared.get_printed_elements(),
    ):
        for key, rule in rules.items():
            if str(key).startswith(("@property", "@keyframes")):
                continue
            elif str(key).startswith("@"):
                yield from map(str, rule)
            else:
                yield from (key,) if isinstance(key, str) else key


def find_parents_with_has(selector: str) -> Iterator[str]:
    """Find ``X:has(...)`` with a child or another descendant after it."""
    parts = split_selector(selector)
    for (_, compound), (combinator, child) in pairwise(parts):
        is_parent = combinator in (" ", ">") and not child.startswith("::")
        if ":has(" in compound and is_parent:
            yield compound
    for _, compound in parts:
        for part, args in get_parts(compound):
            if part["pseudo"] in ("where", "not"):
                for item in split_list(args):
                    yield from find_parents_with_has(item)


def test_no_parent_has_a_condition_for_its_children() -> None:
    """With ``X:has(...) > *``, a list of 3,000 elements would take seconds."""
    assert [*find_parents_with_has(":where(a, b:has(> i)) > * + *")]
    assert [*find_parents_with_has("p:not(b:where(:has(i)) *)")]
    assert not [*find_parents_with_has("a > b:has(> i) + p")]
    for selector in get_selectors(LightTheme()):
        # Only for the few buttons that send a form, and measured with 3,000 of them
        if not selector.endswith(shared.SUBMIT):
            assert not [*find_parents_with_has(selector)], selector


def test_selectors_are_short() -> None:
    """They are in every page, and people read them in the tools of their browser."""
    theme = LightTheme()
    rules = {**shared._get_page_space(theme), **shared._get_spaces(theme)}
    keys = [y for x in rules for y in ((x,) if isinstance(x, str) else x)]
    assert max(len(x) for x in keys) < 350


def test_no_condition_is_inside_of_another() -> None:
    """Browsers skip the whole rule with ``:has(:has(...))``."""

    def find_nested(selector: str, is_inside: bool = False) -> Iterator[str]:
        for _, compound in split_selector(selector):
            for part, args in get_parts(compound):
                is_has = part["pseudo"] == "has"
                if is_has and is_inside:
                    yield compound
                for item in split_list(args) if args else ():
                    yield from find_nested(item, is_inside or is_has)

    assert [*find_nested("a:has(> b:not(:has(i)))")]
    for selector in get_selectors(LightTheme()):
        assert not [*find_nested(selector)], selector


@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: theme.name)
def test_rules_have_no_specificity(theme: Theme) -> None:
    rules: Any = shared.get_plain_elements(theme)
    assert len(rules) > 30
    for selector in get_selectors(theme):
        before, colons, _ = selector.partition("::")
        assert get_specificity(selector) == (0, 0, 1 if colons else 0), selector
        # In parentheses, a browser would skip the whole rule
        assert before.count("(") == before.count(")") or not colons, selector
    assert "!important" not in str(rules)


def test_switch_does_not_leave_anything_behind() -> None:
    theme = LightTheme()
    off = theme.with_plain_elements(False)
    css = format_styles(from_components(*COMPONENTS, theme=off))
    assert "\n:where(table" not in css
    assert "--ludic" not in re.sub(r"\n\.compact \{.*", "", css)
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
    assert "\n:where(table)" in on
    assert "\n:where(table)" not in off

    without = LightTheme(style_plain_elements=False)
    assert Head(theme=without).to_html() == off
    assert Head(theme=without, style_plain_elements=None).to_html() == off
    assert Head(theme=without, style_plain_elements=True).to_html() == on
    both = Head(theme=LightTheme(), dark_theme=DarkTheme(), style_plain_elements=False)
    assert "\n:where(table)" not in both.to_html()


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

    plain: Any = shared.get_plain_elements(theme)
    for of_component, of_plain in (
        (shared.get_tables(theme, ".table "), shared.get_tables(theme)),
        (shared.get_fields(theme, ".form-field "), shared.get_fields(theme)),
    ):
        for old, new in zip(of_component.items(), of_plain.items(), strict=True):
            if not str(old[0]).startswith("@"):
                assert rules[old[0]] == old[1] == new[1] == plain[new[0]]
    assert rules[".btn"].items() >= shared.get_button(theme).items()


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
    assert get_gap(find(root, "p", 1)) == TEXT_GAP
    assert get_space(find(root, "main")) == MAIN_SPACE


def test_space_is_only_once() -> None:
    root = get_page(main(section(p("One")), section(p("Two"))))
    assert get_style(find(root, "body"), "padding") == "0"
    assert get_space(find(root, "main")) == MAIN_SPACE
    assert get_space(find(root, "section")) == "0"
    assert get_gap(find(root, "section", 1)) == str(THEMES[0].sizes.xxxl * 1.25)

    root = get_page(main(h1("Title"), section(p("One")), div(p("Two"))))
    assert get_space(find(root, "main")) == MAIN_SPACE
    assert get_space(find(root, "section")) == "0"
    assert get_space(find(root, "div")) == "0"


def test_space_around_the_frame_of_an_administration() -> None:
    def get_main(*children: Any, **attrs: Any) -> str:
        return get_space(find(get_page(main(WithSidebar(*children, **attrs))), "main"))

    side, content = Sidebar(p("Menu")), div(h1("Orders"), Table(TableHead("A")))
    assert get_main(side, content) == get_main(content, side) == MAIN_SPACE
    assert get_main(side, Stack(p("x")), side_width="14rem") == MAIN_SPACE
    assert get_main(side, Box("x", padding="l"), gap="l", align="start") == MAIN_SPACE
    assert get_main(side, Center(h1("Orders"))) != MAIN_SPACE
    root = get_page(main(Center(WithSidebar(side, content))))
    assert get_space(find(root, "main")) != MAIN_SPACE


def test_text_next_to_a_frame_is_not_at_the_edge_of_the_window() -> None:
    frame = WithSidebar(Sidebar("Menu"), Center("Text"))
    assert get_space(find(get_page(main(frame)), "main")) == "0"
    assert get_space(find(get_page(main(h1("A"), frame)), "main")) == MAIN_SPACE


def test_space_between_components_below_each_other() -> None:
    fields = InputField(name="a", label="A"), InputField(name="b", label="B")
    rows, cards = Table(TableHead("A")), Grid(Card("x"))
    pages = Pagination(page=1, pages=9, url="/")
    for pair in (fields, (cards, rows), (rows, cards), (rows, pages), (cards, pages)):
        parents: list[Any] = [Box(*pair), Sidebar(*pair), div(*pair), main(*pair)]
        for parent in parents:
            node = find(get_page(main(h1("Title"), section(parent))), "section")
            assert get_gap(node.children[0].children[1]) == GAP, parent
        for parent in (Cluster(*pair), Grid(*pair)):
            node = find(get_page(main(h1("Title"), section(parent))), "section")
            assert get_gap(node.children[0].children[1]) in ("", "0"), parent
        # The application can put fields in a row, but not a table
        root = get_page(main(h1("Title"), div(*pair, class_="own")))
        gap = get_gap(find(root, "div").children[1])
        assert gap in ("", "0") if pair is fields else gap == GAP


def test_components_do_not_touch_what_is_after_them() -> None:
    rows, field = Table(TableHead("A")), InputField(name="a", label="A")
    for one in (rows, field, Card("x")):
        parts = (one, Button("Send"))
        for parent in (Box(*parts), Message(*parts), Tabs({"A": Blank(*parts)})):
            root = get_page(main(parent))
            assert get_gap(find(root, "button")) == GAP, parent
        # An inline element cannot have a space above it
        for text in (a("All", href="/"), small("All")):
            node = find(get_page(main(section(one, text))), "section").children[0]
            assert get_style(node, "margin-block-end") == TEXT_GAP
    for two in (Message("B"), Cluster(Button("B")), Stack(p("B")), rows):
        root = get_page(main(section(Message("A"), two, class_="own")))
        assert get_gap(find(root, "section").children[1]) == GAP, two


def test_no_sidebar_is_at_the_edge_of_the_window() -> None:
    frame = WithSidebar(div(p("Text")), Sidebar(p("Side")))
    # A bar goes over the whole width, as above a ``main``
    bar, end = NavBar("Shop"), footer(p("End"))
    for page in (get_page(frame), get_page(bar, frame, end)):
        assert get_space(find(page, "body")) == "0"
        [node] = [
            x
            for x in find(page, "body").children
            if x.attrs.get("class") == "with-sidebar"
        ]
        assert get_space(node) == MAIN_SPACE
        assert get_style(node, "max-inline-size") not in ("", "none")
    # With a text next to it, the body has the space of both
    page = get_page(h1("Shop"), frame)
    assert get_space(find(page, "body")) == MAIN_SPACE
    assert get_space(find(page, "body").children[1]) == "0px"
    for area in (section(frame), article(frame), div(frame), Stack(frame)):
        assert get_space(find(get_page(main(area)), "main")) == MAIN_SPACE
    centered = WithSidebar(Center(p("Text")), Sidebar(p("Side")))
    body = find(get_page(centered), "body")
    assert get_space(body) == "0"
    assert get_space(body.children[0]) in ("", "0")
    for part in (meter(value=1), progress(value=1)):
        assert get_space(find(get_page(part), "body")) == MAIN_SPACE


def test_buttons_in_the_first_line_do_not_move_it_down() -> None:
    for first, second in ((Button("A"), Button("B")), (button("A"), button("B"))):
        root = get_page(main(section(first, second, p("x"), first, second)))
        buttons = find(root, "section").children
        assert get_gap(buttons[0]) in ("", "0")
        assert get_gap(buttons[1]) == str(SIZES.xxs)
        assert get_gap(buttons[3]) == get_gap(buttons[4]) == GAP


def test_custom_element_next_to_the_page_does_not_change_its_space() -> None:
    toasts = Safe("<my-toasts></my-toasts>")
    root = get_page(header(h1("Shop")), main(p("Text")), footer(p("End")), toasts)
    assert get_style(find(root, "body"), "padding") == "0"
    assert get_space(find(root, "main")) == MAIN_SPACE
    assert get_space(find(root, "header")) == SPACE

    root = get_page(p("Text"), toasts)
    assert get_space(find(root, "body")) == MAIN_SPACE


def test_space_of_an_element_around_the_page() -> None:
    root = get_page(div(h1("Shop"), main(p("Text"))))
    assert get_space(find(root, "div")) == SPACE
    assert get_space(find(root, "main")) == "0"


def test_space_between_components() -> None:
    """Components have it too, unless the layout around them has its own."""
    root = get_page(main(h1("Title"), Box("One"), Box("Two"), div(p("Three"))))
    assert [get_gap(find(root, "div", index)) for index in range(3)] == [
        TEXT_GAP,
        GAP,
        GAP,
    ]
    root = get_page(main(Box("One"), Box("Two")))
    assert get_gap(find(root, "div", 1)) == GAP
    root = get_page(main(h1("Title"), Cluster(Box("One"), Box("Two"))))
    assert get_gap(find(root, "div", 1)) == "0"
    root = get_page(h1("Title"), div(p("One")), div(p("Two")))
    assert [get_gap(find(root, "div", index)) for index in range(2)] == [TEXT_GAP, GAP]


def test_parts_of_a_page_with_a_class_have_no_space_around() -> None:
    names: list[Any] = [{}, {"class_": "own"}]
    for name in names:
        parts = header(p("A"), **name), main(p("B"), **name), footer(p("C"), **name)
        root = get_page(*parts)
        assert get_gap(find(root, "main")) == get_gap(find(root, "footer")) == "0"


def test_layouts_have_their_own_space() -> None:
    root = get_page(Center(Stack(h1("Title"), p("Text"))))
    center, stack = find(root, "div"), find(root, "div", 1)
    assert get_style(find(root, "body"), "padding") == "0"
    assert get_inherited(center, "--_ludic-center") == ""
    assert get_space(stack) == "0"

    # With plain elements around, the space of the page is enough
    root = get_page(main(h1("Title"), Center(p("Text"))))
    assert get_space(find(root, "main")) == MAIN_SPACE
    assert get_inherited(find(root, "div"), "--_ludic-center") == "0px"


def test_no_text_is_at_the_edge_of_the_window() -> None:
    table = Table(TableHead("A"), TableRow("1"))
    children: list[Any] = [
        *(
            Switcher(p("x"), Stack(p("y"))),
            Grid(p("x")),
            Reel(p("x")),
            Tabs({"x": "y"}),
        ),
        *(table, InputField(name="a"), Stat("1", label="x"), Quote("x"), Card("x")),
    ]
    for child in children:
        for parent, tag in ((header, "header"), (main, "main"), (footer, "footer")):
            for content in (child, Stack(child), div(section(child))):
                root = get_page(parent(content))
                space = MAIN_SPACE if parent is main else SPACE
                assert get_space(find(root, tag)) == space, content
        assert get_space(find(get_page(child), "body")) == MAIN_SPACE
    # This one has its own
    assert get_space(find(get_page(main(Center(p("x")))), "main")) != MAIN_SPACE


def test_center_in_the_body_has_space_above_and_below() -> None:
    space = f"var(--_ludic-space, {THEMES[0].sizes.xxl})"
    root = get_page(Center(h1("Title")))
    assert get_style(find(root, "div"), "padding-block") == space
    assert get_inherited(find(root, "div"), "--_ludic-space") == ""
    # The body has the space already
    root = get_page(h1("Title"), Center(p("Text")))
    assert get_inherited(find(root, "div"), "--_ludic-space") == "0px"
    root = get_page(main(Center("x")))
    assert get_style(find(root, "div"), "padding-block") == space
    for page in (get_page(main(Center("x"), p("y"))), get_page(Center(Cover("x")))):
        assert get_style(find(page, "div"), "padding-block") == ""


def test_space_around_a_band() -> None:
    """The same on both sides, and none at the edges of the page."""

    def get_spaces(root: Node) -> list[str]:
        return [get_gap(node) for node in find(root, "main").children]

    space = str(SIZES.xxxl * 1.25)
    text = p("Text")
    root = get_page(
        header("Shop"),
        main(Band(text), section(text), Band(text), Band(text), section(text)),
        footer("End"),
    )
    assert get_spaces(root)[1:] == [space, space, "0", space]
    page = find(root, "main")
    assert get_style(page, "padding-block-start") == "0"
    assert get_style(page, "padding-block-end") == ""
    band = page.children[0]
    assert get_style(band, "margin-inline") == "calc(50% - 50vw)"
    assert get_gap(find(root, "p", 1)) == "0"

    root = get_page(main(section(text), Band(h1("Title"), text), script("1")))
    page = find(root, "main")
    assert get_style(page, "padding-block-start") == ""
    assert get_style(page, "padding-block-end") == "0"
    assert get_gap(find(root, "p", 1)) == TEXT_GAP


def test_rules_for_a_section_do_not_change_a_band() -> None:
    """Applications have such a rule for their own ones, with a space or a width."""
    page = HtmlPage(Head(), Body(Hero(h1("Title")), main(section("One"), Band("Two"))))
    root = parse_html(page.to_html())
    found = [x.attrs.get("class") for x in root.walk() if x.tag == "section"]
    assert found == [None]


@pytest.mark.parametrize("parent", [div, Box, Stack, section])
def test_band_stays_inside_of_other_elements(parent: Any) -> None:
    root = get_page(main(h1("Title"), parent(Band(p("One")), p("Two"))))
    [band] = [x for x in root.walk() if "band" in x.attrs.get("class", "")]
    assert get_style(band, "margin-inline") == ""
    assert get_style(band, "border") == str(shared.get_line(THEMES[0]))


def test_own_class_band_is_not_the_component() -> None:
    mine, other = (
        get_page(main(section(p("A"), class_=x), section(p("B"), class_=x)))
        for x in ("band", "mine")
    )
    for one, two in zip(mine.walk(), other.walk(), strict=True):
        for name in ("margin-block-start", "margin-inline", "padding"):
            assert get_style(one, name) == get_style(two, name)


def test_cluster_has_a_space_around_like_a_text() -> None:
    """It is a ``div`` with a class, but often the only thing in its parent."""
    root = get_page(main(Cluster("One"), Cluster("Two")))
    assert get_gap(find(root, "div", 1)) == str(THEMES[0].sizes.xl)
    assert get_space(find(root, "main")) != "0"


def test_nothing_changes_inside_of_components() -> None:
    root = get_page(
        div(div(span("One")), div(a("Two", href="#"), table()), class_="mine"),
        Cluster(p("One"), p("Two")),
    )
    for index in (1, 2):
        assert get_style(find(root, "div", index), "margin-block-start") in ("", "0")
        assert get_space(find(root, "div", index)) == "0"
    # A text has a space in every parent that is not laid out
    assert get_gap(find(root, "table")) == GAP
    assert get_gap(find(root, "p", 1)) == "0"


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

    error = str(shared.get_error(THEMES[0])["color"])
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
    assert get_style(logo, "max-inline-size") == ""


def test_no_space_at_the_sides_of_paper() -> None:
    """Paper has its own margins, so a wide table would only lose a column."""
    [*around, _, _, navbar] = [*shared.get_printed_elements()][:5]
    css = format_styles(from_components(HtmlPage, theme=LightTheme()))
    assert isinstance(navbar, str) and ".navbar" in navbar
    assert all(selector in css for selector in (*around, navbar))
    off = LightTheme(style_plain_elements=False)
    assert around[0] not in format_styles(from_components(HtmlPage, theme=off))
    for root in (get_page(p("A")), get_page(main(p("A"))), get_page(Stack(p("A")))):
        padded = [node for node in root.walk() if get_space(node) not in ("", "0")]
        assert padded
        assert all(any(match(node, part) for part in around) for node in padded)


def test_wide_tables_scroll_on_phones() -> None:
    selector, before, *_ = shared.get_narrow_elements(LightTheme())
    assert isinstance(selector, str) and isinstance(before, str)
    css = format_styles(from_components(HtmlPage, theme=LightTheme()))
    [media] = [
        line for line in css.splitlines() if line.startswith("@media screen and")
    ]
    assert selector in media
    root = get_page(main(table()), Table(TableHead("A"), TableRow("1")))
    assert match(find(root, "table"), selector)
    # The component has an element around that scrolls
    assert not match(find(root, "table", 1), selector)
    wide = before.removesuffix("::before")
    assert not any(match(node, wide) for node in root.walk())
    # With many columns, the cells are as wide as their texts. ``Table`` becomes a list
    # if it has texts, and a month fits into a phone.
    names = "ABCDEF"
    head = thead(tr(*(th(name) for name in names)))
    root = get_page(main(table(head)), Table(TableHead(*names), TableRow(*names)))
    assert match(find(root, "table"), wide)
    assert not match(find(root, "table", 1), wide)


def test_a_wide_table_does_not_move_the_page() -> None:
    css = format_styles(from_components(HtmlPage, theme=LightTheme()))
    assert "table" in css and not re.search(r"body:has\((?:table|thead|tr|th)\b", css)


def test_module_of_values_has_no_components() -> None:
    """Importing the pages must not add styles of other components to every page."""
    found = [x for x in vars(shared).values() if hasattr(x, "to_html")]
    assert found == [BaseElement]  # Only for the types


@pytest.mark.parametrize(
    ("css", "found"),
    [
        ("p { color: red }", {}),
        ("p { display: block } .flex { color: red }", {}),
        (".a { flex: 1; grid-area: x; --display: flex }", {}),
        (".a, .b > p { gap: 0; display: flex }", {(): [".a", ".b > p"]}),
        (".a{display:inline-grid;gap:0}.b{DISPLAY:FLEX!important}", {(): [".a", ".b"]}),
        ("/* .x { display: flex } */ .a /* { */ { display: grid }", {(): [".a"]}),
        (".a { /* off: display: flex; */ color: red }", {}),
        (".a { content: '} .x { display: flex'; display: flex }", {(): [".a"]}),
        (".a { background: url(x;display:flex) } .b { display: flex }", {(): [".b"]}),
        (".a:not(.b, .c), i { display: flex }", {(): [".a:not(.b, .c)", "i"]}),
        (".a::before, .a:after { display: flex }", {}),
        (".a { color: red; .b { display: flex } }", {(): [".a .b"]}),
        (".a { &.b { color: red } display: flex }", {(): [".a"]}),
        (
            ".a, .b { .c, &.d { display: flex } }",
            {(): [":is(.a, .b) .c", ":is(.a, .b).d"]},
        ),
        (".a { display: block; display: flex; display: grid }", {(): [".a"]}),
        (
            "@media print { .a { display: flex } } .b { display: flex }",
            {("@media print",): [".a"], (): [".b"]},
        ),
        (
            ".a { @media (width > 9em) { display: flex } }",
            {("@media (width > 9em)",): [".a"]},
        ),
        (
            "@supports (gap: 0) { @media print { .a { display: grid } } }",
            {("@supports (gap: 0)", "@media print"): [".a"]},
        ),
        ("@layer base { .a { display: flex } }", {(): [".a"]}),
        ("@layer a, b; .a { display: flex }", {(): [".a"]}),
        ("@import 'x.css'; .a { display: flex }", {(): [".a"]}),
        ("@keyframes x { from { display: flex } }", {}),
        (".a { display: flex", {}),
        ("} .a { display: flex }", {(): [".a"]}),
    ],
)
def test_find_layouts(css: str, found: dict[tuple[str, ...], list[str]]) -> None:
    assert {key: [*value] for key, value in find_layouts(css).items()} == found


@pytest.mark.parametrize(
    "value", ["a,", "a, html", "a\xa0p", "/*", "a{", "'", "\\", ")"]
)
def test_value_in_the_selector_of_a_layout(value: str) -> None:
    flex: Any = {"display": "flex"}
    for styles in ({t".u-{value}": {"b": flex}}, {t"[title='{value}'] b": flex}):
        selector = format_styles(cast(Any, styles)).removesuffix(" { display: flex; }")
        assert find_layouts(format_styles(cast(Any, styles))) == {(): {selector: None}}
        with component(styles) as own:
            css = format_styles(from_components(*COMPONENTS, own))
        assert css.count(f", {selector}) > * {{ margin: 0; }}") == 1


@pytest.mark.parametrize(
    "styles",
    [
        {".p": {"background": "url(x}html{display:flex;})"}},
        {".p": {"--x": "{} b, html { display: flex }"}},
        {".p": {"--x": "{ html { display: flex } a {} display: flex }"}},
        {
            ".p": {"content": "'/*'"},
            ".q": {"content": "'*/\"} html{display:flex} a{b:\"'"},
        },
        {".p": {"content": "'} html {display: flex'"}},
    ],
)
def test_value_is_no_layout(styles: Any) -> None:
    assert find_layouts(format_styles(styles)) == {}


def test_broken_selector_does_not_end_the_rule_of_the_others() -> None:
    assert find_layouts("a[b { display: flex } .c { display: grid }") == {
        (): {".c": None}
    }


@pytest.mark.parametrize(
    "css",
    [
        "a, b {" * 30 + "display: flex" + "}" * 30,
        "a, b { " + "&" * 30 + "{ display: flex } }",
        "& & {" * 30 + "display: flex" + "}" * 30,
        "@media print {" * 2000 + "a { display: flex }" + "}" * 2000,
    ],
)
def test_layouts_of_hostile_styles(css: str) -> None:
    """The selectors are never much longer than the text, which can be of a visitor."""
    layouts = find_layouts(css)
    assert sum(len(item) for found in layouts.values() for item in found) < 20_000
    assert len(Head(style(css)).to_html()) < len(Head().to_html()) + 50_000


@pytest.mark.parametrize("name", [";", "color:red;", "b{display:flex}", "@media x{"])
def test_time_grows_only_with_the_length(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nothing is read again for every declaration, and a long at-rule only once."""
    calls: list[str] = []

    def count(text: Any) -> Any:
        calls.append(text)
        return format_css_name(text)

    monkeypatch.setattr("ludic.styles.own_layouts.format_css_name", count)
    at_rule = "@media (width > 0)" + " and (width > 0)" * 500
    css = f"a {{ {at_rule} {{ {name * 500} display: flex }} }}"
    layouts = find_layouts(css)
    assert sum(map(len, calls)) < 10 * len(css)
    assert (
        sum(len(x) for at_rules in layouts for x in at_rules) < 10 * len(css) + 10_000
    )


def test_long_styles_are_not_kept_in_memory() -> None:
    rule = ".a { display: flex }"
    for length, kept in ((_MAX_CACHED, 1), (_MAX_CACHED + 1, 0)):
        _find_layouts.cache_clear()
        css = rule.ljust(length)
        assert find_layouts(css) == find_layouts(css) == find_layouts(rule) != {}
        assert _find_layouts.cache_info().currsize == kept + 1  # And the short one


@pytest.mark.parametrize(
    "styles",
    [
        {".own": {"display": "flex", "gap": "1rem"}},
        style.use(lambda theme: {".own": {"display": "grid", "gap": theme.sizes.m}}),
    ],
)
def test_own_layout_of_a_component(styles: Any) -> None:
    before = format_styles(from_components(*COMPONENTS))
    with component(styles) as own:
        css = format_styles(from_components(*COMPONENTS, own))
        off = LightTheme(style_plain_elements=False)
        without = format_styles(from_components(*COMPONENTS, own, theme=off))
    longer = OWN_LAYOUTS.replace(") > *", ", .own) > *")
    assert before.count(OWN_LAYOUTS) == css.count(longer) == 1
    assert OWN_LAYOUTS not in css
    # Nothing else is different, and the CSS of the user is as it was written
    changed = css.replace(longer, OWN_LAYOUTS)
    assert changed.startswith(before)
    assert changed.removeprefix(before).strip().startswith(".own { display: ")
    assert longer not in without


def test_own_layout_in_a_media_query() -> None:
    wide = "@media (min-width: 40em)"
    with component(
        {".own": {"color": "red", wide: {"display": "flex"}}, wide: {"p": {"gap": "0"}}}
    ) as own:
        css = format_styles(from_components(*COMPONENTS, own))
    assert OWN_LAYOUTS in css
    assert css.count(f"{wide} {{ :where(.own) > * {{ margin: 0; }} }}") == 1
    assert css.index(":where(.own) > *") < css.index(".own {")


def test_layouts_of_the_catalog_are_not_listed() -> None:
    assert OWN_LAYOUTS in format_styles(from_components(*COMPONENTS))


def test_only_the_space_between_elements_is_taken_away() -> None:
    rules: Any = shared.get_plain_elements(LightTheme())
    later = [*rules][[*rules].index(OWN_LAYOUTS) + 1 :]
    margins = [
        key
        for key in later
        if any("margin" in name and value != "0" for name, value in rules[key].items())
    ]
    # The space between a checkbox and its text
    assert margins[0].startswith(f":where({shared._CHOICES}")
    assert not [key for key in margins if "+" in key]


@pytest.mark.parametrize(
    "own",
    [
        {"style": {"display": "flex", "gap": "1rem"}},
        {"style": "gap: 0; display:grid"},
        {"style": {"display": "inline-flex"}},
        {"class_": "md:flex gap-4"},
        {"class_": "grid"},
    ],
)
def test_own_layout_in_attributes(own: Any) -> None:
    children = p("One"), p("Two"), button("Three"), button("Four")
    root = get_page(main(h1("Title"), div(*children, **own)))
    assert get_gap(find(root, "p", 1)) == "0"
    assert get_style(find(root, "button"), "margin-inline-end") in ("", "0")
    # The container itself has the space around it, and so do others
    if "style" in own:
        assert get_gap(find(root, "div")) == TEXT_GAP
    root = get_page(main(h1("Title"), div(*children, style={"flex": "1"})))
    assert get_gap(find(root, "p", 1)) == TEXT_GAP


OWN_CSS = ".own { display: flex; gap: 1rem; }"


@pytest.mark.parametrize(
    "child",
    [
        style({".own": {"display": "flex", "gap": "1rem"}}),
        style(lambda theme: {".own": {"display": "flex", "gap": "1rem"}}),
        style(OWN_CSS),
        style(t".own {{ display: {'flex'}; gap: 1rem; }}"),
        Blank(style(OWN_CSS)),
    ],
)
def test_own_layout_in_the_head(child: Any) -> None:
    html = Head(child).to_html()
    rule = "<style>\n:where(.own) > * { margin: 0; }\n</style>"
    assert html.count(rule) == 1
    assert html.index(":where(table)") < html.index(rule) < html.index(child.to_html())
    assert html.replace(rule, "").count(child.to_html()) == 1
    assert rule not in Head(child, style_plain_elements=False).to_html()
    without = LightTheme(style_plain_elements=False)
    assert rule not in Head(child, theme=without).to_html()


def test_own_layout_in_the_head_keeps_attributes() -> None:
    html = Head(style(OWN_CSS, nonce="x", media="print", id="mine")).to_html()
    [rule] = re.findall(r"<style([^>]*)>\s*:where\(.own\)", html)
    assert sorted(rule.split()) == ['media="print"', 'nonce="x"']
    assert ":where(.own)" not in Head(style("p { color: red }")).to_html()


def test_no_rule_in_the_head_without_own_layouts() -> None:
    before = Head().to_html().count("<style")
    for child in (
        style({"p": {"color": "red"}}),
        style(lambda theme: {"p": {"display": "block"}}),
        # Their containers are in the rule already
        style(from_components(*COMPONENTS)),
    ):
        assert Head(child).to_html().count("<style") == before + 1


def test_own_layout_in_the_head_without_other_styles() -> None:
    assert "<style" not in Head(load_styles=False).to_html()
    assert Head(style(OWN_CSS), load_styles=False).to_html().count("<style") == 1


def get_narrow_css(css: str) -> list[str]:
    return [
        x for x in css.splitlines() if "(max-width: 48em)" in x and "-more" not in x
    ]


FIT = (
    "@media screen and (max-width: 48em) "
    "{ :where(.month):where(table) "
    "{ display: table; --_ludic-table: 100%; --_ludic-cell: 0.2rem; } "
    ":where(.month):where(table)::before { content: none; } "
    ":where(.month):where(table) :where(th, td) "
    "{ min-inline-size: 0; padding-inline: 0.2rem; } }"
)


def test_a_table_with_a_fixed_layout_fits_into_its_place() -> None:
    """A month was cut on phones, because tables with many columns are wide there."""
    fixed: Any = {"width": "100%", "table-layout": "fixed"}
    with component({".month": fixed}) as own:
        css = format_styles(from_components(*COMPONENTS, own))
        off = LightTheme(style_plain_elements=False)
        without = format_styles(from_components(*COMPONENTS, own, theme=off))
    assert css.index("ludic-more") < css.index(FIT) and FIT not in without
    for child in (style({".month": fixed}), style(".month{TABLE-LAYOUT:fixed}")):
        html = Head(child).to_html()
        assert html.index("ludic-more") < html.index(FIT) < html.index(child.to_html())
    # Not where it is only for paper or for large windows
    wide = style({"@media (min-width: 60em)": {".month": fixed}})
    assert f"@media (min-width: 60em) {{ {FIT} }}" in Head(wide).to_html()
    assert not get_narrow_css(
        Head(style("p { color: red }"), load_styles=False).to_html()
    )
    rules = shared.get_narrow_elements(LightTheme())
    own_ones = [str(x) for x in rules if "table-layout" in str(x)]
    assert len(own_ones) == 3 and ".table-fixed" in own_ones[0]


def test_definitions_have_no_space_in_a_grid() -> None:
    children = dt("A"), dd("1"), dt("B"), dd("2")
    own: list[Any] = [{}, {"style": {"display": "grid"}}]
    for attrs in own:
        root = get_page(dl(*children, **attrs))
        assert get_gap(find(root, "dt", 1)) == get_gap(find(root, "dd")) == "0"


def test_name_and_its_value_belong_together() -> None:
    """HTML allows a ``div`` around every pair, which has no space between the two."""
    root = get_page(dl(div(dt("A"), dd("1")), div(dt("B"), dd("2"))))
    assert get_gap(find(root, "dd")) in ("", "0")


@pytest.mark.parametrize("own", [{}, {"class_": "mine"}])
def test_form_has_the_space_in_every_component(own: Any) -> None:
    fields = label("A ", input(name="a")), label("B ", input(name="b"))
    for page in (
        get_page(main(div(form(*fields), **own), div(fieldset(*fields), **own))),
        get_page(main(form(*fields, **own), fieldset(*fields, **own))),
    ):
        for tag in ("form", "fieldset"):
            assert get_gap(find(find(page, tag), "label", 1)) == GAP


SEARCH = input(type="search", name="q", aria_label="Search")


@pytest.mark.parametrize(
    ("children", "is_row"),
    [
        ((SEARCH, button("Search")), True),
        ((SEARCH, button("Search"), button("Clear")), True),
        ((select(name="s"), input(type="submit", value="Go")), True),
        ((input(type="hidden", name="t"), SEARCH, button("Search")), True),
        ((SEARCH,), False),
        ((button("Delete"),), False),
        ((input(type="hidden", name="t"), button("Delete")), False),
        ((textarea(name="t"), button("Send")), False),
        ((SEARCH, select(name="s"), button("Search")), False),
        ((label("Name", for_="n"), input(id="n"), button("Save")), False),
        ((label("Name ", input(name="n")), button("Save")), False),
        ((input(type="checkbox", name="c"), button("Save")), False),
        ((SEARCH, span("Wrong"), button("Search")), False),
    ],
)
def test_form_with_one_field_is_a_row(children: Any, is_row: bool) -> None:
    root = get_page(main(h1("Title"), form(*children)))
    node = find(root, "form")
    assert (get_style(node, "display") == "flex") is is_row
    assert (get_inherited(node, "--_ludic-form-gap") == "0") is is_row


def test_form_in_a_menu_or_a_cell_stays_as_it_was() -> None:
    search = form(SEARCH, button("Search"))
    for page in (get_page(nav(search)), get_page(table(tr(td(search))))):
        assert get_inherited(find(page, "form"), "--_ludic-form-gap") == ""


def test_buttons_in_a_cell_can_wrap() -> None:
    root = get_page(table(tr(td(button("Edit"), form(button("Delete"))))))
    first = find(root, "button")
    assert get_style(first, "margin-inline-end") not in ("", "0")
    assert get_style(find(root, "form"), "margin-inline-start") in ("", "0")
    root = get_page(table(tr(td(button("Edit")))))
    assert get_style(find(root, "button"), "margin-inline-end") in ("", "0")


@pytest.mark.parametrize(
    ("element", "is_text"),
    [
        (p("x"), True),
        (h1("x"), True),
        (ul(li("x")), True),
        (dt("x"), True),
        (figcaption("x"), True),
        (label("x"), True),
        (Button("x"), True),  # Stack makes it as wide as the page
        (ul(li("x"), class_="cards"), False),
        (ul(li("x"), style={"display": "grid"}), False),
        (Cluster("x"), False),
        (span("x"), False),
        (section("x"), False),
        (figure("x"), False),
        (form("x"), False),
        (table(tr(td("x"))), False),
        (pre("x"), False),
    ],
)
def test_only_texts_have_a_limit(element: BaseElement, is_text: bool) -> None:
    node = find(get_page(main(element)), "main").children[0]
    assert get_style(node, LIMIT) == (str(THEMES[0].measure) if is_text else "")


def test_a_quote_is_smaller_than_a_heading() -> None:
    def get_size(*children: AnyChildren) -> str:
        return get_style(find(get_page(*children), "blockquote"), "font-size")

    for quote in (blockquote("x"), Quote("x")):
        assert get_size(main(quote)) == "1.15em"
        for parent in (Card, li, td):
            assert get_size(parent(quote)) == "1em"
        assert get_size(Stack(quote, classes=["compact"])) == "1em"


def test_a_quote_has_shorter_lines() -> None:
    for quote in (blockquote("x"), blockquote(p("x"))):
        node = find(get_page(main(quote)), "blockquote")
        assert get_style(node, LIMIT) == f"min({THEMES[0].measure}, 54ch)"
        assert get_style(node, "background-color") == ""


def test_a_drawing_has_no_empty_space_below() -> None:
    drawing = svg(view_box="0 0 800 200")
    for parent in (main, div, figure):
        node = find(get_page(parent(drawing)), "svg")
        assert get_style(node, "width") == "100%"
        assert get_style(node, "vertical-align") == "bottom"
    icon = svg(view_box="0 0 24 24", width="20")
    for element in (div(icon), div(button(drawing, "Save")), p(drawing)):
        assert get_style(find(get_page(element), "svg"), "vertical-align") == ""


def test_only_a_plain_quote_ends_with_its_source() -> None:
    plain, quote = blockquote(p("One."), p("Ilse")), Quote(p("One."), p("Two."))
    for element, size in ((plain, "0.85em"), (quote, "")):
        assert get_style(find(get_page(main(element)), "p", 1), "font-size") == size


def test_menu_is_as_wide_as_the_page() -> None:
    assert get_style(find(get_page(nav(ul(li("x")))), "ul"), LIMIT) == ""


def test_fields_are_as_wide_as_the_texts_in_a_form() -> None:
    """Letters of a field are smaller and those of a button wider, a ``ch`` too."""
    fields = label("Name"), input(name="a"), fieldset("x"), button("x"), Button("x")
    root = get_page(form(*fields), fieldset("y"), input(name="b"))
    for tag in ("label", "input", "fieldset", "button"):
        assert get_style(find(root, tag), LIMIT) == "var(--_ludic-form-width)"
        assert get_value(find(root, tag), LIMIT) == "70ch"
    assert get_style(find(root, "button", 1), LIMIT) == "var(--_ludic-form-width)"
    assert get_style(find(root, "input", 1), LIMIT) == ""
    assert get_style(find(root, "fieldset", 1), LIMIT) == ""
    # Once for a form, because every element would compute it from its own letters
    root = get_page(Form(InputField(name="a")), InputField(name="b"))
    assert get_style(find(root, "form"), "--_ludic-form-width") == "70ch"
    assert get_style(find(root, "div"), "--_ludic-form-width") == ""
    assert get_style(find(root, "div", 1), "--_ludic-form-width") == "70ch"
    css = format_styles(from_components(HtmlPage, theme=THEMES[0]))
    assert "@property --_ludic-form-width { syntax: " in css


def test_fields_next_to_each_other_end_where_one_does() -> None:
    fields = InputField(label="A", name="a"), InputField(label="B", name="b")
    for layout, name in ((Switcher, "switcher"), (Grid, "grid")):
        for parent in (Form, form):
            for children in (fields, (label("A", input()), label("B", input()))):
                root = get_page(parent(fields[0], layout(*children)))
                [row] = [x for x in root.walk() if x.attrs.get("class") == name]
                assert get_value(row, LIMIT) == "70ch"
        # One that searches is as wide as the page, and so are cards
        for page in (
            Form(layout(*fields), method="get"),
            Form(layout(Card(fields[0]), Card(fields[1]))),
            layout(*fields),
        ):
            [row] = [x for x in get_page(page).walk() if x.attrs.get("class") == name]
            assert get_style(row, LIMIT) == ""


def test_buttons_of_the_catalog_have_a_space_between_them() -> None:
    for second in (Button("Cancel"), ButtonLink("Cancel", to="/")):
        for page in (Form(Button("Save"), second), div(Button("Save"), second)):
            first = find(get_page(page), "button")
            space = get_style(first, "margin-inline-end")
            assert space == f"var(--_ludic-form-gap, {SIZES.xxs})"
    # A form with nothing but a button is next to it
    root = get_page(main(button("Edit"), form(button("Delete"))))
    space = get_style(find(root, "button"), "margin-inline-end")
    assert space == f"var(--_ludic-form-gap, {SIZES.xxs})"


def test_a_link_like_a_button_has_only_one_space_before_it() -> None:
    for text, tag in ((p("Text"), "p"), (ul(li("One")), "ul")):
        link = ButtonLink("New", to="/")
        root = get_page(main(h1("Title"), text, link))
        assert get_style(find(root, tag), "margin-block-end") in ("", "0")
        assert get_gap(find(root, "a")) == str(SIZES.xl)
        for parent in (Box, div, Card):
            root = get_page(main(h1("Title"), parent(h2("Title"), text, link)))
            assert get_gap(find(root, "a")) not in ("", "0")


def test_an_answer_is_never_filled() -> None:
    def is_filled(*children: Any) -> list[bool]:
        root = get_page(main(Form(p("Who goes there?"), *children)))
        buttons = [node for node in root.walk() if node.tag == "button"]
        return [FILLED == get_style(x, "background-color") for x in buttons]

    for kind in (button, Button):
        answers = [kind(name, name="who", value=name) for name in ("Milan", "Olu")]
        assert is_filled(Cluster(answers)) == is_filled(*answers) == [False, False]
        assert is_filled(kind("Send"), kind("Back")) == [True, False]
    assert is_filled(Button("Yes", name="sure", kind="primary")) == [True]


def get_filled(*children: Any) -> list[str]:
    """Get the texts of the buttons with the main color in a form."""
    buttons = [x for x in get_page(main(Form(*children))).walk() if x.tag == "button"]
    return [
        x.attrs["id"] for x in buttons if get_style(x, "background-color") == FILLED
    ]


def send(text: str = "save", **attrs: Any) -> Button:
    return Button(text, id=text, **attrs)


def test_the_main_button_can_be_in_any_layout() -> None:
    """The one that sends the form, wherever it is, and never two of them."""
    field, both = InputField(label="A", name="a"), (send(), send("back"))
    for layout in (Stack, Card, Switcher, Grid, Cluster, Box, div, section, fieldset):
        assert get_filled(layout(field, *both)) == ["save"]
        assert get_filled(field, layout(*both)) == ["save"]
        assert get_filled(layout(field, Cluster(*both))) == ["save"]
        assert get_filled(Stack(layout(field), layout(Cluster(*both)))) == ["save"]
        # Alone or with a name, it is as quiet as directly in the form
        assert get_filled(layout(send("delete"))) == []
        answers = send("yes", name="sure"), send("no", name="sure")
        assert get_filled(layout(field, *answers)) == []
        assert get_filled(layout(field, send(type="button"))) == []
        # Only an earlier button that sends the form is before the main one
        for kind in ("button", "reset"):
            other = send("other", type=kind)
            for buttons in ((other, send()), (other, send(), other, send("back"))):
                assert get_filled(field, *buttons) == ["save"]
                assert get_filled(field, layout(*buttons)) == ["save"]
                assert get_filled(layout(field, *buttons)) == ["save"]
                assert get_filled(layout(field, other), layout(*buttons)) == ["save"]
            assert get_filled(layout(field, other, *answers)) == []
    side = Sidebar(Card(h2("Sum"), send()))
    assert get_filled(WithSidebar(Stack(field, field), side)) == ["save"]
    assert get_filled(WithSidebar(Stack(field, send()), Sidebar("x"))) == ["save"]


def test_a_form_has_one_main_button() -> None:
    """The last part of the form has it, or the first button directly in the form."""
    field = InputField(label="A", name="a")
    look_up, save, more = send("look-up"), send(), send("more")
    pay = send("pay", kind="primary")
    assert get_filled(Cluster(field, look_up), save) == ["save"]
    assert get_filled(Stack(field, look_up), Stack(field, save)) == ["save"]
    assert get_filled(field, save, Cluster(more)) == ["save"]
    assert get_filled(field, save, Stack(Card(field, more))) == ["save"]
    assert get_filled(Stack(field, Cluster(look_up), Cluster(pay))) == ["pay"]
    assert get_filled(Stack(field, pay), Card(p("x"), save)) == ["pay"]
    # What is outside of the form does not count
    root = get_page(main(more, Form(field, save), more, Form(field, send("last"))))
    filled = [x for x in root.walk() if get_style(x, "background-color") == FILLED]
    assert [x.attrs.get("id") for x in filled if x.tag == "button"] == ["save", "last"]
    # A button for one row is not what the form is for
    rows = Table(TableHead("A", "B"), TableRow("x", look_up))
    assert get_filled(rows, Cluster(save)) == ["save"]
    assert get_filled(field, save, rows) == ["save"]
    assert get_filled(field, rows) == get_filled(field, ul(li("x", look_up))) == []


def test_a_button_for_the_enter_key_changes_nothing() -> None:
    """The first button gets the click, so forms with answers have an unseen one."""
    unseen: list[Any] = [
        button("Send", class_="enter-key", tabindex=-1, aria_hidden="true"),
        *(button("Send", hidden=True), button("Send", tabindex=-1)),
    ]
    for parent in (form, Form):
        for first in unseen:
            fields = label("Name", input(name="name")), button("Send"), button("Back")
            root = get_page(main(parent(first, *fields)))
            colors = [
                get_style(node, "background-color") == FILLED
                for node in root.walk()
                if node.tag == "button"
            ]
            assert colors == [False, True, False]
            assert get_gap(find(root, "label")) == "0"


def test_fields_on_phones_are_as_wide_as_the_form() -> None:
    for theme in THEMES:
        css = format_styles(from_components(HtmlPage, theme=theme))
        [narrow] = [x for x in css.splitlines() if "(max-width: 48em)" in x]
        for tag in ("input", "select", "textarea"):
            assert f" {tag} {{ max-inline-size: 100%; }}" in narrow


def test_a_section_is_a_part_of_the_page() -> None:
    """What is around it does not belong to it, only a heading before it does."""
    large = str(SIZES.xxxl * 1.25)
    part = section(h2("Hours"), p("Text"))
    others: list[Any] = [
        *(p("x"), ul(li("x")), section("x"), article("x"), div("x"), Button("x")),
        *(Grid("x"), Switcher("x"), WithSidebar(Sidebar("x"), "y"), Box("x")),
        *(Table(TableHead("A"), TableRow("1")), Stack("x"), Card("x"), Message("x")),
    ]
    for other in others:
        for children in ((other, part), (part, other)):
            parent = find(get_page(main(*children)), "main")
            assert get_gap(parent.children[1]) == large, children
            parent = find(get_page(main(section(*children))), "section")
            assert get_gap(parent.children[1]) == large, children
    root = get_page(main(h1("Title"), part))
    assert get_gap(find(root, "section")) == TEXT_GAP
    # These can be a dialog over the page, or have a background
    for other in (section("x", class_="own"), div("x", class_="own")):
        parent = find(get_page(main(part, other)), "main")
        assert get_gap(parent.children[1]) != large


def test_heading_keeps_its_space_before_an_area() -> None:
    """Also if the application changes the margin of the area."""
    end = "margin-block-end"
    for area in (section("x"), Box("x"), Table(TableHead("A"), TableRow("1"))):
        root = get_page(main(h1("Title"), area, h3("Title"), area))
        for tag, space in ("h1", TEXT_GAP), ("h3", ""):
            value = f"var(--_ludic-below, {SIZES.xs})"
            assert get_style(find(root, tag), end) == value
            assert get_style(find(root, tag), "--_ludic-below") == space
    # A text can be closer, and nothing is after the last one
    root = get_page(main(h1("Title"), p("Text"), h2("Last")))
    assert get_style(find(root, "h1"), end) == ""
    assert get_style(find(root, "h2"), end) == ""


def test_empty_element_has_no_space_until_htmx_fills_it() -> None:
    start = "margin-block-start"
    for tag, empty in (
        ("div", div(id="a", role="status")),
        ("p", p(id="a")),
        ("output", output(id="a")),
    ):
        root = get_page(main(h1("Title"), section("x"), empty, section("y")))
        assert get_style(find(root, tag), start) == "0"
        root = get_page(main(Stack(b("x"), empty)))
        assert get_style(find(root, tag, -1), start) == ("calc(-1 * var(--_ludic-gap))")
        # Not at the start of a page either
        assert get_style(find(get_page(main(empty, h1("x"))), "h1"), start) == "0"
        root = get_page(main(Stack(empty, b("x"))))
        assert get_style(find(root, "b"), start) == "0"
    # Those can be pictures
    for picture in (div(class_="line"), div(style={"height": "1px"})):
        root = get_page(main(p("x"), picture, p("x")))
        assert get_style(find(root, "div"), start) != "0"


def test_texts_before_a_menu_have_their_space() -> None:
    menu = nav(ul(li(a("One", href="/"))))
    root = get_page(header(p("Name"), p("What it is"), menu, class_="top"))
    assert get_gap(find(root, "p", 1)) == TEXT_GAP
    # In a row, there is nothing above
    root = get_page(header(p("Name"), menu))
    assert get_gap(find(root, "p")) in ("", "0")


def test_headings() -> None:
    def get_headings(headers: Headers) -> str:
        css = format_styles(collect_styles(COMPONENTS, LightTheme(headers=headers)))
        return css[css.index("--ludic-headers") :]

    css = get_headings(
        Headers(h2="2rem", weight=500, line_height=1.1, letter_spacing="-0.02em")
    )
    assert "font-weight: var(--ludic-headers-weight);" in css
    assert "letter-spacing: var(--ludic-headers-letter-spacing);" in css
    assert "line-height: var(--ludic-headers-line-height);" in css
    assert "--ludic-headers-h2-size: 2rem;" in css
    css = get_headings(Headers())
    assert "headers-weight" not in css and "headers-letter-spacing" not in css
    assert "calc(var(--ludic-line-height) * 0.8)" in css
