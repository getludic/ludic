"""Letters and lines in Chrome that something could hide: code blocks and paper.

Only a browser knows where they are, so without Chrome this is skipped, see
``test_words_in_browser.py``.
"""

import asyncio
from collections.abc import Iterable
from typing import Any, get_args

import pytest

from looks.render import CAN_RUN, HTML, Chrome
from ludic.catalog import (
    Body,
    Card,
    CodeBlock,
    Head,
    HtmlPage,
    Switcher,
    Table,
    TableHead,
    TableRow,
)
from ludic.html import div, main, table, tbody, td, th, thead, tr
from ludic.styles.themes import LightTheme, Look

pytestmark = pytest.mark.skipif(not CAN_RUN, reason="needs Chrome")

LOOKS: list[Look | None] = [None, *get_args(Look.__value__)]
PAPER = 1046  # The longer side of A4 without its margins
LONG = "app.add_route('/orders/{id}', lambda request: 'x', methods=['GET', 'POST'])"
CODES = {
    "short": "pip install ludic",
    # The first line is shorter than the longest one, and ends below the button
    "import": "import catalog as c\nfrom ludic.web import LudicApp\n\napp = LudicApp()",
    "stairs": "\n".join(f"{'x' * i} = {i}" for i in range(1, 50, 4)),
    "long": LONG * 3,
    "long first": f"{LONG}\nb = 2",
}
LABEL = "src/customers/orders/invoices/templates/the-name-of-a-file.py"

# The letters that are below the button, from the left end to the right one
COVERED = """[...document.querySelectorAll(".code-block")].flatMap((block) => {
  const button = block.querySelector(".copy-button"), pre = block.querySelector("pre");
  if (!button) return [];
  let found = "";
  for (const left of [0, 30, 60, 1e5]) {
    pre.scrollLeft = left;
    const area = button.getBoundingClientRect();
    const end = pre.getBoundingClientRect().right;
    const texts = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
    while (texts.nextNode()) {
      const text = texts.currentNode, range = document.createRange();
      if (button.contains(text)) continue;
      for (let i = 0; i < text.length; i++) {
        range.setStart(text, i);
        range.setEnd(text, i + 1);
        const box = range.getBoundingClientRect(), space = box.height * 0.15;
        if (text.data[i].trim() && box.right > area.left && box.left < area.right
            && box.left < end && box.bottom - space > area.top
            && box.top + space < area.bottom) found += text.data[i];
      }
    }
  }
  return found ? [`${block.id}: ${found}`] : [];
})"""
HEIGHTS = """Object.fromEntries([...document.querySelectorAll(".code-block")].map(
  (x) => [x.id, Math.round(x.getBoundingClientRect().height)]))"""
# The right end of the table, its line and its letters, and the width of the page
ENDS = """(() => {
  const page = document.documentElement.scrollWidth, texts = document.createRange();
  const table = document.querySelector("table");
  texts.selectNodeContents(table.rows[1].lastElementChild);
  const end = table.getBoundingClientRect().right;
  return [page, end, texts.getBoundingClientRect().right];
})()"""


def create_page(
    look: Look | None, *children: Any, page_width: str = "64rem"
) -> tuple[str, bytes]:
    theme = LightTheme(look=look, page_width=page_width)
    return HTML, HtmlPage(Head(theme=theme), Body(main(*children))).to_html().encode()


def create_blocks() -> list[CodeBlock]:
    return [
        *(
            CodeBlock(x, copy_button=True, id=f"{name} {label}", label=label)
            for name, x in CODES.items()
            for label in (None, "app.py")
        ),
        CodeBlock("x", copy_button=True, id="long label", label=LABEL),
        CodeBlock(
            CODES["import"],
            copy_button=True,
            id="colors",
            language="python",
            line_numbers=True,
        ),
        CodeBlock(
            LONG, copy_button=True, id="wraps", style={"white-space": "pre-wrap"}
        ),
    ]


def test_the_button_of_a_code_block_is_never_over_a_letter() -> None:
    files = {
        str(look): create_page(
            look,
            *create_blocks(),
            Card(*create_blocks()),
            Switcher(div(*create_blocks()), div(*create_blocks()), threshold="10rem"),
        )
        for look in LOOKS
    }

    async def measure() -> dict[str, list[str]]:
        async with Chrome(files) as chrome:
            tab = await chrome.open_tab()
            found = {}
            for name in files:
                for width in (320, 360, 412, 1440):
                    await chrome.show(tab, name, width, 900)
                    found[f"{name} {width}"] = await chrome.run(tab, COVERED)
            return found

    assert {k: v for k, v in asyncio.run(measure()).items() if v} == {}


def test_a_wide_code_block_is_not_higher_because_of_its_button() -> None:
    blocks = [
        CodeBlock(
            code, id=f"{name} {has_button} {label}", copy_button=has_button, label=label
        )
        for name, code in CODES.items()
        if name != "long"
        for has_button in (True, False)
        for label in (None, "app.py")
    ]
    files = {str(look): create_page(look, *blocks) for look in LOOKS}

    async def measure() -> dict[str, dict[str, int]]:
        async with Chrome(files) as chrome:
            tab = await chrome.open_tab()
            found = {}
            for name in files:
                await chrome.show(tab, name, 1440, 900)
                found[name] = await chrome.run(tab, HEIGHTS)
            return found

    for look, heights in asyncio.run(measure()).items():
        assert len(heights) == len(blocks)
        for name, height in heights.items():
            assert height == heights[name.replace("True", "False")], (look, name)


def test_a_table_on_paper_has_its_right_end() -> None:
    """Chrome makes the page smaller if something is wider, and cuts the rest then.

    It is up to 1.5 times smaller, and the size of a media query stays the same. So the
    paper is on its side here: no look changes with more than that.
    """
    names = "Order", "Customer", "Date", "Street", "Town", "Pieces", "State", "Total"
    row = (
        "1024",
        "Theodor",
        "2026",
        "Long Street 124",
        "Weatherby",
        "12",
        "Sent",
        "€9.00",
    )
    long = [x.replace(" ", "\xa0") * 2 for x in row[:7]]  # They have only one line
    sizes = {"fits": row, "wide": [*long, "x" * 22], "wider": [*long, "x" * 34]}

    def create_tables(cells: Iterable[str]) -> dict[str, Any]:
        head = thead(tr(*map(th, names)))
        return {
            "plain": table(head, tbody(tr(*map(td, cells)))),
            "component": Table(TableHead(*names), TableRow(*cells)),
        }

    files = {
        f"{look}-{kind}-{page}-{size}": create_page(look, created, page_width=page)
        for look in LOOKS
        for page in ("40rem", "64rem")
        for size, cells in sizes.items()
        for kind, created in create_tables(cells).items()
    }

    async def measure() -> dict[str, list[list[float]]]:
        async with Chrome(files) as chrome:
            tab = await chrome.open_tab()
            await chrome.call("Emulation.setEmulatedMedia", tab, media="print")
            found = {}
            for name in files:
                width, ends = PAPER, []
                for _ in range(2):
                    await chrome.show(tab, name, width, 900)
                    ends.append([width, *await chrome.run(tab, ENDS)])
                    width = max(width, ends[0][1])
                found[name] = ends
            return found

    for name, [first, second] in asyncio.run(measure()).items():
        # One that fits does not make the letters of the page smaller
        assert (first[1] == PAPER) == name.endswith("fits"), (name, first)
        width, _, end_of_table, end_of_text = second
        # A half of its line is outside of the table
        assert end_of_table + 0.5 <= width and end_of_text <= width, (name, second)
        assert width <= PAPER * 1.5
