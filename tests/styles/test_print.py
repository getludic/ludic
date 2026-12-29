"""On paper, nothing can scroll, so what does not fit would be missing."""

import pytest

from ludic.base import BaseElement
from ludic.catalog.layouts import Box, Center, Grid
from ludic.catalog.pages import HtmlPage
from ludic.catalog.tables import Table, TableHead, TableRow
from ludic.html import p, table
from ludic.styles import format_styles, from_components

from .cascade import get_specificity, match, parse_html

CENTER = ".center:where(:has(table))"
GRID = ".grid:where(:has(table))"


@pytest.mark.parametrize(
    ("component", "selector", "expected"),
    [
        (Table, ".table", "overflow: visible;"),
        (HtmlPage, "pre", "white-space: pre-wrap;"),
        (Center, CENTER, "max-inline-size: none; padding-inline: 0;"),
        (Grid, GRID, "display: flex; flex-wrap: wrap;"),
        (Grid, ":where(.grid > *)", "flex: 1 1 "),
    ],
)
def test_everything_fits_on_paper(
    component: type[BaseElement], selector: str, expected: str
) -> None:
    lines = format_styles(from_components(component)).splitlines()
    [index] = [i for i, line in enumerate(lines) if line.startswith("@media print")]
    assert f"{selector} {{ {expected}" in lines[index]

    # It is not stronger than the rule for all media, so it has to be after it
    if not selector.startswith(":"):
        name = selector.split(":")[0]
        assert get_specificity(selector) == get_specificity(name)
        same = [i for i, line in enumerate(lines) if line.startswith(f"{name} {{")]
        assert same and max(same) < index


@pytest.mark.parametrize(("layout", "selector"), [(Center, CENTER), (Grid, GRID)])
def test_only_layouts_with_tables_change_on_paper(
    layout: type[Center | Grid], selector: str
) -> None:
    wide = Table(TableHead("A"), TableRow("1"))
    for child in (wide, Box(wide), table()):
        [node] = parse_html(layout(child, p("B")).to_html()).children
        assert match(node, selector)
    [node] = parse_html(layout(p("A"), Box(p("B"))).to_html()).children
    assert not match(node, selector)
