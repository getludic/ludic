"""Every design for ``look`` of a theme. A new one gets all these tests by its name."""

import re
import subprocess
import sys
import warnings
from collections.abc import Callable, Iterator, Mapping
from random import Random
from typing import Any, get_args, override

import pytest

from looks.pages import everything
from ludic.catalog.cards import Card
from ludic.catalog.forms import Form, InputField
from ludic.catalog.layouts import Band, Box, Hero, Stack, Switcher
from ludic.catalog.lists import Item
from ludic.catalog.messages import Message, Title
from ludic.catalog.navigation import NavBar, Navigation
from ludic.catalog.pages import (
    _MAX_CHANGES,
    Body,
    ColorSchemeToggle,
    Head,
    HtmlPage,
)
from ludic.catalog.shared import KINDS
from ludic.catalog.stats import Stat
from ludic.checks import check_attributes
from ludic.html import (
    a,
    article,
    aside,
    b,
    dd,
    details,
    div,
    dl,
    dt,
    footer,
    h1,
    h2,
    h3,
    main,
    p,
    section,
    span,
    summary,
    ul,
)
from ludic.style_checks import check_component
from ludic.styles import format_styles, from_loaded
from ludic.styles.looks import FACTS, KIND_TEXTS, NAME, blueprint, get_shade_on, pebble
from ludic.styles.looks.pebble import get_stone_on
from ludic.styles.themes import (
    Buttons,
    Colors,
    DarkTheme,
    Fonts,
    Header,
    Headers,
    LightTheme,
    Look,
    Theme,
    load_look,
)
from ludic.styles.utils import get_contrast, is_dark, mix, pick_readable_color_for
from ludic.styles.variables import name_values
from ludic.types import AnyChildren

from .cascade import (
    RGB,
    Node,
    Page,
    blend,
    get_specificity,
    match,
    parse_color,
    parse_css,
    parse_html,
    split_list,
)
from .test_contrast import contrast
from .test_own_rules import OTHERS

LOOKS: tuple[Look, ...] = get_args(Look.__value__)
BRANDS = {"dark": "#1c3a5e", "light": "#f5d76e", "gray": "#7d7d7d", "loud": "#ff2d95"}
GENERIC = {"serif", "sans-serif", "monospace", "system-ui"}
LONGEST = 12_200  # What a look adds to the CSS of a page

each_look = pytest.mark.parametrize("look", LOOKS)
each_base = pytest.mark.parametrize("base", [LightTheme, DarkTheme])


def get_rules(rules: Mapping[Any, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
    """Get the selectors with what is in them, also those inside of at-rules."""
    for key, value in rules.items():
        if isinstance(value, Mapping):
            yield str(key), {k: v for k, v in value.items() if not isinstance(v, dict)}
            yield from get_rules(value)


def get_css(theme: Theme) -> str:
    return from_loaded(cache=True, theme=theme).css


def get_values(theme: Theme) -> dict[str, str]:
    """Get the CSS variables of a page."""
    pairs = re.findall(r"--ludic-([\w-]+): ([^;]+);", get_css(theme).partition("\n")[0])
    return dict(pairs)


@each_look
@each_base
@pytest.mark.parametrize("brand", BRANDS)
def test_page_with_everything(look: Look, base: type[Theme], brand: str) -> None:
    theme = base(look=look, colors=Colors(primary=BRANDS[brand]))
    html = theme.use(everything.page()).to_html()
    assert get_css(theme) in html
    colors = theme.colors
    for area in (colors.background, colors.surface, colors.card):
        for text in (colors.text, colors.primary.text):
            assert get_contrast(text, area) >= 4.5, (text, area)

    check_attributes()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            check_component(base, load_look(look).get_styles(theme))
    finally:
        check_attributes(False)


@each_look
def test_classes_exist_in_the_catalog(look: Look) -> None:
    page = parse_html(everything.page().to_html())
    known = {x for node in page.walk() for x in node.attrs.get("class", "").split()}
    known |= {*re.findall(r"\.([a-z][\w-]*)", get_css(LightTheme()))}
    rules = load_look(look).get_styles(LightTheme(look=look))
    selectors = " ".join(key for key, _ in get_rules(rules) if key[0] != "@")
    assert {*re.findall(r"\.([a-zA-Z][\w-]*)", selectors)} - known == set()


@each_look
def test_notes_with_a_kind_are_readable_in_the_opening(look: Look) -> None:
    """Red and green for the page are lost on the color of the customer."""
    rules = [*get_rules(load_look(look).get_styles(LightTheme(look=look)))]
    areas = [rule for _, rule in rules if "--ludic-colors-surface" in rule]
    own = [rule for key, rule in rules if ".stat > p" in key]
    for rule in areas:
        names = [f"--ludic-{x}-color" for x in KIND_TEXTS]
        assert {rule[x] for x in names} == {"currentcolor"}
    assert areas or own == [{"color": "inherit"}] or look in ("newspaper", "1.6")


@each_look
@each_base
def test_a_number_with_a_kind_is_readable(look: Look, base: type[Theme]) -> None:
    """Without a note, the number has the color. Large texts get no exception."""
    theme = base(look=look)
    page = HtmlPage(
        *(
            parent(Stat("3", label="Late", kind=kind))
            for parent in (div, Card, Box)
            for kind in KINDS
        )
    )
    # The first line has the values of the theme
    css = get_css(theme).partition("\n")[2]
    rules = [(x, rule) for key, rule in parse_css(css) for x in split_list(key)]
    result = Page(parse_html(page.to_html()), rules)
    own = load_look(look).get_styles(theme).get(":root", {})
    result.values = get_values(theme) | {
        name.removeprefix("--ludic-"): str(value) for name, value in own.items()
    }
    nodes = result.root.walk()
    numbers = [x for x in nodes if x.attrs.get("class") == "stat-value"]
    assert len(numbers) == 3 * len(KINDS)
    assert len({result.text(number) for number in numbers}) >= len(KINDS)
    for number in numbers:
        ratio = contrast(result.text(number), result.background(number))
        assert ratio >= 4.5, number


@each_look
@each_base
@pytest.mark.parametrize("primary", ["#1c5c46", "#f5b82e"])
def test_areas_know_if_they_are_dark(
    look: Look, base: type[Theme], primary: str
) -> None:
    """Otherwise, the icon of a date is black on dark green."""
    theme = base(look=look, colors=Colors(primary=primary))
    rules = [rule for _, rule in get_rules(load_look(look).get_styles(theme))]
    schemes = [
        (rule.get("--look-on") or rule.get("color"), str(scheme))
        for rule in rules
        for name in ("--ludic-color-scheme", "color-scheme")
        if (scheme := rule.get(name)) in ("light", "dark")
    ]
    for text, scheme in schemes:
        # A rule for checkboxes has no color
        assert text is None or is_dark(text) == (scheme == "light")
    assert schemes or look in ("newspaper", "1.6")


@each_look
def test_a_long_badge_can_break(look: Look) -> None:
    for key, rule in get_rules(load_look(look).get_styles(LightTheme(look=look))):
        if ".badge" in key:
            assert rule.get("white-space") != "nowrap", key
            is_wide = rule.get("inline-size") == "max-content"
            assert not is_wide or "100%" in rule["max-inline-size"]


@each_look
@each_base
def test_css_has_nothing_to_load_and_leaves_room(look: Look, base: type[Theme]) -> None:
    theme = base(look=look)
    css = format_styles(load_look(look).get_styles(theme))
    for text in ("!important", "url(", "://", "@import", "@font-face"):
        assert text not in css

    fonts = [theme.fonts.primary, theme.fonts.secondary, theme.fonts.monospace]
    for _, rule in get_rules(load_look(look).get_styles(theme)):
        names = [rule[x] for x in ("font", "font-family") if x in rule]
        fonts += [x for x in names if x != "inherit"]
    assert {re.split(r"[,\s]+", str(x))[-1] for x in fonts} <= GENERIC


@pytest.mark.parametrize("look", ["label", "newspaper"])
def test_dark_page_has_the_color_of_the_customer(look: Look) -> None:
    def get_page(primary: str, **others: str) -> str:
        colors: dict[str, Any] = {"primary": primary, **others}
        return str(DarkTheme(look=look, colors=Colors(**colors)).colors.background)

    blue, brown = get_page("#7cc4ee"), get_page("#8b4513")
    assert int(blue[5:], 16) > int(blue[1:3], 16)
    assert int(brown[5:], 16) < int(brown[1:3], 16)
    assert get_page("#7cc4ee", background="#231f1a") == "#231f1a"


@pytest.mark.parametrize("look", ["label", "newspaper"])
@each_base
def test_lines_of_fields_are_seen_and_softer_than_a_text(
    look: Look, base: type[Theme]
) -> None:
    random = Random(19)  # noqa: S311
    colors = [f"#{random.randrange(1 << 24):06x}" for _ in range(50)]
    for color in (*BRANDS.values(), "#000", "#fff", "#39ff14", *colors):
        theme = base(look=look, colors=Colors(primary=color))
        line = get_values(theme)["look-field"]
        areas = theme.colors.background, theme.colors.card, theme.colors.surface
        for area in areas:
            ratio = get_contrast(line, area)
            assert 3 <= ratio < get_contrast(theme.colors.text, area), (color, area)


@pytest.mark.parametrize("look", ["label", "newspaper"])
@each_base
def test_letters_of_a_problem_are_readable(look: Look, base: type[Theme]) -> None:
    random = Random(20)  # noqa: S311
    colors = [f"#{random.randrange(1 << 24):06x}" for _ in range(50)]
    for color in ("#000", "#fff", "#39ff14", *colors):
        theme = base(look=look, colors=Colors(danger=color, warning=color))
        values = get_values(theme)
        for kind in ("danger", "warning"):
            ratio = get_contrast(values[f"look-{kind}"], values[f"look-on-{kind}"])
            assert ratio >= 4.5, (color, kind)


def test_a_secondary_button_in_a_colored_opening_has_a_line() -> None:
    button = a("Rooms", href="#", classes=["btn", "secondary"])
    body = Body(NavBar("Heron"), Hero(h1("Heron"), button), main(button))
    rules = parse_css(get_css(LightTheme(look="label")), has_all=True)
    rules = [x for x in rules if ":not(:hover" in x[0] or not OTHERS.search(x[0])]
    page = PageOfLook(parse_html(body.to_html()), rules)
    opening, below = find(page.root, "btn")
    line = page.styles[opening]["border-color"]
    assert page.resolve(opening, line) == "currentcolor"
    assert page.resolve(below, page.styles[below]["border-color"]) == "transparent"


def test_headings_in_label_stand_on_the_axis_of_their_text() -> None:
    """In every box that somebody can write, also in one inside of another."""
    texts = p("From the 5th to the 20th."), p("Next day: Tuesday")
    box = h2("15 % less"), *texts
    boxes: list[Callable[[*tuple[AnyChildren, ...]], Any]] = [
        section,
        div,
        article,
        aside,
        lambda *x: div(*x, class_="deal"),
        lambda *x: section(*x, class_="deal"),
        lambda *x: Box(*x),
        lambda *x: Band(*x),
        lambda *x: Message(*x),
        lambda *x: Stack(*x),
        lambda *x: Card(*x),
        lambda *x: Card(*x, Form(InputField(name="day", label="Day"))),
        lambda *x: Switcher(div(*x), section(*x)),
        lambda *x: Hero(h1("Movers"), side=div(*x, class_="deal")),
    ]
    inside = [outer(inner(*box)) for outer in boxes for inner in boxes]
    deeper = [section(div(inner(section(*box)))) for inner in boxes]
    alone = [x(h2("One text"), p("Closed.")) for x in boxes]
    body = main(*box, *(x(*box) for x in boxes), *inside, *deeper, *alone)

    names = {"text-align", "margin-inline"}
    rules = [
        (key, rule)
        for key, rule in parse_css(get_css(LightTheme(look="label")), has_all=True)
        if {x for x in rule if x in names or x.startswith("--look")}
        and not OTHERS.search(key)
    ]
    page = PageOfLook(parse_html(Body(body).to_html()), rules)

    def is_in_the_middle(node: Node) -> bool:
        """Its letters are, or it is a column there, whose text is on the left."""
        margin = page.resolve(node, page.styles[node].get("margin-inline", ""))
        width = page.resolve(node, page.styles[node].get("width", "100%"))
        is_column = margin == "auto" and width != "100%"
        return is_column or page.find(node, "text-align") == "center"

    pairs = [(x, x.next) for x in page.root.walk() if x.tag == "h2" and x.next]
    axes = {(is_in_the_middle(x), is_in_the_middle(y)) for x, y in pairs}
    assert [x for x, y in pairs if is_in_the_middle(x) != is_in_the_middle(y)] == []
    assert len(pairs) > 250 and axes == {(True, True), (False, False)}


@each_look
@each_base
def test_values_of_the_application_win(look: Look, base: type[Theme]) -> None:
    given = {"background": "#fbfaf6", "text": "#101820", "card": "#fffef9"}
    given |= {"surface": "#ece7db", "line": "#998866", "primary": "#1f5c46"}
    colors: dict[str, Any] = given
    theme = base(
        look=look,
        page_width="50rem",
        colors=Colors(**colors),
        fonts=Fonts(primary="Georgia, serif"),
        headers=Headers(h1=Header(anchor=True), h2="3rem", weight=500),
        buttons=Buttons(color="#334455", background_color="#ddeeff"),
    )
    values = get_values(theme)
    for name, color in given.items():
        assert values[f"colors-{name}"] == color
    assert values["buttons-color"] == "#334455"
    assert values["buttons-background-color"] == "#ddeeff"
    assert (values["page-width"], values["headers-h2-size"]) == ("50rem", "3rem")
    assert (values["fonts-primary"], theme.headers.weight) == ("Georgia, serif", 500)
    # The rest is from the look
    others = base(look=look)
    assert theme.fonts.secondary == others.fonts.secondary
    assert theme.headers.h1.size == others.headers.h1.size
    assert theme.headers.h1.anchor

    # The variables have to arrive, so no rule for the page sets them again. Only the
    # primary color can be another one, if a button of it could not be seen.
    names = {*name_values(theme)[1]} - {"colors-primary"}
    for selector, rule in get_rules(load_look(look).get_styles(theme)):
        if {":root", "html", "body"} & {*re.split(r",\s*", selector)}:
            changed = {x.removeprefix("--ludic-") for x in rule} & names
            assert not changed and not {"background", "background-color"} & {*rule}


@each_look
@pytest.mark.parametrize(
    ("base", "page"),
    [(LightTheme, x) for x in ("#ffffff", "#fbf9f4", "#f2f2f2", "#cfe3d8", "#e8d9c0")]
    + [(DarkTheme, x) for x in ("#000000", "#141210", "#1d1d1d", "#16302a", "#2d3a4f")],
)
@pytest.mark.parametrize("brand", BRANDS)
def test_cards_are_seen_on_any_page(
    look: Look, base: type[Theme], page: str, brand: str
) -> None:
    given = Colors(primary=BRANDS[brand], background=page)
    theme = base(look=look, colors=given)
    colors = theme.colors
    assert colors.background == page
    for area in (page, colors.card, colors.surface):
        assert get_contrast(colors.text, area) >= 4.5, area

    # The other designs have a line around their cards, or none that is an area
    is_seen = get_contrast(colors.card, page) > 1.06
    if look == "board":
        assert is_seen or get_values(theme)["look-edge"] != "transparent"
    if look in ("pebble", "poster"):
        assert is_seen


def test_quiet_buttons_are_readable_and_seen_on_any_color() -> None:
    """A tint of white text would make a color lighter that has just 4.5:1 with it."""
    random = Random(17)  # noqa: S311
    colors = [f"#{random.randrange(1 << 24):06x}" for _ in range(2000)]
    # These have nearly the lowest contrast with white or with black
    for color in (*BRANDS.values(), "#767676", "#777777", "#e32929", "#000", *colors):
        text = pick_readable_color_for(color)
        shade = get_shade_on(color, text)
        match = re.fullmatch(r"color-mix\(in srgb, (#\w+) 18%, transparent\)", shade)
        assert match
        button = mix(match[1], color, 0.18)
        assert get_contrast(button, text) >= 4.5, color
        assert get_contrast(button, color) > 1.08, color


def test_a_card_in_the_opening_is_readable_and_seen_on_any_color() -> None:
    random = Random(18)  # noqa: S311
    colors = [f"#{random.randrange(1 << 24):06x}" for _ in range(2000)]
    for color in (*BRANDS.values(), "#767676", "#777777", "#000", "#fff", *colors):
        text = pick_readable_color_for(color)
        match = re.search(r"(#\w+) (\d+)%", get_stone_on(color, text))
        assert match
        card = mix(match[1], color, int(match[2]) / 100)
        assert get_contrast(card, text) >= 4.5, color
        assert get_contrast(card, color) > 1.08, color


@pytest.mark.parametrize("look", [x for x in LOOKS if x != "1.6"])
def test_a_look_does_not_need_a_color(look: Look) -> None:
    assert LightTheme(look=look).colors.primary == LightTheme().colors.primary
    assert DarkTheme(look=look).colors.primary == DarkTheme().colors.primary


@each_look
def test_styles_of_the_application_win(look: Look) -> None:
    def get_lines(**values: Any) -> list[str]:
        return get_css(LightTheme(**values)).splitlines()

    styles = {x: {"rotate": "1deg"} for x in ("h1", "body", ".card", "td")}
    lines, others = get_lines(look=look, styles=styles), {*get_lines()[1:]}
    own = [x for x in lines if "rotate: 1deg" in x]
    of_look = [x for x in lines[1:] if x not in others and x not in own]
    # All of them are after the look and as strong as one class, and it is not stronger
    assert len(own) == 4 and lines.index(own[0]) > lines.index(of_look[-1])
    for selector, _ in parse_css("\n".join(own), has_all=True):
        assert get_specificity(selector) == (0, 1, 0)
    for key, _ in parse_css("\n".join(of_look), has_all=True):
        for selector in split_list(key):
            assert get_specificity(selector)[:2] <= (0, 1), selector


@each_look
def test_light_and_dark_on_one_page(look: Look) -> None:
    light = LightTheme(look=look, styles={"h1": {"rotate": "1deg"}})
    dark = DarkTheme(look=look, colors=Colors(primary="#f5d76e"))
    html = HtmlPage(Head(theme=light, dark_theme=dark), Body()).to_html()
    changes = html.partition("ludic-dark-styles")[2].partition("</style>")[0]
    # The rules are the same, so only the values are there
    assert 0 < changes.count("{") <= 2
    assert f"--ludic-colors-background: {dark.colors.background};" in changes


@each_look
def test_size_of_the_css(look: Look) -> None:
    before = get_css(LightTheme())
    assert len(get_css(LightTheme(look=look))) - len(before) <= LONGEST


@each_look
def test_size_of_another_theme(look: Look) -> None:
    """A theme for each customer adds only this to a page."""
    theme = LightTheme(look=look)
    other = from_loaded(cache=True, theme=DarkTheme(look=look))
    changes = other.get_changes(from_loaded(cache=True, theme=theme))
    assert changes is not None and len(changes) < _MAX_CHANGES / 2


def test_1_6_has_the_old_colors() -> None:
    colors = LightTheme(look="1.6").colors
    assert (colors.primary, colors.success) == ("#4ecdc4", "#c7f464")
    assert DarkTheme(look="1.6").colors.primary == DarkTheme().colors.primary
    given = Colors(primary="#1f5c46", background="#fdf6e3")
    own = LightTheme(look="1.6", colors=given).colors
    assert (own.primary, own.success) == ("#1f5c46", "#c7f464")
    assert (own.card, own.surface, own.text) == ("#fdf6e3", "#f2f2f2", "#414549")

    # The button has a color of its own, as in 1.6 and not as in the other looks
    lines = get_css(LightTheme(look="1.6")).splitlines()
    rules = [x for x in lines if x.startswith(".btn:where(.secondary) {")]
    assert "background-color: var(--ludic-colors-secondary)" in rules[-1]


@pytest.mark.parametrize("is_styled", [True, False])
def test_1_6_leaves_plain_elements_to_the_application(is_styled: bool) -> None:
    """In 1.6, ``table { ... }`` in a file of the application was stronger."""
    theme = LightTheme(look="1.6", style_plain_elements=is_styled)
    look = load_look("1.6")
    get_rules = look.get_plain_elements if is_styled else look.get_unstyled_elements
    rules = get_rules(theme)
    page = HtmlPage(Head(theme=theme), Body()).to_html()
    for selector, _ in parse_css(format_styles(rules), has_all=True):
        assert get_specificity(selector)[:2] == (0, 0), selector
        assert selector in page


def test_1_6_has_the_class_of_the_list_in_a_menu() -> None:
    menu = Navigation({"Home": "/"})
    assert 'class="stack small"' in LightTheme(look="1.6").use(menu).to_html()
    assert 'class="stack tiny"' in LightTheme().use(menu).to_html()


def test_mistakes() -> None:
    names = ", ".join(map(repr, LOOKS))
    with pytest.raises(ValueError, match=re.escape(names)) as error:
        LightTheme(look="lable")  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
    assert "LightTheme got look='lable'. It can be " in str(error.value)

    head = Head(theme=LightTheme(look="label"), dark_theme=DarkTheme())
    with pytest.raises(ValueError, match="Both themes of a page need the same look"):
        head.to_html()


def test_a_look_is_imported_only_when_a_theme_has_it() -> None:
    code = (
        "import sys, ludic.html, ludic.catalog.pages as pages\n"
        "from ludic.styles.themes import LightTheme\n"
        "pages.HtmlPage('Hello').to_html()\n"
        "get = lambda: [x for x in sys.modules if 'styles.looks' in x]\n"
        "assert not get(), get()\n"
        "LightTheme(look='label')\n"
        "assert get() == ['ludic.styles.looks', 'ludic.styles.looks.label'], get()\n"
    )
    subprocess.run([sys.executable, "-c", code], check=True)  # noqa: S603


@each_look
def test_a_question_in_a_card_or_form_has_no_frame(look: Look) -> None:
    """Its text begins where the others do."""
    question = details(summary("I cannot come"), "Tell us who comes instead.")
    places: list[AnyChildren] = [
        Card(question),
        Box(div(question)),
        Message(question),
        ul(Item("Monday", note=question)),
        Form(question),
    ]
    rules = load_look(look).get_styles(LightTheme(look=look))
    names = [
        x
        for key, rule in get_rules(rules)
        if "padding" in rule
        for x in split_list(key)
    ]

    def find_frames(*children: AnyChildren) -> list[str]:
        page = parse_html(main(*children).to_html())
        found = [node for node in page.walk() if node.tag == "details"]
        return [key for key in names for node in found if match(node, key)]

    assert bool(find_frames(question)) == (look in ("pebble", "poster"))
    assert find_frames(*places) == []


def find(root: Node, name: str) -> list[Node]:
    return [x for x in root.walk() if name in x.attrs.get("class", "").split()]


def get_areas(look: Look, no_color: str = "") -> list[str]:
    """Get the selectors of what has a background and a color for its letters."""
    styles = {**load_look(look).get_styles(LightTheme(look=look))}
    styles.pop("@media print", None)
    return [
        selector
        for key, rule in get_rules(styles)
        if "--look-on" in rule
        or rule.get("color", no_color) != no_color
        and {"background", "background-color"} & {*rule}
        for selector in split_list(key)
    ]


@each_look
def test_a_band_can_be_the_opening(look: Look) -> None:
    """It gets the same color as a ``Hero``, below the bar or as the first in main."""
    areas = get_areas(look)
    for opening in (
        Body(NavBar(b("Bakery")), Hero("Closed"), main()),
        Body(NavBar(b("Bakery")), Band("Closed"), main()),
        Body(NavBar(b("Bakery")), main(Band("Closed"), Band("Other"))),
    ):
        first, *others = find(parse_html(opening.to_html()), "band")
        has_color = look not in ("newspaper", "1.6")
        assert any(match(first, x) for x in areas) == has_color
        assert not any(match(x, key) for x in others for key in areas)


def test_facts_in_the_opening_are_a_row() -> None:
    """But a form needs the place at the side."""

    def find_rows(side: AnyChildren) -> list[Node]:
        page = parse_html(main(Hero(h1("Bread"), side=side)).to_html())
        return [x for x in page.walk() if match(x, FACTS)]

    assert len(find_rows(Card(h3("Today"), p("Open until five")))) == 1
    assert find_rows(Card(Form(InputField(name="day", label="Day")))) == []


def test_three_facts_take_the_whole_width_in_pebble() -> None:
    """One or two stay at the left. Every name in a list is a fact too."""

    def is_spread(*facts: AnyChildren) -> bool:
        page = parse_html(main(Hero(h1("Bread"), side=Card(*facts))).to_html())
        key = f"{FACTS} > .card:has({pebble.MANY})"
        return any(match(x, key) for x in page.walk())

    pairs = [dt("Open"), dd("Today"), dt("Price"), dd("€14"), dt("Seats"), dd("6")]
    assert is_spread(p("One"), p("Two"), p("Three"))
    assert is_spread(dl(*pairs))
    assert is_spread(p("One"), dl(*pairs[:4]))
    assert not is_spread(p("One"), p("Two"))
    assert not is_spread(p("One"), dl(*pairs[:2]))
    assert not is_spread(dl(*pairs[:4]))


@pytest.mark.parametrize(
    "name", [a("Bakery", href="/"), b("Bakery"), div(b("Bakery"), span("Tuesday"))]
)
def test_name_of_the_customer(name: AnyChildren) -> None:
    bar = NavBar(name, Navigation({"Bread": "/"})).to_html()
    [found] = [x for x in parse_html(bar).walk() if match(x, NAME)]
    assert found.tag in ("a", "b")


@pytest.mark.parametrize("look", [x for x in LOOKS if x != "1.6"])
def test_areas_are_black_and_white_on_paper(look: Look) -> None:
    """Browsers print no backgrounds, and light letters would be pale."""
    styles = load_look(look).get_styles(LightTheme(look=look))
    [(selector, printed), *_] = get_rules(styles["@media print"])
    assert printed["--look-on"] == printed["color"] == "#000"
    assert printed["--look-in"] == "#fff"
    keys = get_areas(look, no_color="inherit")
    page = parse_html(everything.page().to_html())
    opening = Body(NavBar("Bakery"), Band(h1("Bread")), main(), footer("Street 1"))
    nodes = [*page.walk(), *parse_html(opening.to_html()).walk()]
    areas = [x for x in nodes if any(match(x, key) for key in keys)]
    assert areas or look == "newspaper"
    names = [selector.replace(":not(#_)", ""), ".badge", ".message", ".message *"]
    names += ["input", "select", "textarea"]  # Dark letters on a light ground
    assert [x for x in areas if not any(match(x, y) for y in names)] == []


def test_marks_of_rows_are_one_line_only_in_board() -> None:
    """There, the mark at the edge is as high as the row. Elsewhere, it is a badge."""
    for look in get_args(Look.__value__):
        sides = [
            rule.get("align-self")
            for key, rule in get_rules(
                load_look(look).get_styles(LightTheme(look=look))
            )
            if ".entry-side:has(> .badge" in key
        ]
        assert sides == (["stretch"] if look == "board" else [])


def test_a_heading_of_a_band_has_the_line_of_a_part() -> None:
    page = Body(main(h1("A"), section(h2("B")), Band(h2("C")), Box(h2("D"))))
    nodes = [x for x in parse_html(page.to_html()).walk() if x.tag == "h2"]
    assert [match(node, blueprint.PART) for node in nodes] == [True, True, False]


def test_1_6_switch_is_seen_in_a_dark_bar() -> None:
    rules = [*get_rules(load_look("1.6").get_styles(LightTheme(look="1.6")))]
    keys = [key for key, rule in rules if ".color-scheme-toggle" in key and rule]
    for is_dark_bar in (False, True):
        bar = NavBar(ColorSchemeToggle(), invert=is_dark_bar)
        [switch] = find(parse_html(bar.to_html()), "color-scheme-toggle")
        assert any(match(switch, x, "hover") for x in keys) != is_dark_bar


VARIABLE = re.compile(r"var\((--[\w-]+)(?:, ([^()]*(?:\([^()]*\))?[^()]*))?\)")
MIX = re.compile(r"color-mix\(in srgb, (\S+) ([\d.]+)%, transparent\)")
COLOR = r"color-mix\([^()]*\)|#[0-9a-f]{3,6}\b"


class PageOfLook(Page):
    """A page whose areas give their own values to the variables of the theme."""

    def find(self, node: Node | None, name: str) -> str:
        """Get the value from the element or its next parent that has one."""
        while node:
            value = self.resolve(node, self.styles[node].get(name, ""))
            if value not in ("", "inherit", "initial"):
                return value
            node = node.parent
        return self.values.get(name, "")

    def resolve(self, node: Node, value: str) -> str:
        while found := VARIABLE.search(value):
            name, other = found[1], found[2] or ""
            start = node.parent if value == self.styles[node].get(name) else node
            text = self.find(start, name) or other
            value = value.replace(found[0], text)
        return value

    @override
    def color(self, node: Node) -> RGB:
        return parse_color(self.find(node, "color"))

    @override
    def background(self, node: Node | None) -> RGB:
        while node:
            style = self.styles[node]
            value = style.get("background-color") or style.get("background", "")
            # Not the colors of gradients, which are in parentheses
            parts = re.sub(r"[\w-]+-gradient(\((?:[^()]|\([^()]*\))*\))", "", value)
            colors = re.findall(COLOR, self.resolve(node, parts))
            if colors and (mixed := MIX.fullmatch(colors[-1])):
                below = self.background(node.parent)
                return blend(parse_color(mixed[1]), below, float(mixed[2]) / 100)
            if colors:
                return parse_color(colors[-1])
            node = node.parent
        return 255, 255, 255


@each_look
@each_base
@pytest.mark.parametrize("brand", BRANDS)
def test_areas_are_readable(look: Look, base: type[Theme], brand: str) -> None:
    theme = base(look=look, colors=Colors(primary=BRANDS[brand]))
    text = b("Text")
    messages = [Message(Title(text), text, kind=x) for x in KINDS]
    bodies = [
        Body(NavBar(text), Hero(h1(text), *messages), main()),
        Body(NavBar(text), Hero(h1(text), side=Card(*messages)), main()),
        Body(NavBar(text), Band(h1(text), *messages), main()),
        Body(NavBar(text, invert=True), Hero(text, h1(text), p(text), invert=True)),
        Body(NavBar(text), Band(text, h1(text), p(text), invert=True), main()),
        Body(main(Band("Text"), Band(h2(text), p(text), invert=True))),
        Body(main(p("Text"), Box(text, h3(text), p(text), invert=True))),
    ]
    rules = parse_css(get_css(theme), has_all=True)
    rules = [rule for rule in rules if not OTHERS.search(rule[0])]
    for body in bodies:
        root = parse_html(theme.use(HtmlPage(Head(), body)).to_html())
        page = PageOfLook(root, rules)
        page.values = {f"--ludic-{x}": y for x, y in get_values(theme).items()}
        texts = [node for node in root.walk() if node.tag == "b"]
        ratios = [contrast(page.color(x), page.background(x)) for x in texts]
        assert min(ratios) >= 4.5, texts[ratios.index(min(ratios))].parent


@each_look
def test_a_band_with_a_kind_has_lines(look: Look) -> None:
    bands = Band("Plain"), Band("Late", kind="warning")
    root = parse_html(Body(main(Hero("Bakery"), *bands)).to_html())
    rules = parse_css(get_css(LightTheme(look=look)), has_all=True)
    page = PageOfLook(root, [x for x in rules if not OTHERS.search(x[0])])
    _, plain, late = (page.styles[x] for x in find(root, "band"))
    assert "inset" in late["box-shadow"]
    assert "inset" not in plain.get("box-shadow", "")
    assert late.get("padding-block") != "0"
