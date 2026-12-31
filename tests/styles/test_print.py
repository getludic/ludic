"""On paper, nothing can scroll, so what does not fit would be missing."""

import re
from typing import Any

import pytest

from ludic.base import BaseElement
from ludic.catalog import shared
from ludic.catalog.badges import Badge
from ludic.catalog.buttons import Button
from ludic.catalog.cards import Card
from ludic.catalog.layouts import Band, Box, Center, Grid
from ludic.catalog.navigation import NavBar
from ludic.catalog.pages import ColorSchemeToggle, HtmlPage
from ludic.catalog.tables import Table, TableHead, TableRow
from ludic.html import b, button, form, p, table
from ludic.styles import format_styles, from_components
from ludic.styles.selectors import get_selector_of_class as weak
from ludic.styles.themes import DarkTheme, LightTheme, Theme

from .cascade import Page, get_specificity, match, parse_css, parse_html

CENTER = ".center:where(:has(table))"
GRID = ".grid:where(:has(table))"
BAND = f"{shared.PAGE} > {shared.BAND}"


@pytest.mark.parametrize(
    ("component", "selector", "expected"),
    [
        (Table, ".table", "overflow: visible;"),
        (HtmlPage, "pre", "white-space: pre-wrap;"),
        (Center, CENTER, "max-inline-size: none; padding-inline: 0;"),
        (Grid, GRID, "display: flex; flex-wrap: wrap;"),
        (Grid, ":where(.grid > *)", "flex: 1 1 "),
        (Band, weak(BAND), "margin-inline: 0; padding-inline: 0;"),
        (ColorSchemeToggle, ".color-scheme-toggle", "display: none;"),
        (Button, ".btn:where(.btn)", "color: #000; background: none;"),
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


def test_card_is_not_cut_by_the_end_of_a_page() -> None:
    css = format_styles(from_components(Card))
    assert "@media print { .card { break-inside: avoid; } }" in css


@pytest.mark.parametrize("theme", [LightTheme(), DarkTheme()], ids=["light", "dark"])
def test_no_letters_are_pale_on_paper(theme: Theme) -> None:
    """Browsers print no backgrounds, only the letters on them."""
    components = Badge, Band, Box, Button, HtmlPage, NavBar
    rules = [
        re.sub(r"^@media print { (.*) }$", r"\1", line).replace("} ", "}\n")
        for line in format_styles(from_components(*components, theme=theme)).split("\n")
        if not line.startswith("@") or line.startswith("@media print")
    ]
    text = b("Text")
    kinds: Any = shared.BUTTON_KINDS
    root = parse_html(
        HtmlPage(
            NavBar(text, invert=True),
            Box(text, Button(text), invert=True),
            Band(text, Button(text, kind="danger"), invert=True),
            *(Button(text, kind=kind) for kind in kinds),
            form(button(text)),
            theme=theme,
        ).to_html()
    )
    page = Page(root, parse_css("\n".join(rules), has_all=True))
    texts = [node for node in root.walk() if node.tag == "b"]
    assert len(texts) == 12
    assert {page.text(node) for node in texts} == {(0, 0, 0)}
    assert page.styles[texts[0]].get("print-color-adjust") is None
    css = format_styles(from_components(Badge, theme=theme))
    [badge] = [x for x in css.splitlines() if x.startswith(".badge {")]
    assert "print-color-adjust: exact;" in badge
