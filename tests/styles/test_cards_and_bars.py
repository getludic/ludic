"""Cards, numbers, bars and rows of buttons, as browsers show them."""

from dataclasses import replace
from typing import Any

import pytest

from ludic.base import BaseElement
from ludic.catalog import shared
from ludic.catalog.badges import Badge
from ludic.catalog.buttons import Button, ButtonLink
from ludic.catalog.cards import Card
from ludic.catalog.forms import ChoiceField, InputField
from ludic.catalog.items import Pairs
from ludic.catalog.layouts import (
    Band,
    Box,
    Cluster,
    Frame,
    Grid,
    Hero,
    Stack,
    Switcher,
    WithSidebar,
)
from ludic.catalog.lists import Item, List
from ludic.catalog.messages import Message, Title
from ludic.catalog.navigation import NavBar, Navigation
from ludic.catalog.pages import HtmlPage
from ludic.catalog.stats import Stat
from ludic.html import (
    a,
    address,
    b,
    details,
    div,
    fieldset,
    footer,
    form,
    h1,
    h2,
    h3,
    header,
    img,
    input,
    label,
    legend,
    li,
    main,
    meter,
    nav,
    p,
    progress,
    script,
    section,
    summary,
    table,
    td,
    th,
    tr,
    ul,
)
from ludic.styles import format_styles
from ludic.styles.collect import from_components
from ludic.styles.themes import Colors, DarkTheme, LightTheme, Theme
from ludic.styles.types import Color
from ludic.styles.utils import get_contrast
from ludic.types import AnyChildren

from .cascade import Node, Page, blend, match, parse_css, parse_html

THEME = LightTheme()
KINDS: Any = shared.BUTTON_KINDS
COMPONENTS: list[type[BaseElement]] = [
    *(HtmlPage, Badge, Band, Box, Button, ButtonLink, Card, Cluster, Grid, Stack),
    *(ChoiceField, InputField, Item, List, Message, NavBar, Navigation),
    *(Hero, Stat, WithSidebar),
]


def show(*children: AnyChildren) -> Page:
    css = format_styles(from_components(*COMPONENTS, theme=THEME))
    return Page(parse_html(HtmlPage(*children).to_html()), parse_css(css, has_all=True))


def find(page: Page, name: str) -> list[Node]:
    return [x for x in page.root.walk() if x.attrs.get("id") == name or x.tag == name]


def get(page: Page, name: str, prop: str) -> str | None:
    (node,) = find(page, name)
    return page.styles[node].get(prop)


@pytest.mark.parametrize(
    ("last", "is_moved"),
    [
        (Button("Buy", id="x"), True),
        (ButtonLink("Buy", to="/", id="x"), True),
        (Cluster(Button("Buy"), ButtonLink("Ask", to="/"), id="x"), True),
        (form(input(type="hidden", name="x"), Button("Buy"), id="x"), True),
        (p("Text", id="x"), False),
        (Cluster(p("Text"), Button("Buy"), id="x"), False),
        (form(input(name="x"), Button("Buy"), id="x"), False),
    ],
)
def test_a_button_at_the_end_of_a_card_is_at_its_bottom(
    last: AnyChildren, is_moved: bool
) -> None:
    page = show(Card(p("Text"), last), Card(p("Text"), Button("Buy"), p("Text")))
    assert (get(page, "x", "margin-block-start") == "auto") is is_moved
    # Not one in the middle
    *_, button = find(page, "button")
    assert page.styles[button].get("margin-block-start") != "auto"


def test_a_card_has_a_kind() -> None:
    page = show(Card("1", id="x"), *(Card("2", kind=x, id=x) for x in KINDS))
    assert get(page, "x", "box-shadow") is None
    for kind in KINDS:
        color = getattr(THEME.colors, kind)
        assert get(page, kind, "border-color") == color
        assert get(page, kind, "box-shadow") == f"inset 0 0 0 1px {color}"
    link = Card("Text", to="/", kind="primary", classes=["own"])
    assert link.to_html() == '<a href="/" class="own primary card">Text</a>'
    wrong: Any = "main"
    with pytest.raises(ValueError, match="Card got kind='main'. It can be 'primary'"):
        Card("Text", kind=wrong).to_html()


def test_a_number_is_read_after_its_label() -> None:
    assert Stat("€29 a year").to_html() == (
        '<div class="stat"><p class="stat-value">€29 a year</p></div>'
    )
    stat = Stat("1,240", label="Orders", note=t"{5} % more", id="orders")
    assert stat.to_html() == (
        '<div id="orders" class="stat"><p>Orders</p>'
        '<p class="stat-value">1,240</p><p>5 % more</p></div>'
    )
    page = show(stat, Card(Stat("7")))
    sizes = [page.styles[x]["font-size"] for x in find(page, "p")]
    assert sizes[1] == sizes[3] == str(THEME.headers.h2.size)
    assert sizes[0] == sizes[2] == str(THEME.fonts.size * 0.9)
    assert {page.styles[x]["margin"] for x in find(page, "p")} == {"0"}


def test_texts_of_a_number_can_be_components() -> None:
    html = Stat("€99", label=Badge("New"), note=Cluster("a")).to_html()
    assert html.startswith(
        '<div class="stat"><div><span class="badge">New</span></div>'
    )
    assert html.endswith('</p><div><div class="cluster">a</div></div></div>')
    assert "<p>0</p>" in Stat("1", note=0).to_html()
    assert Stat("1", label="", note=None).to_html() == Stat("1").to_html()


def test_the_note_of_a_number_has_a_kind() -> None:
    stat = Stat("310 kWh", label="Today", note="4 % less", kind="danger")
    assert stat.to_html() == (
        '<div class="danger stat"><p>Today</p>'
        '<p class="stat-value">310 kWh</p><p>4 % less</p></div>'
    )
    for kind in shared.KINDS:
        page = show(Stat("1", label="Today", note="2 % more", kind=kind))
        label, value, note = (page.styles[x] for x in find(page, "p"))
        assert note["font-weight"] == "bold"
        assert str(getattr(THEME.colors, kind)) in note["color"]
        assert "color" not in label.keys() | value.keys()
    wrong: Any = "red"
    with pytest.raises(ValueError, match="Stat got kind='red'. It can be 'info'"):
        Stat("1", kind=wrong).to_html()


def test_the_number_has_a_kind_without_a_note() -> None:
    for kind in shared.KINDS:
        plain = show(Stat("3", label="Late", note="Call them", kind=kind))
        alone = show(Stat("3", label="Late", kind=kind))
        [_, value, note] = (plain.styles[x] for x in find(plain, "p"))
        [_, number] = (alone.styles[x] for x in find(alone, "p"))
        assert "color" not in value and number["color"] == note["color"]
        dark = show(Box(Stat("3", label="Late", kind=kind), invert=True))
        assert dark.styles[find(dark, "p")[1]]["color"] == "inherit"


def test_a_band_has_a_kind() -> None:
    page = show(main(*(Band("2", kind=x, id=x) for x in KINDS), Band("1", id="x")))
    assert get(page, "x", "box-shadow") is None
    for kind in KINDS:
        color = getattr(THEME.colors, kind)
        assert (get(page, kind, "box-shadow") or "").count(color) == 2
        assert get(page, kind, "background-color") == THEME.colors.surface
        page_ = show(Card(Band("2", kind=kind, id="y")))
        assert get(page_, "y", "border-color") == color
    html = Hero("Text", kind="primary", invert=True, padding="m").to_html()
    assert html.startswith('<div class="invert padding-m primary box band hero">')
    wrong: Any = "main"
    with pytest.raises(ValueError, match="Band got kind='main'. It can be 'primary'"):
        Band("Text", kind=wrong).to_html()


def test_a_wrong_value_for_a_dark_bar() -> None:
    wrong: Any = "yes"
    with pytest.raises(ValueError, match="NavBar got invert='yes'. It can be True or"):
        NavBar("Text", invert=wrong).to_html()


def test_a_heading_inside_of_a_table() -> None:
    page = show(
        table(
            tr(th("Brakes", colspan=2, scope="rowgroup", id="x")),
            tr(th("Cable", id="y"), td("€9")),
            tr(th("Two rows", rowspan=2, scope="rowgroup", id="z"), td("€9")),
        )
    )
    assert get(page, "x", "border-block-end-color") == THEME.colors.text
    assert get(page, "x", "padding-block-start") == str(THEME.sizes.l)
    for name in "yz":
        assert get(page, name, "border-block-end-color") != THEME.colors.text


def test_icons_of_fields_are_seen_in_a_dark_box() -> None:
    """Browsers draw them and the scrollbars in black or white, see ``color-scheme``."""
    inside = [
        input(type="date", id="field"),
        Card(input(type="date"), id="card"),
        Box(p("light"), id="box"),
        Box("transparent", transparent=True, id="none"),
    ]
    page = show(main(Box(*inside, invert=True, id="dark"), Band(id="b", invert=True)))
    for name in ("dark", "b"):
        assert get(page, name, "color-scheme") == "dark"
    for name in ("field", "card", "box"):
        assert get(page, name, "color-scheme") == "light"
        assert get(page, name, "color") == THEME.colors.text
    [none] = find(page, "none")
    assert "color-scheme" not in page.styles[none]  # Inherited
    for theme, scheme in ((LightTheme(), "dark"), (DarkTheme(), "light")):
        css = format_styles(from_components(Box, theme=theme))
        assert f"color-scheme: {scheme};" in css


def test_a_dark_bar() -> None:
    menu = Navigation({"Orders": "/orders", "People": "/people"}, current="/orders")
    page = show(NavBar(a("Name"), menu, invert=True, id="x"), NavBar("2", id="y"))
    (dark,), (light,) = find(page, "x"), find(page, "y")
    assert page.background(dark) == THEME.colors.text.rgb
    assert page.background(light) == THEME.colors.background.rgb
    for prop in ("padding", "border-width", "border-radius"):
        assert page.styles[dark][prop] == "0"
    name, orders, people = (x for x in dark.walk() if x.tag == "a")
    assert page.text(name) == page.text(people) == THEME.colors.surface.rgb
    assert page.background(orders) == THEME.colors.surface.rgb
    assert 'class="navbar"' in NavBar("Text", invert=False).to_html()


def test_the_menu_in_a_bar_is_in_line_with_the_page() -> None:
    page = show(NavBar(a("Name"), Navigation({"A": "/"})))
    (menu,) = find(page, "nav")
    # A theme can change the space at the sides of the items
    padding = f"var(--ludic-nav-padding, var(--_ludic-nav, {THEME.sizes.xs}))"
    link = next(x for x in find(page, "a") if x.text == "A")
    assert page.styles[link]["padding"].endswith(f" {padding}")
    space = f"calc(-1 * {padding} - 1px)"
    assert page.styles[menu]["margin-inline-start"] == space
    assert page.styles[menu]["margin-inline-end"] == space

    page = show(NavBar(a("Name"), Navigation({"A": "/"}), Button("Out")))
    (menu,) = find(page, "nav")
    assert page.styles[menu].get("margin-inline-end") is None
    page = show(Navigation({"A": "/"}))
    (menu,) = find(page, "nav")
    assert page.styles[menu].get("margin-inline-start") is None


def test_a_button_in_a_row_is_not_narrower_before_the_text() -> None:
    text, check = div("Text", id="t"), form(Button("Check in"), id="x")
    page = show(Cluster(text, check, wrap=False))
    assert get(page, "t", "flex-shrink") == "99999"
    assert get(page, "x", "flex-shrink") == "0"
    # Two of them could be wider than the window
    page = show(Cluster(text, check, Button("Undo", id="y"), wrap=False))
    assert get(page, "t", "flex-shrink") == "99999"
    assert get(page, "x", "flex-shrink") is get(page, "y", "flex-shrink") is None
    page = show(Cluster(text, check))
    assert get(page, "x", "flex-shrink") is None


def test_a_long_badge_breaks_except_in_a_table() -> None:
    text = "First visit, needs the safety introduction"
    page = show(Card(Badge(text, id="x")), table(tr(td(Badge("In stock", id="y")))))
    assert get(page, "x", "white-space") is None
    assert get(page, "y", "white-space") == "nowrap"
    # A short one next to a text stays in one line
    page = show(Cluster(p("Text", id="t"), Badge("Not paid", id="x"), wrap=False))
    assert get(page, "t", "flex-shrink") == "99999"
    assert get(page, "x", "flex-shrink") is None


@pytest.mark.parametrize(
    ("theme", "expected"),
    [
        (LightTheme(), "#1f6f69"),
        (DarkTheme(), "#bd7b5b"),
        (LightTheme(colors=Colors(primary="#8a4516")), "#8a4516"),
        # They could not be seen, so these are the shades for links
        (LightTheme(colors=Colors(primary="#fce303")), None),
        (DarkTheme(colors=Colors(primary="#1d3a8a")), None),
        (DarkTheme(colors=Colors(primary="#1d3a8a", background="#0b1020")), None),
    ],
)
def test_choices_have_the_primary_color(theme: Theme, expected: str | None) -> None:
    rules: Any = from_components(HtmlPage, theme=theme)
    color = rules["html"]["accent-color"]
    assert color == (expected or theme.colors.primary.text)
    for area in (theme.colors.background, theme.colors.card, theme.colors.surface):
        assert get_contrast(color, area) >= 3
    theme = replace(theme, style_plain_elements=False)
    rules = from_components(HtmlPage, theme=theme)
    assert "accent-color" not in rules["html"]


def test_a_bar_is_as_wide_as_its_place() -> None:
    bars: Any = (meter(value=3, max=9, id="x"), progress(value=3, max=9, id="x"))
    for bar in bars:
        for page in (show(div(bar)), show(Card(bar))):
            assert get(page, "x", "inline-size") == "100%"
            assert get(page, "x", "appearance") == "none"
        for page in (show(p("Disk ", bar)), show(label("Disk", bar))):
            assert get(page, "x", "inline-size") == "8em"
            assert get(page, "x", "vertical-align") == "baseline"
        assert get(show(Box(bar, invert=True)), "x", "--_ludic-bar") is None
    # Browsers show with a movement that nobody knows the value
    assert get(show(progress(id="x")), "x", "appearance") is None


@pytest.mark.parametrize(
    "theme",
    [
        LightTheme(),
        DarkTheme(),
        LightTheme(colors=Colors(primary="#fce303", warning="#ffe066")),
        DarkTheme(colors=Colors(primary="#1d3a8a", danger="#5a1010")),
    ],
)
def test_a_bar_is_visible_everywhere(theme: Theme) -> None:
    rules: Any = from_components(HtmlPage, Box, theme=theme)
    colors = theme.colors
    line = rules[":where(meter, progress[value])"]["border"]
    assert "currentcolor 60%, transparent" in line
    for area in (colors.background, colors.card, colors.surface):
        shade = blend(colors.text.rgb, area.rgb, 0.6)
        assert get_contrast("#" + "".join(f"{round(x):02x}" for x in shade), area) >= 3

    names = {
        "primary": ("optimum", "optimum"),
        "warning": ("suboptimum", "sub-optimum"),
        "danger": ("even-less-good", "sub-sub-optimum"),
    }
    for kind, (chrome, firefox) in names.items():
        color: Any = shared.get_accent(theme, kind)  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
        for area in (colors.background, colors.card, colors.surface):
            assert get_contrast(color, area) >= 3
        # A rule with a name for another browser would be skipped, so they are alone
        for name in (
            f"::-webkit-meter-{chrome}-value",
            f":where(:-moz-meter-{firefox})::-moz-meter-bar",
        ):
            assert color in rules[name]["background"]
        # In an inverted box, the background has the color of the text
        shade = blend(Color(color).rgb, colors.surface.rgb, 0.3)
        mixed = "#" + "".join(f"{round(x):02x}" for x in shade)
        assert get_contrast(mixed, colors.text) >= 3


def test_selected_row() -> None:
    row = tr(td("A", id="x"), td("B", id="y"), aria_current="true")
    page = show(table(row, tr(td("C", id="z"))))
    assert page.styles[find(page, "tr")[0]]["background-color"] == THEME.colors.surface
    assert THEME.colors.primary in (get(page, "x", "box-shadow") or "")
    assert get(page, "y", "box-shadow") is get(page, "z", "box-shadow") is None


def test_fieldset_in_a_card_has_no_box() -> None:
    fields = fieldset(legend("Delivery"), label("Street", input(name="a")))
    page = show(Card(form(fields)))
    assert get(page, "fieldset", "border") == "none"
    assert get(page, "fieldset", "padding") == get(page, "legend", "padding") == "0"
    assert get(page, "legend", "font-size") != get(page, "label", "font-size")
    assert get(show(form(fields)), "fieldset", "border") == shared.get_line(THEME)


def test_text_after_the_heading_of_a_page_is_larger() -> None:
    page = show(h1("Bakery"), p("Bread", id="x"), p("Cakes", id="y"))
    assert get(page, "x", "font-size") == "1.2em"
    assert get(page, "y", "font-size") is None


def test_phones_have_high_links_and_a_shadow_at_wide_tables() -> None:
    rules = shared.get_narrow_elements(THEME)
    page = show(header(nav(a("Breads", href="/", id="x"))), p(a("Text", id="y")))
    (key,) = (key for key, rule in rules.items() if "padding-block" in rule)
    assert match(find(page, "x")[0], key) and not match(find(page, "y")[0], key)
    assert "2.75rem" in rules[key]["padding-block"]
    css = format_styles(from_components(HtmlPage, theme=THEME))
    assert "@keyframes ludic-more" in css
    # The other property would set the timeline back
    names = [*rules[":where(table, .table)"]]
    assert names == ["animation", "animation-timeline"]


def test_radio_buttons_are_as_large_as_checkboxes() -> None:
    choices: Any = [("s", "Small")]
    radio = ChoiceField(name="a", choices=choices)
    boxes = InputField(name="a", label="A", type="checkbox")
    sizes = []
    for field in (radio, boxes):
        page = show(field)
        styles = page.styles[find(page, "input")[0]]
        sizes.append((styles.get("width"), styles.get("height")))
        assert "inline-size" not in styles
    assert sizes == [(str(THEME.sizes.m),) * 2] * 2


@pytest.mark.parametrize("primary", ["#f5b82e", "#d4f03c", "#ffffff", "#1f6f69"])
@pytest.mark.parametrize("theme_class", [LightTheme, DarkTheme])
def test_a_button_has_a_visible_edge(primary: str, theme_class: Any) -> None:
    theme = theme_class(colors=Colors(primary=primary))
    rules: Any = from_components(HtmlPage, Button, theme=theme)
    # A button with this kind, and those that send a form
    found = [x for x in rules.values() if x.get("background-color") == primary]
    assert len(found) == 3
    for rule in found:
        assert get_contrast(rule["border-color"], theme.colors.background) >= 3
        if get_contrast(primary, theme.colors.surface) >= 3:
            assert rule["border-color"] == primary


@pytest.mark.parametrize("theme", [LightTheme(), DarkTheme()])
def test_focus_is_visible_on_light_and_dark(theme: Theme) -> None:
    rule: Any = shared.get_focus(theme)
    dark, light = theme.colors.text, theme.colors.background
    assert rule["outline"].endswith(f"solid {dark}")
    assert rule["box-shadow"].endswith(f") {light}")
    # One of the two rings is seen on every area
    for area in (dark, light, theme.colors.card, theme.colors.surface):
        assert max(get_contrast(dark, area), get_contrast(light, area)) >= 3
    rules = from_components(HtmlPage, Box, theme=theme)
    assert not [x for x in rules if "invert" in str(x) and "focus-visible" in str(x)]


def test_names_and_values_of_pairs_share_the_place() -> None:
    page = show(Pairs({"Open today": "8:00 to 18:00"}))
    # 50 % would be half of the content if the list is only as wide as that, and a name
    # with "auto" would grow. Without the 0, a bar in a value leaves less than half to
    # the name. ``test_words_in_browser.py`` measures it.
    columns = "fit-content(100%) minmax(0, auto)"
    assert get(page, "dl", "grid-template-columns") == columns


def test_texts_break_at_the_right_place() -> None:
    page = show(p("Call ", a("+44 1632 960 501", href="tel:+441632960501", id="x")))
    assert get(page, "x", "white-space") == "nowrap"
    assert get(page, "html", "text-wrap") == "pretty"
    assert get(show(table(tr(td("Text")))), "table", "text-wrap") == "wrap"
    rule = shared.get_narrow_elements(THEME)[":where(td:has(> small))"]
    assert rule == {"min-inline-size": "10.5rem"}


def test_long_words_do_not_make_a_card_wider_than_a_phone() -> None:
    pairs = Pairs({"E-mail": "a@example.com"})
    page = show(Card(h3("Title"), pairs))
    for name in ("h3", "dt", "dd"):
        assert get(page, name, "overflow-wrap") == "anywhere"
    # There, it would cut words although there is place for them
    page = show(h2("Title"), table(tr(td(pairs), td(Card(h3("Title"))))))
    for name in ("h2", "h3", "dt", "dd"):
        assert get(page, name, "overflow-wrap") == "break-word"


@pytest.mark.parametrize(
    ("note", "has_space"),
    [
        (Badge("Late"), True),
        (Cluster(Badge("Late")), True),
        (Button("Late"), True),
        (meter(value=0.5), True),
        ("Late", False),
        (p("Late"), False),
        (a("Late", href="/"), False),
    ],
)
def test_a_badge_does_not_touch_the_name_above_it(note: Any, has_space: bool) -> None:
    page = show(List(Item("Rye", note=note)))
    (node,) = [x for x in page.root.walk() if x.attrs.get("class") == "entry-note"]
    space = page.styles[node].get("margin-block-start")
    assert (space == str(THEME.sizes.xxxxs)) == has_space


@pytest.mark.parametrize(
    ("content", "is_moved"),
    [
        ([main(p("A")), footer("B", id="x")], True),
        ([main(p("A")), footer("B", id="x"), script("1"), div()], True),
        # It would be over the last element
        ([main(p("A")), footer("B", id="x"), p("C")], False),
        ([main(footer("B", id="x"))], False),
    ],
)
def test_the_footer_of_a_short_page_is_at_the_end_of_the_window(
    content: Any, is_moved: bool
) -> None:
    def get_media(theme: Theme) -> list[str]:
        css = format_styles(from_components(HtmlPage, theme=theme))
        return [x for x in css.splitlines() if x.startswith("@media screen {")]

    # Only on a screen: paper would get an empty page
    [media] = get_media(THEME)
    rules = media.partition(" { ")[2].removesuffix(" }").replace("} ", "}\n")
    page = Page(
        parse_html(HtmlPage(*content).to_html()), parse_css(rules, has_all=True)
    )
    assert get(page, "x", "position") == ("sticky" if is_moved else None)
    assert get(page, "x", "inset-block-start") == ("100dvh" if is_moved else None)
    has_footer = len(content) > 1
    height = get(page, "body", "min-block-size")
    assert height == ("100dvh" if has_footer else None)
    assert get_media(THEME.with_plain_elements(False)) == []


def test_no_item_of_a_menu_is_alone_in_the_second_row() -> None:
    menu = Navigation({"Breads": "/b", "Cakes": "/c"})
    page = show(NavBar(menu), Navigation({"Breads": "/b"}))
    inside, outside = (page.styles[x] for x in find(page, "ul"))
    assert (inside["display"], inside["text-wrap"]) == ("block", "balance")
    assert "text-wrap" not in outside
    items = [page.styles[x].get("display") for x in find(page, "li")]
    assert items == ["inline-block", "inline-block", None]


@pytest.mark.parametrize("field", [InputField, input])
def test_a_field_with_an_error_differs_not_only_in_its_color(field: Any) -> None:
    error: Any = {"error": "Wrong"} if field is InputField else {"aria_invalid": "true"}
    page = show(div(field(name="a")), div(field(name="b", **error)))
    fine, wrong = (page.styles[x] for x in find(page, "input"))
    danger = THEME.colors.danger
    changed = {key for key in wrong if wrong[key] != fine.get(key)}
    # Nothing that would move the text or the next field
    assert changed == {"border-color", "box-shadow", "background-color"}
    assert wrong["box-shadow"] == f"inset 0 0 0 2px {danger}"
    assert wrong["background-color"].startswith(f"color-mix(in srgb, {danger} 8%")


@pytest.mark.parametrize("layout", [Switcher, Grid])
def test_sections_below_each_other_have_the_space_of_sections(layout: Any) -> None:
    [(key, rule)] = shared.get_narrow_rows(THEME).items()
    assert rule == {"row-gap": THEME.sizes.xxxl * 1.25}
    assert shared.get_narrow_rows(THEME.with_plain_elements(False)) == {}

    def fits(*children: AnyChildren, **attrs: Any) -> bool:
        page = show(layout(*children, id="x", **attrs))
        return match(find(page, "x")[0], str(key))

    for part in section, div, Stack:
        assert fits(part(h2("A"), p("B")), part(h2("C"), p("D")))
    # Cards have an edge, and a space of the application wins
    assert not fits(Card(h2("A")), Card(h2("B")))
    assert not fits(div(p("A")), div(p("B")))
    assert not fits(section(h2("A")), section(h2("B")), gap="s")
    assert not fits(section(h2("A")), section(h2("B")), gap="3px")


def test_a_message_is_as_wide_as_its_place_and_like_a_badge_in_a_row() -> None:
    message = Message("Closed on Monday", id="x")
    for parent in main, Band, Card, Box, div, Stack:
        assert get(show(parent(message)), "x", "inline-size") in (None, "100%")
    badge = show(Badge("New", id="x")).styles
    [badge_style] = [x for x in badge.values() if x.get("display") == "inline-block"]
    for page in (
        show(Cluster(message)),
        show(ul(li(message))),
        show(table(tr(td(message)))),
        show(List(Item("Ann", note=Stack("16:00", message)))),
        show(Cluster(message, classes=["compact"])),
    ):
        [node] = find(page, "x")
        assert page.styles[node]["inline-size"] == "fit-content"
        for name in ("font-size", "border-radius"):
            assert page.styles[node][name] == badge_style[name]
        assert page.styles[node.children[0]]["padding"] == badge_style["padding"]


def test_a_message_has_the_colors_of_a_colored_ground() -> None:
    message = Message(Title("Closed"), "On Monday", kind="warning", id="x")

    def is_colored(parent: BaseElement) -> bool:
        page = show(parent)
        [node] = find(page, "x")
        nodes = node, *node.children
        areas = {page.styles[x].get("background-color") for x in nodes}
        assert ("transparent" in areas) == (page.styles[node].get("color") == "inherit")
        return areas != {"transparent"}

    for parent in (
        Hero(message, invert=True),
        Hero(h1("Bread"), side=message, invert=True),
        Box(message, invert=True),
        Hero(Box(message, invert=True)),
        Card(Box(message, invert=True)),
        *(Card(message, kind=kind) for kind in KINDS),
        Hero(Card(message, kind="primary")),
    ):
        assert not is_colored(parent)
    for parent in (
        Band(message),
        # Only a light gray without a look, and a warning has to look like one
        Hero(message),
        Hero(h1("Bread"), side=message),
        Card(message),
        Hero(h1("Bread"), side=Card(message)),
        Box(Card(message), invert=True),
        Box(Box(message), invert=True),
    ):
        assert is_colored(parent)


def test_only_a_problem_is_a_loud_badge() -> None:
    for theme in LightTheme(), DarkTheme():
        rules: Any = from_components(Badge, theme=theme)
        assert rules[".badge"]["border"] == f"{theme.borders.thin} solid transparent"
        for kind in shared.KINDS:
            is_loud = "border-color" in rules[f".badge:where(.{kind})"]
            assert is_loud == (kind in ("warning", "danger"))


@pytest.mark.parametrize(
    ("side", "is_at_end"),
    [
        (Card(h3("Wednesday 23 September")), True),
        ("Wednesday 23 September", True),
        (Card(img(src="a.png", alt="")), True),
        (img(src="a.png", alt=""), False),
        (Frame(img(src="a.png", alt="")), False),
    ],
)
def test_the_facts_of_an_opening_end_with_its_buttons(
    side: Any, is_at_end: bool
) -> None:
    page = show(Hero(h1("Bread"), Button("Order"), side=side))
    [style] = [
        page.styles[x] for x in page.root.walk() if x.attrs.get("class") == "sidebar"
    ]
    assert (style.get("align-self") == "flex-end") == is_at_end
    # A date stays in one line. A picture has nearly a half
    width = "max(var(--_ludic-side-width), 50% - var(--_ludic-gap))"
    if is_at_end:
        width = "max-content"
    assert style["flex-basis"] == width
    [row] = [
        page.styles[x]
        for x in page.root.walk()
        if "with-sidebar" in x.attrs.get("class", "")
    ]
    assert (row.get("align-items") == "center") is not is_at_end


def test_a_badge_at_the_end_of_a_card_is_at_the_bottom() -> None:
    badge = Badge("New", id="x")
    ends: list[Any] = [badge, Cluster(badge, id="x"), Button("Buy", id="x")]
    for end in ends:
        page = show(Card(h3("Bread"), p("Text"), end))
        assert page.styles[find(page, "x")[0]]["margin-block-start"] == "auto"
    ends = [p("Text", id="x"), Cluster(badge, b("€12"), id="x")]
    for end in ends:
        page = show(Card(h3("Bread"), end))
        assert page.styles[find(page, "x")[0]]["margin-block-start"] != "auto"


def test_the_title_of_a_card_breaks_before_a_badge_goes_below_it() -> None:
    def get_flex(parent: Any, **attrs: Any) -> str | None:
        page = show(parent(Cluster(h3("A long title", id="x"), Badge("New"), **attrs)))
        return get(page, "x", "flex")

    assert get_flex(Card, justify="space-between") == "1 1 min-content"
    # Otherwise, the badge would go to the other edge, where nobody asked for it
    assert get_flex(Card) is get_flex(section, justify="space-between") is None


def test_a_menu_on_a_phone_needs_less_space_but_is_high_enough() -> None:
    css = format_styles(from_components(Navigation, theme=THEME))
    start = "@media (max-width: 30em) { "
    lines = [x for x in css.splitlines() if x.startswith(start)]
    rules = "\n".join(x.removeprefix(start).removesuffix(" }") for x in lines)
    menu = Navigation({"Breads": "/b", "Cakes": "/c"})
    page = Page(
        parse_html(HtmlPage(NavBar(menu, id="x"), menu).to_html()),
        parse_css(rules, has_all=True),
    )
    assert get(page, "x", "--_ludic-nav") == "0.35rem"
    inside, _, outside, _ = (page.styles[x] for x in find(page, "a"))
    assert (inside["min-block-size"], inside["font-size"]) == ("2.75rem", "0.9em")
    assert outside == {}


def test_an_address_is_upright() -> None:
    assert get(show(address("14 Mill Lane")), "address", "font-style") == "normal"


@pytest.mark.parametrize("parent", [section, Stack, Card])
def test_details_below_each_other_are_a_list(parent: Any) -> None:
    items = [details(summary("Why?"), p("Because.")) for _ in range(3)]
    page = show(parent(*items))
    styles = [page.styles[x] for x in find(page, "details")]
    line = f"{THEME.borders.thin} solid {THEME.colors.line}"
    # Below it, where an application writes its own line, which then replaces this one
    assert [x.get("border-block-end") for x in styles] == [line, line, None]
    assert not any("border-block-start" in x for x in styles)
    for style in styles[:-1]:
        assert style["padding-block-end"] == THEME.sizes.xxxs
    if parent is not Card:  # It has a gap
        for style in styles[1:]:
            assert style["margin-block-start"] == THEME.sizes.xxxs


def test_other_details_have_no_line() -> None:
    items = [details(summary("Why?")) for _ in range(2)]
    for children in (
        [Grid(*items)],
        [items[0], p("Text"), items[1]],
        [details(summary("1"), class_="own"), details(summary("2"), class_="own")],
    ):
        page = show(section(*children))
        for node in find(page, "details"):
            assert page.styles[node].get("border-block-end") is None
