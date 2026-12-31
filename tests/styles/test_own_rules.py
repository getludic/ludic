"""The plain CSS of an application wins, also after somebody adds a look."""

import re
from typing import get_args

import pytest

from ludic.catalog.navigation import NavBar
from ludic.catalog.pages import Head, HtmlPage
from ludic.html import (
    a,
    blockquote,
    button,
    dd,
    details,
    div,
    dl,
    dt,
    footer,
    form,
    h1,
    h2,
    input,
    link,
    main,
    p,
    small,
    summary,
    table,
    tbody,
    td,
    th,
    thead,
    tr,
)
from ludic.styles import from_loaded
from ludic.styles.selectors import get_selector_of_look
from ludic.styles.themes import LightTheme, Look, Theme

from .cascade import get_specificity, match, parse_html
from .test_specificity import get_selectors

# The selectors in a file of an application, which a page links to in its head
OWN = (
    "h2, h1 + p, table, th, td, button, input, details, dl, dt, blockquote, a, small, "
    "body, footer"
).split(", ")
LOOKS: tuple[Look | None, ...] = (None, *get_args(Look.__value__))
# Rules of a state and of the page, and one for long lists, which ``match`` cannot read
OTHERS = re.compile(r"::|:focus|:root|:nth-\S*n\s*\+|=' '")


def get_known(theme: Theme) -> set[str]:
    selectors = get_selectors(from_loaded(theme=theme))
    return {x for x in selectors if not OTHERS.search(x)}


def create_page() -> HtmlPage:
    return HtmlPage(
        Head(link(rel="stylesheet", href="/own.css")),
        NavBar(a("Boats", href="/")),
        main(
            h1("Boats"),
            p("All of ", a("them", href="/all")),
            h2("Free today"),
            table(
                thead(tr(th("Name"), th("Price"))),
                tbody(tr(td("Anna"), td("20 €")), tr(td("Vera"), td("30 €"))),
            ),
            form(input(name="name"), button("Send")),
            details(summary("What if it rains?"), "We wait."),
            dl(dt("Open"), dd("From 9 to 5")),
            blockquote("A calm day."),
            p(small("Since 1990")),
        ),
        footer("By the river"),
        title="Boats",
    )


@pytest.mark.parametrize("look", LOOKS)
def test_plain_css_wins(look: Look | None) -> None:
    """A later rule wins over one that is as strong, so none may be stronger."""
    theme = LightTheme(look=look)
    root = parse_html(theme.use(create_page()).to_html())
    selectors = get_known(theme)
    body = next(node for node in root.walk() if node.tag == "body")
    # The bar is a component with a class, also without a look
    nodes = [body, *(node for part in body.children[1:] for node in part.walk())]
    for own in OWN:
        found = [node for node in nodes if match(node, own)]
        assert found, own
        for selector in selectors:
            if get_specificity(selector) > get_specificity(own):
                assert not any(match(x, selector) for x in found), (own, selector)


@pytest.mark.parametrize(
    ("selector", "expected"),
    [
        ("td", ":where(td)"),
        ("tr > :first-child", ":where(tr) > :where(:first-child)"),
        ("main > h2:not(.compact *)", ":where(main) > h2:where(:not(.compact *))"),
        ("dt::after", "dt::after"),
        (":root", ":root"),
        (".card h2", ".card :where(h2)"),
        # Without the class, the element does not fit
        (":is(.card, .box p) h2", ":where(.card, .box p) :where(h2):not(._)"),
        # The button without a class is weak
        (":is(.btn, button)", ".btn, :where(button)"),
        (":is(section, .band) > h2",
         ".band > :where(h2), :where(section) > h2"),
    ],
)  # fmt: skip
def test_selector_of_a_look(selector: str, expected: str) -> None:
    assert get_selector_of_look(selector) == expected


def test_styles_of_the_application_stay_strong() -> None:
    """Only the rules of a look are weak, not those that an application gives."""
    theme = LightTheme(look="pebble", styles={"td": {"padding": "1px"}})
    assert ":where(td):not(._)" in {*get_selectors(from_loaded(theme=theme))}


def test_a_class_is_not_plain() -> None:
    """A look still wins over the catalog where the element has a class."""
    page = parse_html(div(table(tr(td("Anna"))), class_="table").to_html())
    cell = next(node for node in page.walk() if node.tag == "td")
    found = [x for x in get_known(LightTheme(look="blueprint")) if match(cell, x)]
    assert max(map(get_specificity, found)) == (0, 1, 0)
