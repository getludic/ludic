"""The rows of tables in Chrome: all texts of a row stand on one line.

Only a browser knows where the line of a cell is, so without Chrome this is skipped, see
``test_words_in_browser.py``.
"""

import asyncio
from typing import Any, get_args

import pytest

from looks.render import CAN_RUN, HTML, Chrome
from ludic.catalog import (
    Badge,
    Body,
    Button,
    Card,
    Cluster,
    Head,
    HtmlPage,
    Table,
    TableHead,
    TableRow,
)
from ludic.html import a, b, br, div, img, input, main, p, span, table, td, tr
from ludic.styles.themes import LightTheme, Look

pytestmark = pytest.mark.skipif(not CAN_RUN, reason="needs Chrome")

PICTURE = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg'/%3E"


def create_cells() -> dict[str, Any]:
    picture = img(src=PICTURE, alt="", width=64, height=48)
    return {
        "button": Button("Text"),
        "small button": Button("Text", classes=["small"]),
        "more lines": ["Text", br(), "Second line"],
        "large": b("Text", style={"font-size": "1.8rem"}),
        "badge": Badge("Text"),
        "card": Card(p("Text"), p("More")),
        "buttons": Cluster(Button("Text"), Button("Other")),
        "name after a picture": [picture, " Text"],
        "row with a picture": Cluster(picture, span("Text")),
        "row with a link": Cluster(a(picture, href="/"), a("Text", href="/")),
        # The middle of these is at the text
        "picture": picture,
        "picture in a link": a(picture, href="/"),
        "picture in a div": div(picture),
        "field": input(value="Text", name="x", aria_label="x"),
    }


# How far the text of the cell, or the middle of its picture, is from the first text
CODE = """[...document.querySelectorAll("tr[id]")].map((row) => {
  const range = document.createRange();
  const find = (cell) => {
    const texts = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
    while (texts.nextNode()) if (texts.currentNode.data.trim() === "Text") {
      const line = document.createElement("span");  // Its lower edge is on the line
      line.style.cssText = "display: inline-block; width: 0; height: 0";
      texts.currentNode.before(line);
      const y = line.getBoundingClientRect().bottom;
      line.remove();
      return y;
    }
    const box = cell.querySelector("img, input").getBoundingClientRect();
    return (box.top + box.bottom) / 2 + 5;
  };
  return [row.id, find(row.cells[1]) - find(row.cells[0])];
})"""


async def measure(pages: dict[str, HtmlPage]) -> dict[str, dict[str, float]]:
    files = {name: (HTML, page.to_html().encode()) for name, page in pages.items()}
    async with Chrome(files) as chrome:
        tab = await chrome.open_tab()
        found = {}
        for name in pages:
            await chrome.show(tab, name, 1000, 900)
            found[name] = dict(await chrome.run(tab, CODE))
        return found


def test_texts_of_a_row_are_on_one_line() -> None:
    def create_page(look: Look | None, *children: Any, compact: bool) -> HtmlPage:
        theme = LightTheme(look=look)
        return HtmlPage(Head(theme=theme), Body(main(*children)), compact=compact)

    cells = create_cells()
    rows = [TableRow("Text", td(cell), id=key) for key, cell in cells.items()]
    plain = table(*(tr(td("Text"), td(cell), id=key) for key, cell in cells.items()))
    looks = [None, *(x for x in get_args(Look.__value__) if x != "1.6")]
    pages = {
        f"{look}-{compact}": create_page(
            look, Table(TableHead("A", "B"), *rows), compact=compact
        )
        for look in looks
        for compact in (False, True)
    }
    pages["plain"] = create_page(None, plain, compact=False)
    for name, found in asyncio.run(measure(pages)).items():
        assert found.keys() == cells.keys()
        assert {k: v for k, v in found.items() if abs(v) > 2.5} == {}, name

    # Finished applications keep their tables, where a cell is in the middle of the row
    old = {"old": create_page("1.6", Table(TableHead("A", "B"), *rows), compact=False)}
    assert abs(asyncio.run(measure(old))["old"]["more lines"]) > 5
