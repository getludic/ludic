"""The values of layouts, written where a layout is used."""

import re
from pathlib import Path
from typing import Any

import pytest

from ludic.base import BaseElement
from ludic.catalog import layouts
from ludic.catalog.cards import Card
from ludic.catalog.layouts import (
    Band,
    Box,
    Center,
    Cluster,
    Cover,
    Frame,
    Grid,
    Hero,
    Reel,
    Sidebar,
    Stack,
    Switcher,
    WithSidebar,
)
from ludic.catalog.pages import HtmlPage
from ludic.catalog.shared import LARGE_TEXTS
from ludic.components import Block
from ludic.html import b, div, footer, form, h1, header, img, p
from ludic.styles import format_styles, themes
from ludic.styles.collect import from_components
from ludic.utils import get_element_attrs_annotations

from .styles.cascade import Page, match, parse_css, parse_html

VALUES: dict[Any, dict[str, Any]] = {
    Stack: {"gap": "s"},
    Box: {"padding": "none"},
    Center: {"max_width": "75rem"},
    Cluster: {"gap": "m", "justify": "end", "align": "baseline", "wrap": False},
    Switcher: {"threshold": "30rem", "gap": "m", "align": "start"},
    Cover: {"min_height": "50vh"},
    Grid: {"cell_size": "15rem", "columns": 3, "gap": "2rem"},
    Reel: {"item_width": "18rem", "gap": "m"},
    Frame: {"ratio": "1/1"},
    WithSidebar: {
        "side_width": "20rem",
        "content_min_width": "50%",
        "gap": "xl",
        "align": "center",
        "wrap": False,
    },
}
CASES = [(cls, key) for cls, values in VALUES.items() for key in values]


def create(cls: Any, **attrs: Any) -> str:
    html: str = cls("x", "y", **attrs).to_html()
    return html


@pytest.mark.parametrize(
    ("element", "expected"),
    [
        (Stack("x", gap="m"), '<div class="gap-m stack">x</div>'),
        (Stack("x", gap="none"), '<div class="gap-none stack">x</div>'),
        (
            Stack("x", gap="3rem"),
            '<div class="stack" style="--_ludic-gap:3rem">x</div>',
        ),
        (Grid("x", gap="0"), '<div class="grid" style="--_ludic-gap:0px">x</div>'),
        (
            Cluster("x", justify="space-between", align="end", wrap=False),
            '<div class="justify-space-between align-end flex-nowrap cluster">x</div>',
        ),
        (Cluster("x", wrap=True), '<div class="cluster">x</div>'),
        (Box("x", padding="xl"), '<div class="padding-xl box">x</div>'),
        (
            Frame("x", ratio="4 / 3"),
            '<div class="frame" style="--_ludic-ratio:4 / 3">x</div>',
        ),
        (
            WithSidebar(Sidebar("x"), "y", side_width="20rem"),
            '<div class="with-sidebar" style="--_ludic-side-width:20rem">'
            '<div class="sidebar">x</div>y</div>',
        ),
        (
            Center("x", max_width="75rem", style={"color": "red"}, classes=["a"]),
            '<div class="a center" style="--_ludic-max-width:75rem;color:red">x</div>',
        ),
    ],
)
def test_values(element: BaseElement, expected: str) -> None:
    def normalize(html: str) -> list[str]:
        return sorted(re.findall(r'[\w-]+="[^"]*"|>[^<]*<|<\w+', html))

    assert normalize(element.to_html()) == normalize(expected)


@pytest.mark.parametrize("length", ["1.5rem", ".5em", "10%", "calc(1rem + 2vw)"])
def test_lengths(length: str) -> None:
    assert f"--_ludic-gap:{length}" in Stack("x", gap=length).to_html()


def test_sizes_of_the_theme_are_lengths() -> None:
    size = themes.LightTheme().sizes.xxl
    assert f"--_ludic-gap:{size}" in Stack("x", gap=size).to_html()


@pytest.mark.parametrize(
    ("cls", "attrs", "message"),
    [
        (Stack, {"gap": "medium"}, "Stack got gap='medium'. It can be 'none', 'xxxxs'"),
        (Stack, {"gap": 8}, "Stack got gap=8. It can be"),
        (Box, {"padding": ""}, "or a length such as '20rem'."),
        (Cluster, {"justify": "between"}, "'center', 'end', 'space-between',"),
        (Cluster, {"align": "1rem"}, "'stretch', 'baseline'."),
        (Cluster, {"wrap": "nowrap"}, "It can be True or False."),
        (Frame, {"ratio": "1:1"}, "Frame got ratio='1:1'. It can be a ratio such as"),
        (Grid, {"cell_size": 250}, "Grid got cell_size=250. It can be a length such"),
        (Grid, {"cell_size": "m"}, "It can be a length such as '20rem'."),
        (Grid, {"columns": True}, "It can be a number such as 3."),
        (Grid, {"columns": 0}, "It can be a number such as 3."),
    ],
)
def test_wrong_values_say_what_to_write(
    cls: Any, attrs: dict[str, Any], message: str
) -> None:
    with pytest.raises(ValueError, match=re.escape(message)):
        create(cls, **attrs)


@pytest.mark.parametrize(
    "value",
    [
        "1rem; color: red",
        "1rem} * {",
        "url(//x)",
        "calc(1rem",
        "calc(1rem))",
        "var(--x, url(x))\\",
        '1rem"',
        "1rem /* x",
        "<b>",
        "expression(1)",
        "1rem\n;",
    ],
)
def test_a_length_is_nothing_else(value: str) -> None:
    for cls, attrs in ((Stack, "gap"), (Center, "max_width"), (Frame, "ratio")):
        with pytest.raises(ValueError, match="It can be"):
            create(cls, **{attrs: value})


@pytest.mark.parametrize(("cls", "key"), CASES)
def test_attributes_do_not_get_to_the_html(cls: Any, key: str) -> None:
    html = create(cls, **{key: VALUES[cls][key]})
    assert not re.search(rf"\s{key.replace('_', '-')}=", html)
    assert not re.search(rf"\s{key}=", html)
    assert create(cls, **{key: None}) == create(cls)


@pytest.mark.parametrize("cls", VALUES)
def test_attributes_are_known(cls: Any) -> None:
    class Own(cls):
        pass

    for item in (cls, Own):
        known = get_element_attrs_annotations(item)
        assert known.keys() >= {*VALUES[cls], "id", "hx_get"}


def test_layouts_are_still_blocks() -> None:
    for cls in VALUES:
        if cls is not WithSidebar:
            assert issubclass(cls, Block)


def test_a_layout_in_the_same_layout_keeps_its_value() -> None:
    """The outer one has a value for its children, and the inner one is a child."""
    sidebar = Sidebar("a")
    cases: Any = (
        ({"content_min_width": "50%"}, {"content_min_width": "0"}, True),
        ({}, {"content_min_width": "0"}, True),
        ({"wrap": False}, {}, True),
        ({"side_width": "10rem"}, {}, True),  # With it, the content can be narrower
        ({}, {}, False),
    )
    for inner, outer, is_separate in cases:
        child = WithSidebar(sidebar, "b", **inner)
        html = WithSidebar(sidebar, child, **outer).to_html()
        assert ("</div><div><div" in html) is is_separate, (inner, outer)
    html = Switcher(Switcher("a", threshold="1rem"), threshold="2rem").to_html()
    assert "<div><div" in html


def test_every_layout_sets_the_variables_that_it_reads() -> None:
    """A variable is inherited, so a layout inside would take the one around it."""
    for cls in VALUES:
        css = format_styles(from_components(cls, theme=themes.LightTheme()))
        name = f".{cls.classes[0]}"
        (defaults,) = re.findall(rf"^:where\({re.escape(name)}\) {{(.*)}}", css, re.M)
        read = set(re.findall(r"var\((--_ludic-[\w-]+)\)", css))
        assert read == set(re.findall(r"(--_ludic-[\w-]+):", defaults)), cls
        for key in VALUES[cls].keys() - {"justify", "align", "wrap"}:
            assert f"--_ludic-{key.replace('_', '-')}" in read


def test_a_class_is_stronger_than_the_default() -> None:
    css = format_styles(from_components(*VALUES, HtmlPage))
    assert "--gap" not in css  # An application can have its own
    for line in css.splitlines():
        line = line.removeprefix("@media (pointer: coarse) { ")
        # The body sets the limit for all of them
        if line.startswith((LARGE_TEXTS, "@media print")):
            continue
        # Those of a table are for other elements
        line = re.sub("--_ludic-(table|cell)", "", line)
        if "--_ludic-" in line.partition("{")[2] and "var(--_ludic-" not in line:
            assert line.startswith((":where(", ".gap-", ".padding-", ".compact ")), line


def test_grid_keeps_an_empty_column_only_with_columns() -> None:
    css = format_styles(from_components(Grid))
    assert "repeat(var(--_ludic-empty), " in css
    (selector,) = re.findall(
        r"^:where\((.*)\) { --_ludic-empty: auto-fill; }", css, re.M
    )
    assert selector == '.grid[style*="--_ludic-columns:"]'
    assert "--_ludic-columns:3" in create(Grid, columns=3)


def test_a_picture_in_switcher_has_its_own_ratio() -> None:
    css = format_styles(from_components(Switcher))
    (selector,) = re.findall(r"^(:where.*) { align-self: flex-start; }", css, re.M)
    for classes, is_at_the_top in (
        ([], True),
        (["text-align-center"], True),
        (["align-center"], False),
        (["mine", "align-stretch"], False),
    ):
        html = Switcher(img(src="a.jpg"), classes=classes).to_html()
        picture = parse_html(html).children[0].children[0]
        assert match(picture, selector) is is_at_the_top, classes


def test_reel_can_be_used_with_the_keyboard() -> None:
    assert Reel("x").to_html() == (
        '<div role="group" tabindex="0" class="reel">x</div>'
    )
    html = Reel("x", aria_label="Bikes", item_width="18rem").to_html()
    assert 'role="region"' in html and "--_ludic-item-width:18rem" in html
    html = Reel("x", role="list", tabindex=-1).to_html()
    assert 'tabindex="-1"' in html and 'role="list"' in html


def test_band_has_the_colors_of_box() -> None:
    """It is no ``section``, for which applications have rules of their own."""
    page = parse_html(Band("x", id="start", invert=True).to_html())
    [band] = page.children
    assert band.tag == "div" and band.attrs["id"] == "start"
    assert {*band.attrs["class"].split()} == {"box", "band", "invert"}


def test_hero_is_a_band_with_something_at_its_side() -> None:
    band = Band("a", b("b"), invert=True, id="x").to_html()
    for side in (None, ""):
        hero = Hero("a", b("b"), side=side, invert=True, id="x").to_html()
        assert hero.replace(" hero", "") == band
    side = WithSidebar(div("a", b("b")), Sidebar("side"), side_width="20rem").to_html()
    assert Hero("a", b("b"), side="side").to_html() == (
        f'<div class="box band hero">{side}</div>'
    )
    assert "<img>" in Hero("a", side=img()).to_html()


def test_colors_of_a_box_are_attributes() -> None:
    assert Box("x", invert=True).to_html() == '<div class="invert box">x</div>'
    assert Box("x", transparent=True).to_html() == (
        '<div class="transparent box">x</div>'
    )
    assert Box("x", invert=False, transparent=None).to_html() == (
        '<div class="box">x</div>'
    )
    wrong: Any = "yes"
    with pytest.raises(ValueError, match="Box got invert='yes'. It can be True or"):
        Box("x", invert=wrong).to_html()


def test_band_without_the_styles_of_plain_elements() -> None:
    theme = themes.LightTheme(style_plain_elements=False)
    assert "--ludic-" not in format_styles(from_components(Band, theme=theme))


def test_every_name_has_a_rule() -> None:
    css = format_styles(from_components(*VALUES, HtmlPage))
    for key, names in layouts._NAMES.items():
        for name in names:
            assert f"\n{css}".count(f"\n.{key}-{name} {{") == 1, (key, name)
    # Without a unit, Grid could not count with it
    assert ".gap-none { --_ludic-gap: 0px; }" in css


def test_layouts_without_values_stay_as_they_were() -> None:
    assert create(Stack) == '<div class="stack">xy</div>'
    assert create(Cluster) == '<div class="cluster">xy</div>'
    assert create(WithSidebar) == '<div class="with-sidebar">xy</div>'


def test_docstrings_name_every_attribute() -> None:
    source = Path(layouts.__file__).read_text("utf-8")
    for cls, key in CASES:
        if key in ("gap", "padding", "justify", "align"):
            assert f"``{key}``" in (layouts.__doc__ or "")
        else:
            assert key in (cls.__doc__ or ""), (cls, key)
    # Band and Hero have no values
    assert source.count("self._init_element") == len(VALUES) + 2


def show_cover(*children: Any, look: Any = None) -> list[dict[str, str]]:
    """Get the styles of a cover and of its children."""
    theme = themes.LightTheme(look=look)
    css = format_styles(from_components(Card, Cover, theme=theme))
    page = Page(parse_html(Cover(*children).to_html()), parse_css(css, has_all=True))
    return [page.styles[x] for x in page.root.walk() if x.parent][: len(children) + 1]


@pytest.mark.parametrize(
    ("children", "edges"),
    [
        ([div("a")], ["auto", "auto"]),
        ([Card("a")], ["auto", "auto"]),
        # Together in the middle
        ([p("a"), form("b"), p("c")], ["auto", "auto"]),
        # These say what is there
        ([p("a"), h1("b"), p("c")], ["0", "0"]),
        ([header("a"), p("b")], ["0", "0"]),
        ([p("a"), footer("b")], ["0", "0"]),
    ],
)
def test_what_is_in_the_middle_of_a_cover(
    children: list[Any], edges: list[str]
) -> None:
    cover, first, *others = show_cover(*children)
    last = [first, *others][-1]
    found = first["margin-block-start"], last["margin-block-end"]
    assert {*found} == {"var(--_ludic-middle)"}
    assert [cover["--_ludic-middle"]] * 2 == edges
    # The application of 1.6 stays as it is
    assert show_cover(*children, look="1.6")[0]["--_ludic-middle"] == "0"


def test_a_heading_is_in_the_middle_of_a_cover() -> None:
    _, _, heading, _ = show_cover(p("a"), h1("b"), p("c"))
    assert heading["margin-block"] == "auto"


def test_a_form_in_a_cover_is_between_the_sides() -> None:
    for child in form("a"), Card("a"):
        assert show_cover(child)[1]["align-self"] == "center"
        assert "align-self" not in show_cover(child, look="1.6")[1]
    for children in [div("a")], [h1("a")], [p("a"), form("b")]:
        assert all("align-self" not in x for x in show_cover(*children))


def test_a_long_text_does_not_push_the_sidebar_below() -> None:
    def get_css(theme: themes.Theme) -> str:
        return format_styles(from_components(WithSidebar, theme=theme))

    # As wide as a text while it fits next to the content, and any width below it
    place = "(100% - var(--_ludic-content-min-width) - var(--_ludic-gap) - 1px)"
    limit = f"--_ludic-side-max-width: max(22rem, (22rem - {place}) * 999);"
    css = get_css(themes.LightTheme())
    assert css.count(limit) == 1
    assert "max-inline-size: var(--_ludic-side-max-width);" in css
    # Not if somebody has set the width, or for finished applications
    [own] = [x for x in css.splitlines() if "[style*=" in x]
    assert "--_ludic-side-max-width: none;" in own
    layouts = themes.Layouts(sidebar=themes.Sidebar(side_width="30rem"))
    for theme in (themes.LightTheme(layouts=layouts), themes.LightTheme(look="1.6")):
        assert "22rem" not in get_css(theme)
