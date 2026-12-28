"""Plain elements in a page look like the catalog, and everything else is stronger."""

import re
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from itertools import pairwise
from typing import Any, cast

import pytest

from ludic.base import BaseElement
from ludic.catalog import looks
from ludic.catalog.buttons import Button
from ludic.catalog.forms import Form, InputField
from ludic.catalog.layouts import Box, Center, Cluster, Stack
from ludic.catalog.navigation import NavBar
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.catalog.tables import Table, TableHead, TableRow
from ludic.components import COMPONENT_REGISTRY, Blank, Component
from ludic.html import (
    a,
    article,
    aside,
    b,
    button,
    dd,
    div,
    dl,
    dt,
    fieldset,
    footer,
    form,
    h1,
    header,
    img,
    input,
    label,
    li,
    main,
    nav,
    p,
    section,
    select,
    span,
    style,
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
from ludic.styles.collect import from_components
from ludic.styles.own_layouts import (
    _MAX_CACHED,
    OWN_LAYOUTS,
    _find_layouts,
    find_layouts,
)
from ludic.styles.themes import DarkTheme, LightTheme, Theme
from ludic.types import AnyChildren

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
                sides = "margin-block-start", "margin-inline-start"
                rule = dict.fromkeys(sides, margin) | rule
            rules.append((selector, rule))
    return sorted(rules, key=lambda rule: get_specificity(rule[0]))


RULES = get_rules(format_styles(from_components(*COMPONENTS, theme=THEMES[0])))
SPACE = f"{THEMES[0].sizes.l} {THEMES[0].sizes.xxl}"
GAP = str(THEMES[0].sizes.xl)
LIMIT = "max-inline-size"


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


def get_value(node: Node, name: str) -> str:
    """Get the value of a property, with the values of variables in it."""
    value = get_style(node, name)
    while found := re.fullmatch(r"var\((--[\w-]+)(?:, (.*))?\)", value):
        value = get_inherited(node, found[1])
        if value in ("", "initial"):
            value = found[2] or ""
    return value


def get_space(node: Node) -> str:
    """Get the space around the content of the element."""
    return get_value(node, "padding")


def get_gap(node: Node) -> str:
    return get_value(node, "margin-block-start")


def get_selectors(theme: Theme) -> Iterator[str]:
    for rules in (
        looks.get_plain_elements(theme),
        looks.get_narrow_elements(theme),
        looks.get_printed_elements(),
    ):
        for key in rules:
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

    # An element without a class after one with a class is seldom in a long list
    rare = f"{looks._MIXED_PARENT} > :where([class]) + {looks._PLAIN}"
    selectors = [*get_selectors(LightTheme())]
    assert rare in selectors
    for selector in selectors:
        if selector != rare:
            assert not [*find_parents_with_has(selector)], selector


@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: theme.name)
def test_rules_have_no_specificity(theme: Theme) -> None:
    rules: Any = looks.get_plain_elements(theme)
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
    assert table_rule.items() >= looks.get_table().items()
    assert plain[":where(table)"].items() >= looks.get_table().items()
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
    assert get_space(find(root, "main")) == SPACE
    assert get_space(find(root, "section")) == "0"
    assert get_gap(find(root, "section", 1)) == GAP

    root = get_page(main(h1("Title"), section(p("One")), div(p("Two"))))
    assert get_space(find(root, "main")) == SPACE
    assert get_space(find(root, "section")) == "0"
    assert get_space(find(root, "div")) == "0"


def test_space_of_an_element_around_the_page() -> None:
    root = get_page(div(header(h1("Shop")), div(p("Text")), footer(p("End"))))
    around, inner = find(root, "div"), find(root, "div", 1)
    assert get_space(around) == "0"
    assert get_space(find(root, "header")) == get_space(inner) == SPACE
    assert get_space(find(root, "footer")) == SPACE

    root = get_page(div(h1("Shop"), main(p("Text"))))
    assert get_space(find(root, "div")) == SPACE
    assert get_space(find(root, "main")) == "0"


def test_space_between_components() -> None:
    """Components have it only next to something else."""
    root = get_page(main(h1("Title"), Box("One"), Box("Two"), div(p("Three"))))
    assert [get_gap(find(root, "div", index)) for index in range(3)] == [GAP] * 3
    root = get_page(main(Box("One"), Box("Two")))
    assert get_gap(find(root, "div", 1)) == "0"
    root = get_page(main(h1("Title"), Cluster(Box("One"), Box("Two"))))
    assert get_gap(find(root, "div", 1)) == "0"
    root = get_page(h1("Title"), div(p("One")), div(p("Two")))
    assert [get_gap(find(root, "div", index)) for index in range(2)] == [GAP] * 2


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
    assert get_gap(find(root, "table")) == "0"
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


def test_no_space_at_the_sides_of_paper() -> None:
    """Paper has its own margins, so a wide table would only lose a column."""
    [around, navbar] = looks.get_printed_elements()
    css = format_styles(from_components(HtmlPage, theme=LightTheme()))
    assert isinstance(navbar, str)
    assert all(selector in css for selector in (*around, navbar))
    off = LightTheme(style_plain_elements=False)
    assert around[0] not in format_styles(from_components(HtmlPage, theme=off))
    for root in (get_page(p("A")), get_page(main(p("A"))), get_page(Stack(p("A")))):
        padded = [node for node in root.walk() if get_space(node) not in ("", "0")]
        assert padded
        assert all(any(match(node, part) for part in around) for node in padded)


def test_wide_tables_scroll_on_phones() -> None:
    [selector] = looks.get_narrow_elements(LightTheme())
    assert isinstance(selector, str)
    css = format_styles(from_components(HtmlPage, theme=LightTheme()))
    [media] = [line for line in css.splitlines() if line.startswith("@media screen")]
    assert selector in media
    root = get_page(main(table()), Table(TableHead("A"), TableRow("1")))
    assert match(find(root, "table"), selector)
    # The component has an element around that scrolls
    assert not match(find(root, "table", 1), selector)


def test_module_of_values_has_no_components() -> None:
    """Importing the pages must not add styles of other components to every page."""
    assert not [x for x in vars(looks).values() if hasattr(x, "styles")]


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
    rules: Any = looks.get_plain_elements(LightTheme())
    later = [*rules][[*rules].index(OWN_LAYOUTS) + 1 :]
    margins = [
        key
        for key in later
        if any("margin" in name and value != "0" for name, value in rules[key].items())
    ]
    # The space between a checkbox and its text
    assert margins[0].startswith(f":where({looks._CHOICES}")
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
    assert get_style(find(root, "button", 1), "margin-inline-start") in ("", "0")
    # The container itself has the space around it, and so do others
    if "style" in own:
        assert get_gap(find(root, "div")) == GAP
    root = get_page(main(h1("Title"), div(*children, style={"flex": "1"})))
    assert get_gap(find(root, "p", 1)) == GAP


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


def test_definitions_have_no_space_in_a_grid() -> None:
    children = dt("A"), dd("1"), dt("B"), dd("2")
    root = get_page(dl(*children))
    assert get_gap(find(root, "dt", 1)) not in ("", "0")
    root = get_page(dl(*children, style={"display": "grid"}))
    assert get_gap(find(root, "dt", 1)) == get_gap(find(root, "dd")) == "0"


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
    assert (get_inherited(node, "--ludic-form-gap") == "0") is is_row


def test_form_in_a_menu_or_a_cell_stays_as_it_was() -> None:
    search = form(SEARCH, button("Search"))
    for page in (get_page(nav(search)), get_page(table(tr(td(search))))):
        assert get_inherited(find(page, "form"), "--ludic-form-gap") == ""


def test_buttons_in_a_cell_can_wrap() -> None:
    root = get_page(table(tr(td(button("Edit"), form(button("Delete"))))))
    first = find(root, "button")
    assert get_style(first, "margin-inline-end") not in ("", "0")
    assert get_style(find(root, "form"), "margin-inline-start") == "0"
    root = get_page(table(tr(td(button("Edit")))))
    assert get_style(find(root, "button"), "margin-inline-end") in ("", "0")


@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: theme.name)
def test_tables_are_as_wide_as_they_need(theme: Theme) -> None:
    css = format_styles(from_components(*COMPONENTS, theme=theme))
    wide = "max-inline-size: calc-size(max-content, max(size, 70ch));"
    many = "table:has(> thead > tr > th:nth-child(8))"
    # Browsers without calc-size skip it and keep the rule before it
    assert css.index(many) < css.index(wide)
    assert css.count(wide) == css.count(many) == 1

    off = theme.with_plain_elements(False)
    css = format_styles(from_components(*COMPONENTS, theme=off))
    assert "calc-size" not in css
    assert ".cluster)" not in css.partition("@media")[0]


def test_wide_table_has_many_columns() -> None:
    [(key, rule)] = [x for x in RULES if ":has(> thead > tr > th" in x[0]]
    assert rule == {"max-inline-size": "max-content"}
    for columns, is_wide in ((7, False), (8, True), (11, True)):
        head = tr(*(th("Name") for _ in range(columns)))
        root = get_page(table(thead(head), tbody(tr(td("Ann")))))
        assert match(find(root, "table"), key) is is_wide


@pytest.mark.parametrize(
    ("element", "is_container"),
    [
        (section("x"), True),
        (article("x"), True),
        (aside("x"), True),
        (Cluster("x"), True),
        (ul(li("x"), class_="cards"), True),
        (ul(li("x"), style={"display": "grid"}), True),
        (ul(li("x")), False),
        (p("x"), False),
        (form("x"), False),
        (span("x"), False),
    ],
)
def test_containers_have_no_limit(element: BaseElement, is_container: bool) -> None:
    limit = get_style(find(get_page(main(element)), "main").children[0], LIMIT)
    assert limit == ("none" if is_container else str(THEMES[0].measure))


def test_buttons_of_the_catalog_stay_as_they_were() -> None:
    root = get_page(Form(Button("Save"), Button("Cancel")))
    assert get_style(find(root, "button", 1), "margin-inline-start") == "0"
    root = get_page(table(tr(td(Button("Edit"), Button("Delete")))))
    assert get_style(find(root, "button"), "margin-inline-end") in ("", "0")


def test_fields_on_phones_are_as_wide_as_the_form() -> None:
    for theme in THEMES:
        css = format_styles(from_components(HtmlPage, theme=theme))
        [narrow] = [x for x in css.splitlines() if "(max-width: 48em)" in x]
        for tag in ("input", "select", "textarea"):
            assert f" {tag} {{ max-inline-size: 100%; }}" in narrow
