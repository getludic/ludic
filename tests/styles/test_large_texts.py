"""A phone with letters that are twice as large has its width for the words."""

import re
from typing import Any

import pytest

from ludic.catalog.cards import Card
from ludic.catalog.items import Pairs
from ludic.catalog.layouts import Band, Box, Center, Hero
from ludic.catalog.lists import Item
from ludic.catalog.navigation import NavBar
from ludic.catalog.pages import HtmlPage
from ludic.catalog.shared import LARGE_TEXTS, PAIRS
from ludic.catalog.tables import Table
from ludic.html import main
from ludic.styles import format_styles
from ludic.styles.collect import from_components
from ludic.styles.themes import LightTheme, Sizes, Theme

from .cascade import Page, parse_css, parse_html

COMPONENTS: Any = (HtmlPage, Band, Box, Card, Center, Hero, Item, NavBar, Pairs, Table)
MOST_SIDE = "var(--_ludic-most-side, 100vw)"
THEMES = [LightTheme(), LightTheme(sizes=Sizes() * 2)]


def get_css(theme: Theme) -> str:
    return format_styles(from_components(*COMPONENTS, theme=theme))


def get_rules(theme: Theme) -> list[str]:
    """Get the rules for these phones, one for each component that has some."""
    parts = get_css(theme).split(f"{LARGE_TEXTS} {{ ")[1:]
    return [x.partition("} }")[0] for x in parts]


def compute(text: str, letters: int, width: int) -> float:
    """Compute a length in pixels, with letters of this size in the whole browser."""
    limit = re.search(r"max-width: (\d+)rem", LARGE_TEXTS)
    assert limit is not None
    is_large = width <= int(limit[1]) * letters
    text = text.replace(MOST_SIDE, "5vw" if is_large else "100vw")
    units = {"rem": letters, "vw": width / 100, "%": width / 100}
    text = re.sub(r"([\d.]+)(rem|vw|%)", lambda x: f"{float(x[1]) * units[x[2]]}", text)
    names: Any = {"clamp": lambda low, x, high: max(low, min(x, high)), "calc": float}
    return float(eval(text, names))  # noqa: S307


def get_sides(theme: Theme) -> dict[str, str]:
    """Get the space at the sides as it is written in the CSS."""
    content = (Hero("x"), Card("x"), Box("x"), Box("x", padding="xxxl"))
    page = HtmlPage(main(*content))
    result = Page(parse_html(page.to_html()), parse_css(get_css(theme), has_all=True))
    sides = {}
    for node in result.root.walk():
        style = result.styles[node]
        name = " ".join(node.attrs.get("class", "").split())
        if name in (
            "band hero box",
            "box band hero",
            "card",
            "box",
            "padding-xxxl box",
        ):
            inline = style.get("padding-inline") or style["padding"].partition(") ")[2]
            size = style.get("--_ludic-padding", "")
            sides[name] = inline.replace("var(--_ludic-padding)", size)
        elif node.tag == "body":
            sides["main"] = style["--_ludic-main-space"].partition(") ")[2]
    # The one below is the last value of the space around the page
    sides["main"] = sides["main"].rpartition(" clamp(")[0]
    return sides


@pytest.mark.parametrize("theme", THEMES, ids=["usual", "large"])
def test_the_space_at_the_sides_leaves_room(theme: Theme) -> None:
    sides = get_sides(theme)
    assert len(sides) == 5
    assert "--_ludic-most-side: 5vw" in "".join(get_rules(theme))
    for name, side in sides.items():
        for width in (320, 390, 430):
            assert compute(side, 32, width) <= 0.05 * width, name
        # Nothing changes for letters of the usual size
        without = side.replace(MOST_SIDE, "100vw")
        for width in (320, 390, 768, 1280):
            assert compute(side, 16, width) == compute(without, 16, width), name


def test_values_are_below_their_names() -> None:
    rules = " ".join(get_rules(THEMES[0]))
    assert f"{PAIRS} {{ grid-template-columns: 1fr; row-gap: 0; }}" in rules
    assert ".entry-row > :where(:first-child) { flex-basis: 100%;" in rules
    assert "::before { display: block; float: none; inline-size: auto;" in rules


@pytest.mark.parametrize("theme", THEMES, ids=["usual", "large"])
def test_a_heading_has_place_for_a_long_word(theme: Theme) -> None:
    rules = " ".join(get_rules(theme))
    for name in ("h1", "h2", "h3", "h4"):
        found = re.search(rf"--ludic-headers-{name}-size: (min\(.*?\)); ", rules)
        assert found is not None
        # A letter is about half as wide as high, and such a word has 12 of them
        size = compute(found[1], 32, 390)
        assert 32 <= size <= 390 * 0.9 / 12 / 0.6, name


def test_a_page_without_plain_elements_keeps_its_headings() -> None:
    rules = get_rules(LightTheme(style_plain_elements=False))
    assert "body { --_ludic-most-side: 5vw; " in rules[-1] + rules[0]
    assert "headers" not in "".join(rules)
