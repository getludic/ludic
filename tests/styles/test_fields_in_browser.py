"""Rows with a field and a button in Chrome: the button is on the line of the field.

Only a browser knows where they are, so without Chrome this is skipped, see
``test_words_in_browser.py``.
"""

import asyncio
from typing import Any, get_args

import pytest

from looks.render import CAN_RUN, HTML, Chrome
from ludic.catalog import (
    Body,
    Button,
    Cluster,
    Fields,
    Form,
    Head,
    HtmlPage,
    Link,
    NavBar,
    Pagination,
    Table,
    TableHead,
    TableRow,
)
from ludic.html import div, input, label, main
from ludic.styles.themes import LightTheme, Look

pytestmark = pytest.mark.skipif(not CAN_RUN, reason="needs Chrome")

LONG = "How many people come with you to the summer party of the club"


def create_rows() -> dict[str, Any]:
    field = Fields({})
    wrong = Fields({}, {"a": "Enter a name."})
    select, go = field("s", options=["One", "Two"]), Button("Go")
    number = field("n", type="number")
    rows = {
        "label": (field("a"), go),
        "no label": (field("a", label=None), go),
        "error": (wrong("a"), go),
        "error without a label": (wrong("a", label=None), go),
        "select": (select, go),
        "short": (number, go),
        "short with an error": (wrong("a", type="number"), go),
        "two": (number, select, go),
        "two with an error": (wrong("a", type="number"), select, go),
        "long label": (field("n", type="number", label=LONG), number, go),
        "dates": (field("d", type="date"), field("t", type="time"), go),
        "file": (field("f", type="file"), go),
        "range": (field("r", type="range"), go),
        "color": (field("c", type="color"), go),
        "text": (field("x", type="textarea"), go),
        "checkbox": (field("k", type="checkbox", label="Only new"), go),
        "checkbox with an error": (wrong("a", type="checkbox"), go),
        "radio": (field("o", type="radio", options=["One", "Two"]), go),
        "radio with an error": (wrong("a", type="radio", options=["One", "Two"]), go),
        "plain": (label("Name", input(name="q")), go),
    }
    return {
        **{name: Cluster(*row) for name, row in rows.items()},
        **{f"{name} in a form": Form(Cluster(*row)) for name, row in rows.items()},
        **{f"{name} in a filter": Form(*x, method="get") for name, x in rows.items()},
        "table": Table(TableHead("A"), TableRow(Cluster(number, go))),
        "bar": NavBar(Link("Shop", to="/"), Cluster(field("q"), go)),
        "pages": Cluster(Pagination(page=2, pages=5, url="/"), number, go),
        "own": Cluster(field("a"), go, align="start"),
    }


# How far the middle of the button is from that of the fields on its line, none if it is
# alone there.
CODE = """[...document.querySelectorAll("main > [id]")].map((row) => {
  const middle = (box) => (box.top + box.bottom) / 2;
  const button = row.querySelector("button").getBoundingClientRect();
  // Of radio buttons below each other, the last one
  const fields = [...row.querySelectorAll("input, select, textarea")]
    .filter((x) => x.type !== "radio" || !x.parentElement.matches(":has(~ div)"))
    .map((x) => x.getBoundingClientRect())
    .filter((x) => x.right <= button.left + 1 && x.bottom > button.top - 3
      && x.top < button.bottom + 3);
  return [row.id, fields.map((x) => middle(button) - middle(x))];
})"""


async def measure(
    pages: dict[str, HtmlPage], width: int
) -> dict[str, dict[str, list[float]]]:
    files = {name: (HTML, page.to_html().encode()) for name, page in pages.items()}
    async with Chrome(files) as chrome:
        tab = await chrome.open_tab()
        found = {}
        for name in pages:
            await chrome.show(tab, name, width, 900)
            found[name] = dict(await chrome.run(tab, CODE))
        return found


def test_a_color_is_wide_enough() -> None:
    """Without its padding, only a line of the color would be left."""
    choice = Fields({})("c", type="color")
    rows = Cluster(choice, Button("Go")), Form(Cluster(choice)), Form(choice)
    looks = [None, *(x for x in get_args(Look.__value__) if x != "1.6")]
    code = """[...document.querySelectorAll("[type=color]")].map((x) => {
      const style = getComputedStyle(x);
      return x.clientWidth - parseFloat(style.paddingLeft) * 2;
    })"""

    async def get_widths() -> list[list[float]]:
        pages = {
            str(x): HtmlPage(Head(theme=LightTheme(look=x)), Body(main(*rows)))
            for x in looks
        }
        files = {x: (HTML, page.to_html().encode()) for x, page in pages.items()}
        async with Chrome(files) as chrome:
            tab = await chrome.open_tab()
            found = []
            for name in pages:
                await chrome.show(tab, name, 390, 900)
                found.append(await chrome.run(tab, code))
            return found

    for widths in asyncio.run(get_widths()):
        assert len(widths) == 3 and min(widths) > 30


@pytest.mark.parametrize("width", [1440, 390])
def test_a_button_is_on_the_line_of_the_field(width: int) -> None:
    rows = [div(row, id=name) for name, row in create_rows().items()]

    def create_page(look: Look | None, compact: bool = False) -> HtmlPage:
        theme = LightTheme(look=look)
        return HtmlPage(Head(theme=theme), Body(main(*rows)), compact=compact)

    looks = [None, *(x for x in get_args(Look.__value__) if x != "1.6")]
    pages = {f"{x}-{y}": create_page(x, y) for x in looks for y in (False, True)}
    for name, found in asyncio.run(measure(pages, width)).items():
        # The application wins
        assert all(x < -10 for x in found.pop("own")), name
        assert {k: v for k, v in found.items() if any(abs(x) > 2 for x in v)} == {}, (
            name
        )
        # Only on a phone, the button of a filter is next to its fields
        for key, distances in found.items():
            is_filter = key.endswith("filter")
            if key.startswith("short") if width == 390 else not is_filter:
                assert distances, (name, key)

    # Finished applications keep their rows
    old = asyncio.run(measure({"old": create_page("1.6")}, 1440))["old"]
    assert abs(old["label"][0]) > 10
