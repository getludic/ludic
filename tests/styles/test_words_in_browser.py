"""The names of ``Pairs`` in Chrome: no word is broken while its line has a free place.

Only a browser knows how wide a column gets, so without Chrome this is skipped. The path
of another one can be in ``CHROME``, as for ``looks.render``, which checks the same.
"""

import asyncio
from typing import get_args

import pytest

from looks.render import CAN_RUN, CHECK, HTML, Chrome
from ludic.base import BaseElement
from ludic.catalog import (
    Body,
    Card,
    Cluster,
    Head,
    Hero,
    HtmlPage,
    Pairs,
    Sidebar,
    Table,
    TableHead,
    TableRow,
    WithSidebar,
)
from ludic.html import dd, div, dl, dt, h1, main, p
from ludic.styles.themes import LightTheme, Look

pytestmark = pytest.mark.skipif(not CAN_RUN, reason="needs Chrome")

WIDTHS = (320, 390, 1280)
DATA: list[dict[str, str]] = [
    {"Friday": "9 to 17", "Saturday": "9 to 12"},
    {"Where you can park your car on a Saturday": "In the yard behind the old mill"},
    {"Donaudampfschifffahrtsgesellschaft": "Wien"},
    {"E-mail": "marlows.bakery.orders@example-company.com"},
]


def create_page(look: Look | None) -> HtmlPage:
    def create_places(data: dict[str, str], plain: bool) -> list[BaseElement]:
        def facts() -> BaseElement:
            if plain:
                return dl(*([dt(name), dd(value)] for name, value in data.items()))
            return Pairs(data)

        return [
            Hero(h1("Honey"), p("From our own hives."), side=Card(facts())),
            Card(facts()),
            Cluster(facts(), p("Come in")),
            WithSidebar(Sidebar(facts()), div(p("Come in"))),
            Table(TableHead("Shop", "Open"), TableRow("Mill", facts())),
            facts(),
        ]

    places = [create_places(data, plain) for data in DATA for plain in (False, True)]
    return HtmlPage(Head(theme=LightTheme(look=look)), Body(main(*places)))


async def check(html: str) -> list[str]:
    found = []
    async with Chrome({"page": (HTML, html.encode())}) as chrome:
        tab = await chrome.open_tab()
        for width in WIDTHS:
            await chrome.show(tab, "page", width, 900)
            lines = await chrome.run(tab, f"({CHECK})({width})")
            found += [f"{width}: {x}" for x in lines if x.startswith("the word")]
            # A long word breaks, so that it does not make the page wider
            wide = "document.documentElement.scrollWidth"
            if (size := await chrome.run(tab, wide)) > width:
                found.append(f"{width}: the page has {size} px")
    return found


@pytest.mark.parametrize("look", [None, *get_args(Look.__value__)])
def test_names_break_only_without_a_place(look: Look | None) -> None:
    assert asyncio.run(check(create_page(look).to_html())) == []


def test_the_rule_finds_a_broken_word() -> None:
    narrow = "<style>dl.dl { grid-template-columns: 3rem 1fr }</style>"
    page = HtmlPage(Head(), Body(Pairs({"Saturday": "9 to 12"}, classes=["dl"])))
    found = asyncio.run(check(page.to_html().replace("</head>", f"{narrow}</head>")))
    assert len(found) == len(WIDTHS)
    assert 'the word "Saturday" is broken' in found[0]
