"""Items of a list with a note and a side."""

from typing import Any

import pytest

from ludic.catalog.badges import Badge
from ludic.catalog.buttons import Button, ButtonLink
from ludic.catalog.icons import Icon
from ludic.catalog.layouts import Cluster, Frame, Stack
from ludic.catalog.lists import Item, List, NumberedList
from ludic.catalog.messages import Message
from ludic.catalog.pages import HtmlPage
from ludic.html import a, b, button, div, form, h3, img, li, p, picture, ul
from ludic.styles import format_styles
from ludic.styles.collect import from_components
from ludic.styles.themes import LightTheme
from ludic.svg import svg

from .cascade import Node, Page, parse_css, parse_html

THEME = LightTheme()
CSS = parse_css(
    format_styles(
        from_components(
            *(HtmlPage, Item, Badge, Button, Cluster, Frame, Icon, Message, Stack),
            theme=THEME,
        )
    ),
    has_all=True,
)


def show(content: Any) -> Page:
    return Page(parse_html(HtmlPage(content).to_html()), CSS)


def find(page: Page, name: str) -> list[Node]:
    return [
        x
        for x in page.root.walk()
        if x.tag == name or name in x.attrs.get("class", "").split()
    ]


def get(page: Page, name: str, prop: str) -> str | None:
    (node,) = (x for x in page.root.walk() if x.attrs.get("id") == name)
    return page.styles[node].get(prop)


def test_html_of_an_item() -> None:
    assert Item("a", b("b"), id="x", class_="y").to_html() == (
        '<li id="x" class="y">a<b>b</b></li>'
    )
    assert Item("a", note=None, side="").to_html() == "<li>a</li>"
    name = '<div class="entry-name">a<b>b</b></div>'
    note, side = '<div class="entry-note">1</div>', '<div class="entry-side">0</div>'
    for attrs, html in (
        ({"note": 1}, f"<div>{name}{note}</div>"),
        ({"side": 0}, f"<div>{name}</div>{side}"),
        ({"note": 1, "side": 0}, f"<div>{name}{note}</div>{side}"),
    ):
        values: Any = attrs
        assert Item("a", b("b"), id="x", classes=["y"], **values).to_html() == (
            f'<li id="x" class="y entry"><div class="entry-row">{html}</div></li>'
        )
    assert '<div class="entry-side"><img></div>' in Item("a", side=img()).to_html()


def test_html_of_an_item_with_a_picture() -> None:
    bowl, name = img(src="/a.jpg", alt=""), '<div class="entry-name">Bowl</div>'
    row = f'<div class="entry-row"><div>{name}</div><div class="entry-side">€5</div>'
    for text in "Bowl", t"{'Bowl'}":
        assert Item(bowl, text, side="€5").to_html() == (
            f'<li class="entry"><div class="entry-picture">{bowl.to_html()}{row}</div>'
            "</div></li>"
        )
    # As in 1.6, and a picture can be the name
    assert Item(bowl, "Bowl").to_html() == f"<li>{bowl.to_html()}Bowl</li>"
    for item in Item(bowl, side="€5"), Item(None, "Bowl", side="€5"):
        assert "entry-picture" not in item.to_html()
    for first in "Bowl", b("Bowl"), a("Bowl", href="/"), a(bowl, "Bowl", href="/"):
        assert "entry-picture" not in Item(first, "blue", side="€5").to_html()


@pytest.mark.parametrize(
    ("first", "width"),
    [
        (img(src="/a.jpg"), "5em"),
        (a(img(src="/a.jpg"), href="/"), "5em"),
        (Frame(img(src="/a.jpg"), ratio="1/1"), "5em"),
        (picture(img(src="/a.jpg")), "5em"),
        (svg(view_box="0 0 1 1"), "5em"),
        # They have a width of their own
        (img(src="/a.jpg", width=48), None),
        (Icon(src="/a.svg", alt=""), None),
    ],
)
def test_a_picture_is_at_the_left(first: Any, width: str | None) -> None:
    page = show(List(Item(first, "Bowl", note="Blue", side="€48"), "Vase"))
    [around] = find(page, "entry-picture")
    assert page.styles[around]["align-items"] == "center"
    style, row = (page.styles[x] for x in around.children)
    # Other rows have a line of the same width, and a phone does not change it
    assert (style["flex-shrink"], style.get("inline-size")) == ("0", width)
    assert row["flex"] == "1"
    [box] = find(page, "ul")
    assert page.styles[box]["max-inline-size"] == "none"


@pytest.mark.parametrize("parent", [List, ul, NumberedList])
def test_rows_have_a_line_between_them(parent: Any) -> None:
    page = show(parent(Item("a", side="1"), li("b"), Item("c", note="2")))
    [box] = find(page, "ol" if parent is NumberedList else "ul")
    is_numbered = parent is NumberedList
    assert (page.styles[box].get("list-style") == "none") is not is_numbered
    assert (page.styles[box]["padding-inline-start"] == "0") is not is_numbered
    assert page.styles[box]["max-inline-size"] == "none"
    lines = ["border-block-start" in page.styles[item] for item in find(page, "li")]
    # A list knows its items, so the plain one looks like the others
    assert lines == [False, parent is not ul, True]
    # Browsers do not count an item with another display
    assert not any("display" in page.styles[item] for item in find(page, "li"))


def test_an_item_with_only_a_name_looks_like_the_rows_around() -> None:
    first = Item("a")
    html = List(first, "b", Item("c", note="d")).to_html()
    assert html.count('class="entry-name"') == html.count('class="entry"') == 3
    # The item can be in another list too
    assert "entry" not in List(first).to_html() + str(first.attrs)
    assert "entry" not in List(Item("a", note=None), Item("b", side="")).to_html()


def test_parts_of_rows() -> None:
    message = Message("Sold out", id="m")
    send, more = form(button("Delete"), id="f"), form(button("A"), id="g")
    page = show(List(Item("a", note=message, side=send)))
    assert get(page, "m", "inline-size") == "fit-content"
    # Nothing is after the only button, so it ends where the others do
    assert get(page, "f", "margin-inline-end") is None
    page = show(div(more, p("Text")))
    assert get(page, "g", "margin-inline-end") == str(THEME.sizes.xxs)


def test_a_badge_does_not_break_next_to_a_text() -> None:
    page = show(div(h3("A long heading"), Badge("New", id="x"), class_="own"))
    assert get(page, "x", "flex-shrink") == "0"


def test_a_list_without_rows_is_as_before() -> None:
    page = show(List("a", Item("b")))
    [box] = find(page, "ul")
    assert "list-style" not in page.styles[box]
    assert page.styles[box]["max-inline-size"] == str(THEME.measure)
    page = show(List(Item("a", note="b")))
    [box] = find(page, "ul")
    assert page.styles[box]["max-inline-size"] == str(THEME.measure)


@pytest.mark.parametrize(
    ("side", "place"),
    [
        ("€5", "baseline"),
        (Badge("New"), "baseline"),
        (Button("Go"), "center"),
        (ButtonLink("Go", to="/"), "center"),
        (Cluster(Button("Go")), "center"),
    ],
)
def test_only_a_button_is_in_the_middle(side: Any, place: str) -> None:
    page = show(List(Item(Button("Name"), note=Button("Note"), side=side)))
    [row] = find(page, "entry-row")
    assert page.styles[row]["align-items"] == place


def test_a_wide_side_is_below_the_name_on_a_phone() -> None:
    page = show(List(Item("Clockmakers", side=Badge("Out, back by 14 December"))))
    [row], [side] = find(page, "entry-row"), find(page, "entry-side")
    assert page.styles[row]["flex-wrap"] == "wrap"
    # The name takes the same part in all rows, so a long one does not move a price
    assert page.styles[row.children[0]]["flex"] == "1 1 min(55%, 16rem)"
    # Below the name, there is place for more than a half
    assert page.styles[side]["max-inline-size"] == "max(50%, min(100%, 20rem))"


@pytest.mark.parametrize(
    ("side", "is_state"),
    [
        (t"€{118} a night", True),
        ("25 minutes by bicycle", True),
        (Badge("Sold out"), True),
        (Badge("Not answered yet"), True),
        (Badge(t"Only {3} left"), True),
        # They have the place without a rule
        ("€1,250", False),
        (5, False),
        (Badge("Late"), False),
        ("Out, back by 14 December", False),
        (Badge("Out, back by 14 December"), False),
        (Button("Go"), False),
        (ButtonLink("Go", to="/"), False),
        (Button("Give it back"), False),
        (Badge(b("Not answered yet")), False),
        (Cluster(Badge("New"), Badge("Late")), False),
        (img(), False),
    ],
)
def test_a_state_stays_at_the_side(side: Any, is_state: bool) -> None:
    page = show(List(Item("Clockmakers", side=side)))
    [row], [end] = find(page, "entry-row"), find(page, "entry-side")
    first, last = page.styles[row.children[0]], page.styles[end]
    assert (first.get("flex-basis") == "7rem") is is_state
    # A text can have two lines in its half, and a badge has one
    is_text = is_state and not isinstance(side, Badge)
    half = f"calc(50% - {THEME.sizes.m})"
    assert (last["max-inline-size"] == half) is is_text
    # A word that is longer than a half does not break
    assert (last.get("min-inline-size") == "min-content") is is_text


def test_a_state_is_below_the_name_with_large_letters() -> None:
    css = str(format_styles(from_components(Item, theme=THEME)))
    large = css.partition("@media (max-width: 17rem)")[2]
    assert css.index("flex-basis: 7rem") < css.index("@media (max-width: 17rem)")
    assert ".entry-state > " in large and "{ max-inline-size: 100%;" in large


@pytest.mark.parametrize(
    ("note", "is_smaller"),
    [("Text", True), (t"From {b('Ann')}", True), (Stack("Text", Badge("a")), False)],
)
def test_only_a_text_is_smaller(note: Any, is_smaller: bool) -> None:
    [node] = find(page := show(List(Item("a", note=note))), "entry-note")
    assert (page.styles[node].get("font-size") == "0.9em") is is_smaller
