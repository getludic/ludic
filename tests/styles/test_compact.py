"""Pages of tools, loud badges, and the size of letters that counts once."""

import re
from random import Random
from typing import Any

import pytest

from ludic.catalog.badges import Badge
from ludic.catalog.buttons import Button, ButtonLink
from ludic.catalog.cards import Card
from ludic.catalog.forms import ChoiceField, Form, InputField
from ludic.catalog.layouts import Cluster, Sidebar, Stack, WithSidebar
from ludic.catalog.lists import Item, List
from ludic.catalog.messages import Message, Title
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.catalog.stats import Stat
from ludic.catalog.tabs import Tab, Tabs
from ludic.html import (
    a,
    button,
    details,
    div,
    form,
    h1,
    h2,
    input,
    main,
    p,
    summary,
    table,
    td,
    tr,
)
from ludic.styles import format_styles
from ludic.styles.collect import collect_styles, from_components
from ludic.styles.themes import (
    Colors,
    DarkTheme,
    Fonts,
    Headers,
    LightTheme,
    Sizes,
    Theme,
)
from ludic.styles.types import Color
from ludic.styles.utils import get_contrast
from ludic.types import AnyChildren

from .cascade import Node, Page, get_specificity, parse_css, parse_html

COMPONENTS: Any = [
    *(HtmlPage, Badge, Button, Card, Form, InputField, Message, Stat, WithSidebar),
]
MORE: Any = [ButtonLink, ChoiceField, Cluster, Item, Stack, Tabs]


def get_compact(theme: Theme) -> dict[str, str]:
    """Get the values of the variables in a compact page."""
    styles = collect_styles(COMPONENTS, theme)
    rule = styles.rules[".compact"]
    return {
        key.removeprefix("--ludic-"): styles.variables[
            value.removeprefix("var(--ludic-").removesuffix(")")
        ]
        for key, value in rule.items()
        if key.startswith("--ludic-")
    }


def show(*children: AnyChildren, compact: bool = True) -> Page:
    css = format_styles(from_components(*COMPONENTS, theme=LightTheme()))
    page = HtmlPage(*children, compact=compact)
    return Page(parse_html(page.to_html()), parse_css(css, has_all=True))


def find(page: Page, name: str) -> Node:
    (node,) = [
        x
        for x in page.root.walk()
        if x.tag == name or name in x.attrs.get("class", "").split()
    ]
    return node


def test_the_body_gets_the_class() -> None:
    page = HtmlPage("Text", load_styles=False, compact=True)
    assert '<body class="compact">Text</body>' in page.to_html()
    for value in (False, None):
        html = HtmlPage("Text", load_styles=False, compact=value).to_html()
        assert "<body>Text</body>" in html
    body = Body("Text", compact=True, classes=["own"], htmx_path="/x.js")
    assert '<body class="own compact">' in HtmlPage(Head(), body).to_html()


def test_the_values_are_smaller() -> None:
    values = get_compact(LightTheme())
    assert values["sizes-l"] == str(Sizes().l * 0.6)
    assert (
        values["headers-h1-size"]
        == "min(clamp(1.8rem, 1.8rem + 0.9vw, 2.75rem), 1.5rem)"
    )
    assert len([x for x in values if x.startswith("sizes-")]) == 11
    # They follow the theme, and headings never get larger
    own = LightTheme(sizes=Sizes() * 0.5, headers=Headers(h1="1.2rem"))
    values = get_compact(own)
    assert values["sizes-l"] == str(Sizes().l * 0.5 * 0.6)
    assert values["headers-h1-size"] == "min(1.2rem, 1.5rem)"


def test_no_value_is_the_variable_itself() -> None:
    """In the class, ``--x: calc(var(--x) * 0.6)`` would be no value at all."""
    styles = collect_styles(COMPONENTS, LightTheme())
    for key, value in styles.rules[".compact"].items():
        assert f"var({key})" not in value
        for name in re.findall(r"var\(--ludic-([\w-]+)\)", value):
            assert "var(" not in styles.variables[name]


def test_themes_have_the_same_rules() -> None:
    light, dark = (collect_styles(COMPONENTS, x) for x in (LightTheme(), DarkTheme()))
    assert light.rules == dark.rules


def test_a_sentence_is_a_strip_only_in_a_compact_page() -> None:
    sizes = LightTheme().sizes
    message = Message("Owes 14 EUR", kind="warning")
    page = show(message)
    style = page.styles[find(page, "content")]
    assert style["padding"] == f"{sizes.xxs} {sizes.s}"
    assert style["font-weight"] == "bold"
    assert page.background(find(page, "content")) == (251, 237, 208)
    page = show(Message("Saved", kind="success"))
    assert "font-weight" not in page.styles[find(page, "content")]

    longer = Message(p("One."), p("Two."), kind="danger")
    page = show(longer)
    assert "font-weight" not in page.styles[find(page, "content")]
    with_title = Message(Title("Not paid"), "Owes 14 EUR", kind="warning")
    for page in (show(message, compact=False), show(with_title)):
        style = page.styles[find(page, "content")]
        assert style["padding-block"] == sizes.s
        assert style["padding"] == "0" and "font-weight" not in style


def test_buttons_at_the_side_fill_it() -> None:
    def create(*children: AnyChildren) -> WithSidebar:
        return WithSidebar(p("Text"), Sidebar(form(*children)))

    page = show(create(input(type="hidden", name="x"), Button("Check in")))
    assert page.styles[find(page, "form")]["display"] == "grid"
    assert page.styles[find(page, "form")]["margin"] == "0"
    page = show(create(input(name="x"), button("Search")))
    assert page.styles[find(page, "form")].get("display") != "grid"
    page = show(create(Button("Check in")), compact=False)
    assert page.styles[find(page, "form")].get("display") != "grid"


def test_a_checkbox_keeps_its_size() -> None:
    styles = collect_styles(COMPONENTS, LightTheme())
    assert styles.variables["checkbox"] == str(Sizes().m)
    assert "--ludic-checkbox" not in styles.rules[".compact"]


def test_a_problem_is_louder_than_a_good_state() -> None:
    random = Random(5)  # noqa: S311
    themes: list[Theme] = [LightTheme(), DarkTheme()]
    for _ in range(300):
        colors = {x: f"#{random.randrange(1 << 24):06x}" for x in ("danger", "warning")}
        themes += [
            LightTheme(colors=Colors(**colors)),
            DarkTheme(colors=Colors(**colors)),
        ]
    for theme in themes:
        rules: Any = from_components(Badge, theme=theme)
        danger, warning = (rules[f".badge:where(.{x})"] for x in ("danger", "warning"))
        for rule in (danger, warning):
            text, area = rule["color"], rule["background-color"]
            assert get_contrast(text, area) >= 4.5
            assert rule["font-weight"] == "bold"
        # White on red, and dark on a light color
        assert get_contrast(danger["background-color"], "#fff") >= 4.5
        assert get_contrast(warning["background-color"], "#000") >= 7
        for kind in ("success", "info"):
            assert "font-weight" not in rules[f".badge:where(.{kind})"]


@pytest.mark.parametrize("size", ["1.125rem", "18px", "1.125em"])
def test_the_size_of_the_text_counts_once(size: str) -> None:
    """The page has it, so everything in it has only a part of it."""
    theme = LightTheme(fonts=Fonts(size=size))
    rules: Any = from_components(*COMPONENTS, theme=theme)
    assert rules["html"]["font-size"] == size
    sizes = {
        key: value["font-size"]
        for key, value in rules.items()
        if isinstance(value, dict) and value.get("font-size") == size
    }
    assert sizes == {"html": size}
    assert rules[".btn"]["font-size"] == "1em"
    assert rules[".badge"]["font-size"] == "0.9em"


def test_headings_use_the_variables() -> None:
    styles = collect_styles(COMPONENTS, LightTheme())
    assert styles.rules["h1"]["font-size"] == "var(--ludic-headers-h1-size)"
    assert show(h1("Text"), h2("Text")).styles
    assert Color(styles.variables["badges-danger"]).rgb == (179, 48, 42)


WIDE = "@container ludic-rows (min-width: 56rem)"
COLUMN = "@container ludic-rows (min-width: 30rem)"
FINGER = "@media (pointer: coarse)"
ROW: Any = {
    "note": Stack(p("17:00"), a("+44 1632 960 501", href="tel:+441632960501")),
    "side": Badge("Late", kind="warning"),
}


def show_work(*children: AnyChildren, compact: bool = True, at: str = "") -> Page:
    """Show a page, also with the rules that are only for wide lists or for fingers."""
    theme = LightTheme()
    css = format_styles(from_components(*COMPONENTS, *MORE, theme=theme))
    lines = []
    for line in css.splitlines():
        if at and line.startswith(at):
            rules = line.removeprefix(f"{at} {{ ").removesuffix(" }")
            lines += [f"{x} }}" for x in rules.removesuffix(" }").split(" } ")]
        else:
            lines.append(line)
    html = HtmlPage(*children, compact=compact).to_html()
    page = Page(parse_html(html), parse_css("\n".join(lines), has_all=True))
    names = collect_styles(COMPONENTS, theme).variables
    page.values = {key: str(value) for key, value in names.items()}
    return page


def test_a_row_is_one_line_in_a_wide_list() -> None:
    items = Item("Jan", **ROW), Item("Only a name"), Item("No note", side="1")
    page = show_work(List(*items), at=WIDE)
    styles = page.styles
    box = find(page, "ul")
    assert styles[box]["container"] == "ludic-rows / inline-size"
    # A list in a row is as wide as its content, which a container does not know
    cluster = show_work(Cluster(List(*items)), at=WIDE)
    assert "container" not in cluster.styles[find(cluster, "ul")]

    first, *others = [x for x in page.root.walk() if "entry-name" in str(x.attrs)]
    assert first.parent and styles[first.parent]["display"] == "flex"
    assert styles[first]["flex"] == "0 0 14rem"
    # Without a note, a long name has the whole line
    assert not [x for x in others if "flex" in styles[x]]
    assert styles[find(page, "entry-note")]["margin"] == "0"

    # In a narrow list, the note is below the name, and its parts next to each other
    page = show_work(List(*items))
    name = find(show_work(List(items[0])), "entry-name")
    assert name.parent and "flex" not in page.styles[find(page, "entry-note")]
    assert page.styles[find(page, "stack")]["flex-flow"] == "row wrap"
    page = show_work(List(*items), compact=False, at=WIDE)
    assert "flex-flow" not in page.styles[find(page, "stack")]
    assert "container" not in page.styles[find(page, "ul")]


def test_badges_end_at_the_edge_of_the_list() -> None:
    """As the line below a row, a price or a button. Their notes are equally wide."""

    def get_side(side: AnyChildren, compact: bool = True) -> dict[str, str]:
        page = show_work(List(Item("Jan", side=side)), compact=compact, at=COLUMN)
        return page.styles[find(page, "entry-side")]

    badge = get_side(Badge("Late"))
    assert badge["text-align"] == "end" and badge["min-inline-size"] == "6.5rem"
    for side in (get_side("12 EUR"), get_side(Badge("Late"), compact=False)):
        assert side["text-align"] == "end" and "min-inline-size" not in side
    # Also if several things are below each other
    for part in (Badge("Late"), Button("Give back")):
        page = show_work(List(Item("Jan", side=Stack("Since Monday", part))), at=COLUMN)
        [name] = part.classes
        assert page.styles[find(page, name)]["align-self"] == "flex-end"


def test_nothing_is_too_low_to_press() -> None:
    choices = ChoiceField(
        choices=[("now", "Now"), ("later", "Later")], label="When", name="when"
    )
    content = (
        Button("Small", classes=["small"]),
        ButtonLink("Link", to="/"),
        Cluster(a("Show all", href="/")),
        details(summary("Done"), "Text"),
        Tabs(Tab("One", label="First"), Tab("Two", label="Second")),
        Form(choices),
    )
    names = ("small", "btn", "a", "summary", "tab-label", "label")
    for at, height in (("", "32px"), (FINGER, "44px")):
        page = show_work(*content, at=at)
        found = [
            x
            for x in page.root.walk()
            if x.tag in names or {*names} & {*x.attrs.get("class", "").split()}
        ]
        assert len(found) == 8
        for node in found:
            assert page.styles[node]["min-block-size"] == "var(--_ludic-press)", node
        assert page.styles[find(page, "body")]["--_ludic-press"] == height
    page = show_work(*content, compact=False)
    assert not [x for x in page.styles.values() if "min-block-size" in x]


def test_a_link_in_a_row_has_a_higher_place_to_press() -> None:
    def get(*children: AnyChildren) -> list[str | None]:
        page = show_work(*children)
        links = [x for x in page.root.walk() if x.tag == "a"]
        return [page.styles[x].get("padding-block") for x in links]

    high = "calc((var(--_ludic-press) - 1em) / 2)"
    link = a("Jan", href="/")
    assert get(List(Item(link, note=p("Call ", link)))) == [high, high]
    assert get(table(tr(td(link)))) == [high]
    # These are high enough, and a link in a text would cover the lines around it
    assert high not in get(
        p(link), List(Item("Jan", note=Cluster(link), side=ButtonLink("Go", to="/")))
    )


def test_the_search_of_a_page_is_its_main_tool() -> None:
    def get(*children: AnyChildren, compact: bool = True) -> dict[str, str]:
        page = show_work(main(*children), compact=compact)
        return page.styles[find(page, "form")]

    search = Form(InputField(type="search", name="q", label="Name"))
    for content in ((search,), (h1("Visitors"), p("Today"), search)):
        style = get(*content)
        assert style["font-size"] == "1.15em"
        assert style["--_ludic-form-width"] == "100%"
        assert "font-size" not in get(*content, compact=False)
    assert "font-size" not in get(div(search))
    assert "font-size" not in get(Form(InputField(name="q", label="Name")))


def test_the_first_row_does_not_touch_the_buttons_above() -> None:
    def get(*children: AnyChildren, compact: bool = True) -> str | None:
        page = show_work(main(*children), compact=compact)
        return page.styles[find(page, "ul")].get("margin-block-start")

    space = str(LightTheme().sizes.xxl)
    rows = List(Item("A", note="B"))
    buttons = Cluster(Button("All"), Button("Done"))
    assert get(buttons, rows) == space
    # A heading belongs to its rows, and other lists have no rows
    for before, content in (h2("Work"), rows), (buttons, List("A")):
        assert get(before, content) != space
    assert get(buttons, rows, compact=False) != space


def test_the_title_of_a_card_does_not_touch_the_form() -> None:
    def get(*children: AnyChildren, compact: bool = True) -> str | None:
        page = show(Card(*children), compact=compact)
        return page.styles[find(page, "form")].get("margin-block-start")

    space = str(LightTheme().sizes.xl)
    title, fields = h2("Somebody calls"), Form(InputField(label="House"))
    assert get(title, fields) == space
    assert get(fields) != space
    assert get(title, fields, compact=False) != space


def test_buttons_in_the_note_of_a_row_have_their_own_line() -> None:
    def get(child: AnyChildren) -> str | None:
        note = Stack("Mill Lane 4", child)
        page = show_work(main(List(Item("A", note=note))), compact=True)
        (stack,) = (
            x for x in page.root.walk() if x.attrs.get("class", "").startswith("stack")
        )
        return page.styles[stack.children[-1]].get("inline-size")

    names = Cluster("Give it to", Button("Milan"), Button("Olu"))
    for child in names, form(names):
        assert get(child) == "100%"
    # Badges, and a form with only a button, stay next to the address
    for other in Cluster(Badge("New")), form(button("Delete")):
        assert get(other) != "100%"


def test_a_class_of_an_application_wins() -> None:
    """No rule for a compact page is stronger than one class and its elements."""
    css = format_styles(from_components(*COMPONENTS, *MORE, theme=LightTheme()))
    selectors = re.findall(r"(?:^|[{}] )(\.compact [^{}]*) \{", css, re.MULTILINE)
    assert len(selectors) > 12
    for selector in selectors:
        assert get_specificity(selector)[:2] <= (0, 1), selector
