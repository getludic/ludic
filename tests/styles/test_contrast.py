"""The text of the catalog must be readable on its background in both themes."""

import pkgutil
import re
from importlib import import_module
from itertools import product
from random import Random
from typing import Any, get_args

import pytest

import ludic.catalog
from ludic.base import BaseElement
from ludic.catalog import shared
from ludic.catalog.badges import Badge
from ludic.catalog.buttons import (
    Button,
    ButtonDanger,
    ButtonInfo,
    ButtonLink,
    ButtonPrimary,
    ButtonSecondary,
    ButtonSuccess,
    ButtonWarning,
)
from ludic.catalog.cards import Card
from ludic.catalog.charts import BarChart
from ludic.catalog.forms import (
    ChoiceField,
    Form,
    InputField,
    Option,
    SelectField,
    TextAreaField,
)
from ludic.catalog.headers import H1, H2, H3, H4
from ludic.catalog.items import Pairs
from ludic.catalog.layouts import Band, Box
from ludic.catalog.lists import Item
from ludic.catalog.loaders import Loading
from ludic.catalog.messages import (
    Message,
    MessageDanger,
    MessageInfo,
    MessageSuccess,
    MessageWarning,
    Title,
)
from ludic.catalog.navigation import (
    NavBar,
    NavHeader,
    Navigation,
    NavItem,
    NavSection,
    TableOfContents,
)
from ludic.catalog.pages import Body, ColorSchemeToggle, Head, HtmlPage
from ludic.catalog.quotes import Quote
from ludic.catalog.stats import Stat
from ludic.catalog.tables import Table, TableHead, TableRow
from ludic.catalog.tabs import Tab, Tabs
from ludic.catalog.typography import Code, CodeBlock, Link, Paragraph
from ludic.components import COMPONENT_REGISTRY
from ludic.html import (
    a,
    b,
    blockquote,
    button,
    caption,
    code,
    dd,
    details,
    div,
    dl,
    dt,
    fieldset,
    figcaption,
    figure,
    footer,
    form,
    h1,
    h3,
    header,
    input,
    kbd,
    label,
    legend,
    li,
    mark,
    nav,
    option,
    p,
    pre,
    select,
    small,
    span,
    summary,
    table,
    tbody,
    td,
    textarea,
    th,
    thead,
    tr,
    ul,
)
from ludic.styles.collect import collect_styles, format_styles, from_components
from ludic.styles.selectors import get_selector_of_class as weak
from ludic.styles.themes import Colors, DarkTheme, Headers, LightTheme, Theme
from ludic.styles.types import Color
from ludic.types import AnyChildren

from .cascade import STATES, Node, Page, blend, parse_css, parse_html

for module in pkgutil.iter_modules(ludic.catalog.__path__):
    import_module(f"ludic.catalog.{module.name}")

INLINE = {"b", "code", "span"}
THEMES = [LightTheme(), DarkTheme()]
HOVER = "linear-gradient(rgb(0 0 0 / 10%), rgb(0 0 0 / 10%))"


KINDS: tuple[shared.Kind, ...] = get_args(shared.Kind.__value__)


def luminance(rgb: tuple[float, ...]) -> float:
    channels = [value / 255 for value in rgb]
    red, green, blue = (
        value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        for value in channels
    )
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(text: tuple[float, ...], background: tuple[float, ...]) -> float:
    darker, lighter = sorted((luminance(text), luminance(background)))
    return (lighter + 0.05) / (darker + 0.05)


def catalog_components() -> list[type[BaseElement]]:
    return [
        component
        for registered in COMPONENT_REGISTRY.values()
        for component in registered
        if component.__module__.startswith("ludic.catalog.")
    ]


def catalog_styles(theme: Theme) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    styles: Any = from_components(*catalog_components(), theme=theme)
    for key, rule in styles.items():
        for selector in (key,) if isinstance(key, str) else key:
            result.setdefault(selector, {}).update(rule)
    return result


def get_content() -> list[AnyChildren]:
    """Get the components of the catalog with a text."""
    source = "@cache\ndef hello(name: str = 'x') -> int:\n    return 1  # text"
    title = ("Title ", b("bold"), " ", Link("link", to="#"), " ", Code("code"))
    messages = (Message, MessageSuccess, MessageInfo, MessageWarning, MessageDanger)
    buttons = (ButtonPrimary, ButtonSecondary, ButtonSuccess, ButtonInfo)
    return [
        Paragraph("Text ", b("bold"), " ", Link("link", to="#"), " ", Code("code")),
        *(create("Title", anchor=True) for create in (H1, H2, H3, H4)),
        Quote("Text ", Link("link", to="#"), Code("code"), source_url="/"),
        *(create(Title(*title), *title) for create in messages),
        Card(MessageWarning(Title(*title), *title), kind="danger"),
        *(create("Button") for create in (Button, *buttons)),
        *(create("Button") for create in (ButtonWarning, ButtonDanger)),
        ButtonLink("Button", to="#"),
        div(
            Badge(*title[:-1]),
            *(Badge(*title[:-1], kind=kind) for kind in KINDS),
        ),
        CodeBlock(source),
        CodeBlock(source, language="python", label="hello.py", copy_button=True),
        Card(h3("Title"), Paragraph(*title)),
        Item("Text ", Link("link", to="#")),
        dl(dt("Text ", Link("link", to="#")), dd("Text ", Link("link", to="#"))),
        table(caption("Text ", Link("link", to="#"))),
        figure(figcaption("Text ", Link("link", to="#"))),
        label("Text ", Link("link", to="#")),
        Table(TableHead("Text"), TableRow(t"Text {Link('link', to='#')}")),
        Card(h3("Title"), "Text", to="#"),
        Stat("12", label="Text", note=t"Text {Link('link', to='#')}"),
        *(Stat("12", label="Text", note="Text", kind=kind) for kind in KINDS),
        *(Stat("12", label="Text", kind=kind) for kind in KINDS),
        Table(TableHead("Name", Link("link", to="#")), TableRow("Text", "Text")),
        Tabs(Tab("Text", label="One"), Tab("Text", label="Two")),
        Pairs(items=[("name", "Text")]),
        Navigation(
            NavSection(NavHeader("Title"), NavItem("Item", to="#")),
            NavItem("Item", to="#"),
            NavItem("Active", to="#", active=True),
        ),
        NavBar(Link("link", to="#"), ColorSchemeToggle()),
        NavBar(
            Link("link", to="#"),
            Navigation(NavItem("Item", to="#"), NavItem("Active", to="#", active=True)),
            *(input(value="Text"), Button("Button"), ColorSchemeToggle()),
            invert=True,
        ),
        TableOfContents(H2("Title", id="title"), label="Title"),
        Form(
            InputField(label="Label", value="Text", placeholder="Placeholder"),
            InputField(label="Label", error="Text", placeholder="Placeholder"),
            TextAreaField("Text", label="Label", placeholder="Placeholder"),
            SelectField(Option("Text", value="1"), label="Label"),
            ChoiceField(label="Label", name="x", choices=[("1", "Text")]),
            Button("Button"),
        ),
        Loading(),
        BarChart({"a": {"x": 1, "y": 2}}),
        BarChart(dict.fromkeys(KINDS, 1), kinds={x: x for x in KINDS}),
    ]


def get_plain_content() -> list[AnyChildren]:
    """Get elements without a class, which a page makes look like the catalog."""
    link = a("link", href="#")
    text = ("Text ", b("bold"), " ", link, " ", code("code"), kbd("K"), mark("mark"))
    return [
        h1("Title ", span("5"), small("small"), code("code")),
        p(*text),
        blockquote("Text ", link, code("code"), p(*text)),
        pre("text ", code("code")),
        table(
            thead(tr(th("Text ", link, code("code"), mark("mark")))),
            tbody(tr(td(*text, button("Button"), input(value="Text")))),
        ),
        form(
            label("Label ", input(value="Text", placeholder="Placeholder")),
            input(value="Text", placeholder="Placeholder", aria_invalid="true"),
            p("Error ", b("bold")),
            textarea("Text", placeholder="Placeholder"),
            select(option("Text")),
            fieldset(legend("Text"), label(input(type="checkbox"), "Text")),
            input(type="submit", value="Button"),
            button("Button ", b("bold")),
        ),
        details(summary("Text"), p(*text)),
        nav(ul(li(link))),
        header(a("Name", href="#"), nav(link)),
    ]


def get_strips() -> list[AnyChildren]:
    """Get messages without a title, which look different in a compact page."""
    kinds: tuple[Any, ...] = (None, *shared.KINDS)
    return [Message("Text ", Link("link", to="#"), kind=kind) for kind in kinds]


def get_page(theme: Theme, state: str, css: str = "") -> Page:
    boxes = [["transparent"], [], ["invert"]]
    content = [*get_content(), *get_plain_content()]
    page = HtmlPage(
        Head(load_styles=False),
        Body(
            *content,
            *(Box(*content, classes=classes) for classes in boxes),
            Box(Box(*content), classes=["invert"]),
            Band(*get_plain_content()),
            Band(*get_plain_content(), classes=["invert"]),
            div(*get_strips(), classes=["compact"]),
            footer(p("Text"), a("link", href="#")),
        ),
    )
    styles = from_components(*catalog_components(), theme=theme)
    rules = parse_css(css or format_styles(styles))
    return Page(parse_html(theme.use(page).to_html()), rules, state)


@pytest.mark.parametrize("state", ["", "hover", "focus"])
@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: theme.name)
def test_catalog_contrast(theme: Theme, state: str) -> None:
    page = get_page(theme, state)
    failures = {}
    count = 0
    for node in page.root.walk():
        if node.text and node.tag not in ("root", "title", "script"):
            count += 1
            ratio = contrast(page.text(node), page.background(node))
            if ratio < 4.5:
                failures[repr(node)] = round(ratio, 2)

    assert count > 700
    assert failures == {}


ROLES = ("primary", "secondary", "success", "info", "warning", "danger")
PAPER = {"background": "#f5ecd9", "surface": "#ebe0c8", "text": "#12392b"}
NIGHT = {"background": "#0b1020", "surface": "#1b2340", "text": "#dbe4ff"}


def get_areas(theme: Theme) -> tuple[Color, Color, Color]:
    colors = theme.colors
    return colors.background, colors.card, colors.surface


@pytest.mark.parametrize(
    "theme",
    [
        *THEMES,
        LightTheme(name="line", colors=Colors(line="#e8d5a0")),
        LightTheme(name="night", colors=Colors(background="#101820")),
        DarkTheme(name="paper", colors=Colors(background="#f5ecd9")),
    ],
    ids=lambda theme: theme.name,
)
def test_the_border_of_a_field_can_be_seen(theme: Theme) -> None:
    """Nothing else shows where the field is, see 1.4.11 of WCAG."""
    border = shared.get_field(theme)["border"]
    line = Color(str(border).split()[-1])
    for area in get_areas(theme):
        assert contrast(line.rgb, area.rgb) >= 3


@pytest.mark.parametrize("name", ["line", "background", "card"])
def test_a_color_that_is_not_a_hex_code_has_no_shade_for_fields(name: Any) -> None:
    colors: Any = {name: Color("rebeccapurple")}
    border = shared.get_field(LightTheme(colors=Colors(**colors)))["border"]
    line = "rebeccapurple" if name == "line" else "#d9d9d9"
    assert border == f"0.1rem solid {line}"


@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: theme.name)
def test_placeholders_do_not_have_the_colors_of_browsers(theme: Theme) -> None:
    """Safari has a pale gray, and Firefox an opacity of 54 % for any color."""
    page = get_page(theme, "")
    found = [page.styles[x] for x in page.root.walk() if x.tag == "::placeholder"]
    assert len(found) > 20
    assert {style["opacity"] for style in found} == {"1"}
    # The gray is not readable on the color of a field with an error
    is_error = [
        bool(x.parent and x.parent.attrs.get("aria-invalid"))
        for x in page.root.walk()
        if x.tag == "::placeholder"
    ]
    assert {*is_error} == {True, False}
    is_gray = theme.color_scheme == "light"
    for style, error in zip(found, is_error, strict=True):
        assert (style["color"] == "#757575") == (is_gray and not error)


def test_only_a_textarea_can_be_resized() -> None:
    """Safari takes the property also for a date."""
    css = format_styles(from_components(*catalog_components(), theme=LightTheme()))
    root = parse_html(HtmlPage(*get_content(), *get_plain_content()).to_html())
    rules = [x for x in parse_css(css, has_all=True) if "resize" in x[1]]
    styles = Page(root, rules).styles
    found = {node.tag for node, style in styles.items() if "resize" in style}
    assert found == {"textarea"}


def test_only_a_select_with_one_line_has_an_arrow() -> None:
    css = format_styles(from_components(*catalog_components(), theme=LightTheme()))
    names = ("appearance", "height")
    rules = [x for x in parse_css(css, has_all=True) if {*names} & {*x[1]}]
    kinds: list[Any] = [{}, {"size": 1}, {"size": 3}, {"multiple": True}]
    fields = [
        *(select(option("Text"), **kind) for kind in kinds),
        *(SelectField(Option("Text"), **kind) for kind in kinds),
    ]
    page = Page(parse_html(HtmlPage(*fields).to_html()), rules)
    styles = [page.styles[node] for node in page.root.walk() if node.tag == "select"]
    found = [[name in style for name in names] for style in styles]
    assert found == [[True] * 2, [True] * 2, [False] * 2, [False] * 2] * 2
    # Browsers remove gradients there, so they have to draw the arrow
    rule = css.partition("@media (forced-colors: active)")[2][:200]
    assert "appearance: auto" in rule


def test_a_disabled_field_looks_like_a_disabled_button() -> None:
    css = format_styles(from_components(*catalog_components(), theme=LightTheme()))
    rules = [x for x in parse_css(css, has_all=True) if "filter" in x[1]]
    states: list[Any] = [{"disabled": True}, {}, {"readonly": True}]
    for attrs, expected in zip(states, ("opacity(50%)", None, None), strict=True):
        plain: list[Any] = [input(**attrs), textarea("Text", **attrs)]
        fields: list[Any] = [InputField(**attrs), TextAreaField("Text", **attrs)]
        if "readonly" not in attrs:
            plain.append(select(option("Text"), **attrs))
            fields.append(SelectField(Option("Text"), **attrs))
        page = Page(parse_html(HtmlPage(*plain, *fields).to_html()), rules)
        names = ("input", "select", "textarea")
        found = [page.styles[x] for x in page.root.walk() if x.tag in names]
        assert len(found) == len(plain) + len(fields)
        assert {style.get("filter") for style in found} == {expected}


@pytest.mark.parametrize(("weight", "expected"), [(None, "bold"), (500, "500")])
def test_a_number_is_as_bold_as_a_heading(weight: Any, expected: str) -> None:
    theme = LightTheme(headers=Headers(weight=weight))
    rule = catalog_styles(theme)[weak(".stat > .stat-value")]
    assert str(rule["font-weight"]) == expected


def test_a_theme_can_change_the_border_of_fields() -> None:
    styles: Any = {"body": {"--ludic-field-line": "#123456"}}
    html = LightTheme(styles=styles).use(HtmlPage(p("Text"))).to_html()
    assert html.rpartition("--ludic-field-line: ")[2].startswith("#123456;")


def test_any_color_makes_a_readable_theme() -> None:
    """One color is enough for a whole range, on the backgrounds of any theme."""
    css = collect_styles(catalog_components(), LightTheme()).rules.css
    page = get_page(LightTheme(), "", css)
    names = ("color", "background-color", "background-image", "opacity")
    examples: dict[Any, Node] = {}
    for node in page.root.walk():
        # Code has colors of its own
        if node.text and not re.search("root|title$|script|code-block", repr(node)):
            style: list[Any] = [node.tag == "::placeholder"]
            parent = node
            while parent.parent:
                style += [page.styles[parent].get(name) for name in names]
                parent = parent.parent
            examples.setdefault(tuple(style), node)
    assert len(examples) > 100

    random = Random(17)  # noqa: S311
    failures: dict[str, Any] = {}
    for cls, own in (
        (LightTheme, {}),
        (LightTheme, None),
        (DarkTheme, {}),
        (DarkTheme, None),
        (LightTheme, PAPER),
        (DarkTheme, NIGHT),
    ):
        for _ in range(1000 // len(ROLES) + 1):
            colors = {name: f"#{random.randrange(1 << 24):06x}" for name in ROLES}
            if own is None:  # The surface and the text follow the background
                level = random.choice((0, 215))
                shade = (level + random.randrange(40) for _ in range(3))
                colors["background"] = "#{:02x}{:02x}{:02x}".format(*shade)
            theme: Theme = cls(colors=Colors(**own or {}, **colors))
            page.values = collect_styles(catalog_components(), theme).variables
            line = Color(page.values["field-line"])
            for area in get_areas(theme):
                assert contrast(line.rgb, area.rgb) >= 3, (own, theme.name, colors)
            for node in examples.values():
                ratio = contrast(page.text(node), page.background(node))
                if ratio < failures.get(repr(node), [4.5])[0]:
                    failures[repr(node)] = ratio, own, theme.name, colors
    assert failures == {}


def get_text(node: Node, without: Node) -> list[Node]:
    """Get the parts of the text of a block, without the given element and links."""
    result = [node] if node.text else []
    for child in node.children:
        if child is not without and child.tag in INLINE:
            result += get_text(child, without)
    return result


@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: theme.name)
def test_links_in_a_text_can_be_told_from_it(theme: Theme) -> None:
    """Color alone is not enough below 3:1, see the technique G183 of WCAG."""
    page, hover, focus = (get_page(theme, state) for state in ("", "hover", "focus"))
    failures = {}
    count = 0
    for node, hovered, focused in zip(
        page.root.walk(), hover.root.walk(), focus.root.walk(), strict=True
    ):
        block = node.parent
        while block and block.tag in INLINE:
            block = block.parent
        if node.tag != "a" or not block or not (texts := get_text(block, node)):
            continue
        count += 1
        color = page.text(node)
        ratio = min(contrast(color, page.text(text)) for text in texts)
        if ratio < 3 and not page.underline(node):
            failures[repr(node)] = round(ratio, 2)
        assert page.underline(node) == "1px"
        assert hover.underline(hovered) == focus.underline(focused) == "2px"

    assert failures == {}
    assert count > 80


def test_links_in_menus_are_not_underlined() -> None:
    link = Link("link", to="#")
    menu = ul(li(link))
    page = HtmlPage(
        Head(load_styles=False),
        Body(
            Navigation(NavItem("Item", to="#")),
            NavBar(link, menu),
            TableOfContents(H2("Title", id="title")),
            H2("Title", anchor=True),
            Card(Paragraph("Text"), to="#"),
            Paragraph("Text ", ButtonLink("Button", to="#")),
            nav(menu),
            header(menu),
            footer(Paragraph(link)),
            div(menu, role="navigation"),
            div(link),
            Paragraph(a("Not a link, only a target", id="target")),
        ),
    )
    css = format_styles(from_components(*catalog_components(), theme=LightTheme()))
    root = parse_html(page.to_html())
    links = [node for node in root.walk() if node.tag == "a"]
    assert len(links) == 13
    for link_node in links:
        assert not Page(root, parse_css(css)).underline(link_node), link_node


def test_a_class_can_turn_the_underline_off() -> None:
    page = HtmlPage(
        Head(load_styles=False),
        Body(
            Paragraph(a("link", href="#", class_="plain")),
            ul(li(a("link", href="#"))),
            Quote("Text", source_url="/"),
        ),
    )
    css = format_styles(from_components(*catalog_components(), theme=LightTheme()))
    root = parse_html(page.to_html())
    links = [node for node in root.walk() if node.tag == "a"]
    assert [Page(root, parse_css(css)).underline(link) for link in links] == ["1px"] * 3

    # In any order, also before the styles of Ludic
    for rule, expected in (
        (".plain { text-decoration: none; }", ["", "1px", "1px"]),
        ("body a { text-decoration: none; }", ["", "", ""]),
    ):
        result = Page(root, parse_css(f"{rule}\n{css}"))
        assert [result.underline(link) for link in links] == expected


@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: theme.name)
def test_highlighted_code_contrast(theme: Theme) -> None:
    assert not isinstance(theme.code.style, str)
    failures = {}
    for token, token_style in theme.code.style:
        text = Color(f"#{token_style['color'] or theme.code.color.lstrip('#')}")
        background = Color(token_style["bgcolor"] or theme.code.background_color)
        if (ratio := contrast(text.rgb, background.rgb)) < 4.5:
            failures[str(token)] = round(ratio, 2)
    assert failures == {}


@pytest.mark.parametrize("theme", [LightTheme(), DarkTheme()], ids=["light", "dark"])
def test_a_secondary_button_of_a_design_is_a_tint(theme: Theme) -> None:
    filled = catalog_styles(theme)[weak(".btn.secondary")]
    assert filled["background-color"] == theme.colors.secondary
    theme = type(theme)(look="newspaper")
    rules = catalog_styles(theme)
    quiet, active = (
        rules[weak(f".btn.secondary{x}")] for x in ("", ":is(:hover, :focus)")
    )
    # Not a second primary one, and not a line as the plain one has it
    assert (quiet["color"], quiet["border-color"]) == ("inherit", "transparent")
    # The line shows the state, because a stronger tint is hard to read when dark
    assert active == {"border-color": "currentcolor", "background-image": "none"}
    # An area of a look can say its own one
    mixed = r"color-mix\(in srgb, currentcolor (\d+)%, transparent\)"
    tint = rf"var\(--look-shade, {mixed}\)"
    share = re.fullmatch(tint, str(quiet["background-color"]))
    assert share is not None
    colors = theme.colors
    for text, area in (
        *((colors.text, x) for x in get_areas(theme)),
        (colors.background, colors.text),  # In an inverted box
    ):
        button = blend(text.rgb, area.rgb, int(share[1]) / 100)
        assert contrast(text.rgb, button) >= 4.5


def test_all_colors_of_the_catalog_are_checked() -> None:
    """A component with a new color must be added to ``get_content``."""
    css = format_styles(from_components(*catalog_components(), theme=DarkTheme()))
    selectors = {selector for selector, style in parse_css(css) if "color" in style}
    used = set[str]().union(*(get_page(DarkTheme(), s).used for s in ("", *STATES)))
    assert selectors - used == set()


@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: theme.name)
def test_button_contrast_on_hover(theme: Theme) -> None:
    styles = catalog_styles(theme)
    for state in (weak(".btn:hover"), weak(".btn:focus")):
        assert styles[state]["background-image"] == HOVER
        assert "filter" not in styles[state]

    buttons = {
        name: rule
        for name, rule in styles.items()
        if re.search(r"\.btn\b", name) and ":not(.btn" not in name
        if "color" in rule and "background-color" in rule and "nav" not in name
    }
    assert len(buttons) == 8

    for name, rule in buttons.items():
        background = tuple(value * 0.9 for value in Color(rule["background-color"]).rgb)
        assert contrast(Color(rule["color"]).rgb, background) >= 4.5, name


def test_readable_text_has_enough_contrast_on_any_color() -> None:
    for red, green, blue in product(range(0, 256, 5), repeat=3):
        color = Color(f"#{red:02x}{green:02x}{blue:02x}")
        text = color.readable()
        assert text in ("#000", "#fff")
        assert contrast(text.rgb, color.rgb) >= 4.5, color


def test_readable_prefers_white() -> None:
    # Both pass on this red, white by 4.55:1 and black by 4.62:1.
    assert Color("#e32929").readable() == "#fff"


@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: theme.name)
def test_focused_field_is_visible(theme: Theme) -> None:
    styles = catalog_styles(theme)
    rule = styles[f".form-field {shared._FIELDS}:where(:focus-visible, input:focus)"]
    color = Color(rule["border-color"])
    assert rule["outline"] == f"{theme.borders.thin} solid {color}"
    # The field and the page are white, a box is light
    for background in (theme.colors.white, theme.colors.light):
        assert contrast(color.rgb, background.rgb) >= 3


@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: theme.name)
def test_only_an_inverted_box_changes_the_color_of_links(theme: Theme) -> None:
    link = a("link", href="#")
    boxes = (Card(link), MessageInfo(link), Box(link))
    page = HtmlPage(
        Head(load_styles=False),
        Body(link, *boxes, Band(link, *boxes), Box(link, *boxes, invert=True)),
    )
    css = format_styles(from_components(*catalog_components(), theme=theme))
    root = parse_html(theme.use(page).to_html())
    found = Page(root, parse_css(css))
    colors = [found.text(node) for node in root.walk() if node.tag == "a"]
    assert len(colors) == 12
    # A message in it has its colors, but a card and a box keep their own
    assert colors[8] == colors[10] != colors[0]
    assert {*colors[:8], colors[9], colors[11]} == {colors[0]}
