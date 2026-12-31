"""A theme is a short list of values, which are written as in CSS."""

import copy
import pickle
import re
import warnings
from collections.abc import Callable
from dataclasses import dataclass, field, fields, replace
from typing import Any, get_args

import pytest

from ludic.attrs import NoAttrs
from ludic.catalog import shared
from ludic.catalog.pages import Body, Head, HtmlPage
from ludic.checks import AccessibilityWarning, check_attributes
from ludic.components import COMPONENT_REGISTRY, Component
from ludic.html import style
from ludic.styles import format_styles, from_loaded
from ludic.styles.themes import (
    Borders,
    Buttons,
    CodeBlock,
    Colors,
    DarkTheme,
    Fonts,
    Header,
    Headers,
    Layouts,
    LightTheme,
    Look,
    Rounding,
    Sidebar,
    Sizes,
    Switcher,
    Theme,
)
from ludic.styles.types import Color, ColorRange, Length, Size, SizeClamp
from ludic.styles.utils import get_contrast, is_dark
from ludic.types import AnyChildren


def get_css(theme: Theme) -> str:
    return format_styles(from_loaded(theme=theme))


def test_values_are_texts_as_in_css() -> None:
    theme = LightTheme(
        measure="62ch",
        colors=Colors(text="#12392b"),
        fonts=Fonts(size="1.125rem"),
        headers=Headers(h1="clamp(2.2rem, 1rem + 1.6vw, 3.5rem)"),
        rounding=Rounding(normal="0"),
        layouts=Layouts(switcher=Switcher(threshold="30rem")),
        code=CodeBlock(font_size="90%", color="#123"),
        buttons=Buttons(color="#fff", background_color="#12392b"),
    )
    variables = get_css(theme).partition("\n")[0]
    for text in (
        "measure: 62ch;",
        "colors-text: #12392b;",
        "fonts-size: 1.125rem;",
        "headers-h1-size: clamp(2.2rem, 1rem + 1.6vw, 3.5rem);",
        "rounding-normal: 0;",
        "layouts-switcher-threshold: 30rem;",
        "code-font-size: 90%;",
        "code-color: #123;",
        "buttons-background-color: #12392b;",
    ):
        assert f"--ludic-{text}" in variables
    assert theme.colors.text.darken(1) == Color("#12392b").darken(1)
    assert theme.headers.h1.size == "clamp(2.2rem, 1rem + 1.6vw, 3.5rem)"


@pytest.mark.parametrize(
    ("get_value", "expected"),
    [
        (lambda: Length("0.375rem") * 2, "0.75rem"),
        (lambda: Length("1.125rem") + 1, "2.125rem"),
        (lambda: Length("10px") - 4, "6px"),
        (lambda: Length("0") * 5, "0"),
        (lambda: Length(" 50% ") * 0.5, "25%"),
        (lambda: Length("min(1rem, 2vw)") * 2, "calc(min(1rem, 2vw) * 2)"),
        (lambda: Length("min(1rem, 2vw)") - 1, "calc(min(1rem, 2vw) + -1rem)"),
        (lambda: (Sizes(m="2rem") * 0.85).m, "1.7rem"),
        (lambda: (Sizes() * 0.5).xl, "clamp(0.7rem, 0.7rem + 0.2vw, 0.84rem)"),
        (lambda: (Rounding() * 0).more, "0rem"),
        (lambda: SizeClamp(10, 5, 90, "px") * 2, "clamp(20px, 20px + 10vw, 180px)"),
        (lambda: (Borders() * 2).thin, "0.2rem"),
    ],
)
def test_computing_with_sizes(get_value: Callable[[], str], expected: str) -> None:
    assert get_value() == expected


@pytest.mark.parametrize(
    ("create", "message"),
    [
        (
            lambda: Colors(primary="purple"),
            "Colors(primary='purple'): This is not a color. "
            'Write it as "#5b21b6" or "#fff".',
        ),
        (lambda: Colors(text="#12"), "Colors(text='#12'): This is not a color."),
        (lambda: Buttons(color="red"), "Buttons(color='red'): This is not a color."),
        (
            lambda: Fonts(size="1.125"),
            "Fonts(size='1.125'): It has no unit. Write for example \"1.125rem\".",
        ),
        (lambda: Rounding(normal=4), "It has no unit. Write for example \"4rem\"."),  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
        (
            lambda: LightTheme(measure="62ch; color: red"),
            'This is not a size. Write it as in CSS, such as "1rem".',
        ),
        (lambda: Headers(h1=""), "Header(size=''): This is not a size."),
    ],
)  # fmt: skip
def test_mistakes(create: Callable[[], Any], message: str) -> None:
    with pytest.raises(ValueError, match=re.escape(message)):
        create()


@pytest.mark.parametrize(
    ("create", "message"),
    [
        (
            lambda: LightTheme(colors={"primary": "#5b21b6"}),  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
            "LightTheme got colors={'primary': '#5b21b6'}. Write colors=Colors(...).",
        ),
        (
            lambda: DarkTheme(sizes=Sizes),  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
            "Write sizes=Sizes(...).",
        ),
        (
            lambda: LightTheme(styles="h1 { color: red }"),  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
            "LightTheme got styles='h1 { color: red }'. Write a dictionary",
        ),
        (
            lambda: Head(theme=LightTheme).to_html(),  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
            "such as theme=LightTheme().",
        ),
        (
            lambda: HtmlPage(Head(dark_theme=DarkTheme)).to_html(),  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
            "such as dark_theme=DarkTheme().",
        ),
        (
            lambda: HtmlPage("Hi", theme="dark").to_html(),  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
            "Head got theme='dark'. It needs an object of a theme",
        ),
    ],
)  # fmt: skip
def test_values_of_another_type(create: Callable[[], Any], message: str) -> None:
    with pytest.raises(TypeError, match=re.escape(message)):
        create()


def test_error_has_the_color_and_not_its_variable() -> None:
    theme = LightTheme(colors=Colors(primary=Color("rebeccapurple")))
    with pytest.raises(ValueError, match="Invalid hex color: rebeccapurple"):
        get_css(theme)


def test_one_color_is_a_whole_range() -> None:
    colors = LightTheme(colors=Colors(primary="#fde047")).colors
    primary = colors.primary
    assert isinstance(primary, ColorRange)
    assert primary == "#fde047"
    for background in (colors.background, colors.surface):
        assert get_contrast(primary.text, background) >= 4.5
        assert get_contrast(primary.darken(1), background) >= 4.5
    assert get_contrast(primary.lighten(1), colors.text) >= 4.5

    # The same color in a dark theme can be read as it is
    primary = DarkTheme(colors=Colors(primary="#fde047")).colors.primary
    assert primary.text == "#fde047"
    assert get_contrast(primary.lighten(1), "#fff") >= 4.5

    # What somebody wrote as an object stays, only links can be read
    links = LightTheme(colors=Colors(primary="#fde047")).colors.primary.text
    for color in (Color("#fde047"), ColorRange(["#111", "#fde047", "#fff"])):
        primary = LightTheme(colors=Colors(primary=color)).colors.primary
        assert (primary, primary.text) == ("#fde047", links)
        assert primary.darken(1) == color.darken(1)
        assert primary.lighten(1) == color.lighten(1)
        assert color.text == "#fde047"
        # The same object in another theme can be read as it is
        for theme in (
            DarkTheme(colors=Colors(primary=color)),
            DarkTheme(colors=Colors(primary=primary)),
            LightTheme(look="1.6", colors=Colors(primary=color)),
        ):
            assert theme.colors.primary.text == "#fde047"
    # A shade for links that somebody chose stays too
    color = ColorRange(["#111", "#222", "#333"], text="#ddd")
    assert LightTheme(colors=Colors(primary=color)).colors.primary.text == "#ddd"


def test_text_on_a_color_is_one_of_the_theme() -> None:
    ink, paper = "#12392b", "#dfe7d9"
    colors = LightTheme(
        colors=Colors(ink, text=ink, background=paper, mark="#fde047")
    ).colors
    assert colors.primary.readable() == paper
    assert colors.mark.readable() == ink
    # Neither of them can be read there
    colors = LightTheme(colors=Colors("#808080", text="#555", background="#ccc")).colors
    assert colors.primary.readable() == "#000"


@pytest.mark.parametrize(
    "create",
    [
        lambda **values: DarkTheme(**values),
        lambda **values: replace(DarkTheme(), **values),
    ],
)
def test_what_is_not_given_comes_from_the_theme(create: Any) -> None:
    dark = DarkTheme()
    theme = create(colors=Colors(primary="#5b21b6"), code=CodeBlock(line_numbers=False))
    assert theme.colors.primary == "#5b21b6"
    for item in fields(Colors):
        if item.name != "primary":
            assert getattr(theme.colors, item.name) == getattr(dark.colors, item.name)
    assert theme.code.background_color == dark.code.background_color
    assert theme.code.style is dark.code.style
    assert theme.code.line_numbers is False
    # One value does not change others
    colors = LightTheme(colors=Colors(text="#000")).colors
    assert colors.primary.text == LightTheme().colors.primary.text
    assert LightTheme(colors=Colors(text="#000")).buttons == Buttons()


@dataclass
class Brand(DarkTheme):
    name: str = "brand"
    accent: str = "1px"
    colors: Colors = field(default_factory=lambda: Colors(primary="#5b21b6"))
    layouts: Layouts = field(
        default_factory=lambda: Layouts(sidebar=Sidebar(side_width="18rem"))
    )
    headers: Headers = field(
        default_factory=lambda: Headers(h1=Header(anchor=True), weight=600)
    )


def test_themes_of_applications() -> None:
    theme = Brand(colors=Colors(danger="#c00"))
    assert theme.colors.primary == "#5b21b6"
    assert theme.colors.danger == "#c00"
    assert theme.colors.background == DarkTheme().colors.background
    assert theme.layouts.sidebar.side_width == "18rem"
    assert theme.layouts.sidebar.content_min_width == "60%"
    # The size of a heading comes from the theme too
    assert theme.headers.h1 == Header(SizeClamp(1.8, 0.9, 2.75), anchor=True)
    assert theme.headers.weight == 600
    nested = Layouts(sidebar=Sidebar(content_min_width="70%"))
    assert Brand(layouts=nested).layouts.sidebar.side_width == "18rem"

    @dataclass
    class Child(Brand):
        colors: Colors = field(default_factory=lambda: Colors(success="#0a0"))

    child = Child()
    assert (child.colors.primary, child.colors.success) == ("#5b21b6", "#0a0")


@dataclass
class OwnColors(Colors):
    brand: Color = field(default_factory=lambda: Color("#123456"))
    primary: Color = field(default_factory=lambda: Color("#654321"))


@dataclass(slots=True)
class SlotsTheme(LightTheme):
    colors: Colors = field(default_factory=lambda: Colors(primary="#5b21b6"))
    own: str = "1rem"


class PropertyTheme(LightTheme):
    @property
    def styles(self) -> Any:  # type: ignore[override]  # ty: ignore[incompatible-property-override]
        return {".own": {"color": self.colors.text}}


def test_unusual_themes() -> None:
    @dataclass
    class OwnTheme(LightTheme):
        colors: Colors = field(default_factory=OwnColors)

    colors: Any = OwnTheme().colors
    assert (colors.brand, colors.primary) == ("#123456", "#654321")
    assert colors.background == "#fff"

    theme = SlotsTheme()
    assert theme.colors.primary == "#5b21b6"
    assert theme.measure == "70ch"
    assert "--ludic-own: 1rem;" in get_css(theme)

    assert ".own { color: var(--ludic-colors-text); }" in get_css(PropertyTheme())


def test_old_and_new_names_are_the_same_value() -> None:
    old = LightTheme(
        colors=Colors(dark=Color("#111"), white=Color("#eee"), light=Color("#ddd"))
    ).colors
    assert (old.text, old.background, old.surface) == ("#111", "#eee", "#ddd")
    assert old.line == Color("#ddd").darken(1)
    new = LightTheme(
        colors=Colors(text="#111", background="#eee", surface="#ddd")
    ).colors
    assert (new.dark, new.white, new.light, new.black) == (
        *("#111", "#eee", "#ddd", "#111"),
    )
    assert Colors(text="#111").mark == Colors().warning.lighten(1)


@pytest.mark.parametrize(
    "duplicate",
    [
        copy.copy,
        copy.deepcopy,
        lambda value: pickle.loads(pickle.dumps(value)),  # noqa: S301
        replace,
    ],
)
@pytest.mark.parametrize(
    "theme",
    [
        LightTheme(),
        DarkTheme(),
        LightTheme(
            colors=Colors("#5b21b6", text="#111", line="#222"),
            headers=Headers(h1="3rem", weight=400),
            sizes=Sizes() * 0.8,
            styles={"h1": {"color": "red"}},
        ),
    ],
    ids=["light", "dark", "own"],
)
def test_copies(theme: Theme, duplicate: Callable[[Any], Any]) -> None:
    assert get_css(duplicate(theme)) == get_css(theme)


def test_replacing_an_old_value_changes_the_new_name() -> None:
    colors = replace(LightTheme().colors, dark=Color("#111"), light=Color("#ccc"))
    assert (colors.text, colors.surface) == ("#111", "#ccc")
    assert colors.line == Color("#ccc").darken(1)
    colors = replace(Colors(line="#123"), light=Color("#ccc"))
    assert colors.line == "#123"


@pytest.mark.parametrize(
    ("background", "surface", "line"),
    [
        ("#fffcf7", "#f2efea", "#e5e3de"),
        ("#eef6ff", "#e1e9f2", "#d5dde5"),
        ("#eefbf0", "#e1eee3", "#d5e2d7"),
        ("#0b1020", "#171d2e", "#202738"),
    ],
)
def test_other_colors_follow_the_background(
    background: str, surface: str, line: str
) -> None:
    @dataclass
    class Own(LightTheme):
        name = "own"
        colors: Colors = field(default_factory=lambda: Colors(background=background))

    dark = DarkTheme(colors=Colors(background=background)).colors
    for theme in (
        LightTheme(colors=Colors(background=background)),
        Own(),
    ):
        colors = theme.colors
        assert (colors.surface, colors.line) == (surface, line)
        assert (dark.surface, dark.line) == (surface, line)
        for page in (colors, dark):
            for area in (page.background, page.surface):
                assert get_contrast(page.text, area) >= 4.5
                assert get_contrast(page.black, area) >= 4.5


@pytest.mark.parametrize(
    ("primary", "background", "surface", "line", "card"),
    [
        ("#8a4516", "#fffaf2", "#fbead4", "#efddc8", "#ffffff"),
        ("#8a5a00", "#fffdf6", "#f6eed8", "#ebe1c9", "#ffffff"),
        ("#1c5c46", "#f3f6f4", "#dfeae4", "#d1ded6", "#ffffff"),
        ("#1d4ed8", "#eef6ff", "#d9e9fe", "#ccdcf2", "#ffffff"),
        ("#1d4ed8", "#fffaf2", "#f3ebe0", "#e4dfdb", "#ffffff"),
        ("#60a5fa", "#0b1020", "#181e2f", "#202739", "#121728"),
        # A gray page keeps its gray
        ("#8a4516", "#ffffff", "#f2f2f2", "#e5e5e5", "#ffffff"),
        ("#8a4516", "#fafafa", "#ededed", "#e1e1e1", "#ffffff"),
    ],
)
def test_surface_and_line_have_a_little_of_the_brand(
    primary: str, background: str, surface: str, line: str, card: str
) -> None:
    @dataclass
    class Own(LightTheme):
        name = "own"
        colors: Colors = field(default_factory=lambda: Colors(background=background))

    given = Colors(primary=primary, background=background)
    for theme in (
        LightTheme(colors=given),
        DarkTheme(colors=given),
        # The color of a customer in the theme of the application
        Own(colors=Colors(primary=primary)),
    ):
        colors = theme.colors
        assert (colors.surface, colors.line, colors.card) == (surface, line, card)
        assert colors.line.is_computed
        for area in (colors.background, colors.surface, colors.card):
            for text in (colors.text, colors.primary.text):
                assert get_contrast(text, area) >= 4.5


def test_card_can_be_given() -> None:
    assert LightTheme().colors.card == LightTheme().colors.background
    assert DarkTheme().colors.card == DarkTheme().colors.background
    # An object changes only itself, as before
    white = Color("#fffcf7")
    assert LightTheme(colors=Colors(white=white)).colors.card == white
    theme = LightTheme(colors=Colors(background="#fffaf2", card="#fffdf9"))
    assert theme.colors.card == "#fffdf9"
    theme = LightTheme(colors=Colors(background="#fffaf2"))
    assert shared.get_field(theme)["background-color"] == "#ffffff"
    css = get_css(theme)
    assert "--ludic-colors-card: #ffffff;" in css
    assert "--ludic-buttons-background-color: #ffffff;" in css


def test_code_can_be_read_on_a_background_of_the_other_scheme() -> None:
    light, dark = Colors(background="#fffcf7"), Colors(background="#0b1020")
    codes = LightTheme().code, DarkTheme().code
    assert codes[0] != codes[1]
    for cls in (LightTheme, DarkTheme):
        assert (cls(colors=light).code, cls(colors=dark).code) == codes
    own = CodeBlock(background_color="#eee")
    assert LightTheme(colors=dark, code=own).code.background_color == "#eee"


def test_given_colors_do_not_follow() -> None:
    default = LightTheme().colors
    colors = LightTheme(colors=Colors(background="#fffcf7", surface="#eee")).colors
    assert (colors.surface, colors.text) == ("#eee", default.text)
    assert colors.line == Color("#eee").darken(1)
    # On a dark area, the line is lighter
    colors = DarkTheme(colors=Colors(surface="#171d2e")).colors
    assert (colors.line, colors.background) == ("#202738", DarkTheme().colors.white)
    # Objects are for exact values, as before
    colors = LightTheme(colors=Colors(white=Color("#fffcf7"))).colors
    assert (colors.surface, colors.line) == (default.surface, default.line)
    assert LightTheme(colors=Colors(white=Color("white"))).colors.surface == "#f2f2f2"
    colors = Colors(background="#0b1020", surface=Color("gray"), text="#111")
    assert LightTheme(colors=colors).colors.text == "#111"


def get_all(colors: Colors) -> list[str]:
    names = ("background", "text", "black", "card", "surface", "line")
    return [str(getattr(colors, name)) for name in names]


@pytest.mark.parametrize("base", [LightTheme, DarkTheme])
@pytest.mark.parametrize("background", ["#111111", "#0b1020", "#ffffff", "#fff8ec"])
def test_text_follows_the_background_however_it_is_written(
    base: type[Theme], background: str
) -> None:
    @dataclass
    class Own(base):  # type: ignore[valid-type, misc]  # ty: ignore[unsupported-base]
        name: str = "own"
        colors: Colors = field(
            default_factory=lambda: Colors(background=Color(background))
        )

    default = base().colors
    if get_contrast(default.text, background) >= 4.5:
        # An object changes only itself, as before, and so does ``replace``
        for given in (
            Colors(background=Color(background)),
            replace(default, background=background),
        ):
            colors = base(colors=given).colors
            assert colors.background == background
            assert (colors.text, colors.surface) == (default.text, default.surface)
        return

    expected = get_all(base(colors=Colors(background=background)).colors)
    followed = base(colors=Colors(background=background)).colors
    # ``replace`` gives the brand too, and the surface has a little of it
    branded = Colors(background=background, primary=str(default.primary))
    with_brand = get_all(base(colors=branded).colors)
    for theme, colors_of_theme in (
        (base(colors=Colors(background=Color(background))), expected),
        (base(colors=Colors(white=Color(background))), expected),
        (Own(), expected),
        (Own(colors=Colors(success="#2b7345")), expected),
        (base(colors=replace(default, background=background)), with_brand),
        (base(colors=replace(default, background=Color(background))), with_brand),
    ):
        assert get_all(theme.colors) == colors_of_theme
        assert theme.code == base(colors=Colors(background=background)).code

    # And back again, because nobody chose the text of the other one
    for white in (default.white, str(default.white)):
        back = base(colors=replace(followed, background=white)).colors
        for area in (back.background, back.surface):
            assert get_contrast(back.text, area) >= 4.5
        assert is_dark(back.surface) == is_dark(back.background) == is_dark(white)


def test_a_text_that_somebody_chose_stays() -> None:
    for given in (
        Colors(background=Color("#111111"), text="#222233"),
        Colors(background="#111111", text=Color("#222233")),
        replace(Colors(dark="#222233"), background="#111111"),
    ):
        assert LightTheme(colors=given).colors.text == "#222233"
    # A look of a finished application has its old colors, also if nobody can read them
    given = Colors(white=Color("#111111"))
    assert LightTheme(look="1.6", colors=given).colors.text == "#414549"
    # Without a hex code, nobody knows if it can be read
    given = Colors(background=Color("black"))
    assert LightTheme(colors=given).colors.text == LightTheme().colors.text


def test_text_that_nobody_can_read_is_reported() -> None:
    def get_messages(*themes: Theme) -> list[str]:
        check_attributes()
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                for theme in themes:
                    get_css(theme)
        finally:
            check_attributes(False)
        assert all(x.category is AccessibilityWarning for x in caught)
        return [str(x.message) for x in caught]

    colors = Colors(background="#111111", text="#222233")
    assert get_messages(LightTheme(name="shop", colors=colors)) == [
        "LightTheme(name='shop') has the text '#222233' on the background '#111111', "
        "with a contrast of 1.2. People need at least 4.5. Leave the text out of "
        "Colors(...), or write a light one."
    ]
    # Nobody chose these, or they are not so bad, or nobody knows
    looks: Any = get_args(Look.__value__)
    assert not get_messages(
        *(LightTheme(colors=Colors(background=x)) for x in ("#111", "#777777")),
        LightTheme(colors=Colors(background=Color("#777777"))),
        LightTheme(colors=Colors(text="#777777")),
        *(
            LightTheme(look=look, colors=Colors(background=Color(x)))
            for look in looks
            for x in ("#111111", "#777777")
        ),
    )


def test_none_is_a_color_that_is_not_given() -> None:
    given = Colors(primary=None, background=None, text=None, dark="#123")
    assert given == Colors(dark="#123") and vars(given) == vars(Colors(dark="#123"))
    colors = LightTheme(colors=given).colors
    assert (colors.primary, colors.text) == (LightTheme().colors.primary, "#123")
    # It has a meaning there: the button has the colors of the page
    assert Buttons(color=None).color is None


def test_groups_are_not_shared() -> None:
    first, second = LightTheme(), LightTheme()
    first.colors.primary = Color("#000")
    first.headers.h1.anchor = True
    assert second.colors.primary == LightTheme().colors.primary == "#1f6f69"
    assert not second.headers.h1.anchor and not LightTheme().headers.h1.anchor
    colors = Colors(primary="#5b21b6")
    LightTheme(colors=colors), DarkTheme(colors=colors)
    assert colors == Colors(primary="#5b21b6")


def get_rules(css: str, *selectors: str) -> list[int]:
    lines = css.splitlines()
    return [
        next(i for i, line in reversed([*enumerate(lines)]) if line.startswith(text))
        for text in selectors
    ]


class Own(Component[AnyChildren, NoAttrs]):
    classes = ["own"]
    styles = style.use({".own": {"color": "red"}})


del COMPONENT_REGISTRY["Own"]


def test_styles_of_a_theme(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(COMPONENT_REGISTRY, "Own", [Own])
    styles: Any = {
        "tbody th, td": {"border": "0"},
        ".btn:hover": {"color": "blue"},
        "tr": {"border": "1px solid", "& > td": {"padding": "0"}},
        "h1::before": {"content": "'§'"},
        "@media print": {"nav a": {"display": "none"}},
        "td": {"border": "3px solid"},
    }
    theme = LightTheme(styles=styles)
    css = get_css(theme)
    order = [
        "@media print {",
        # Among each other, they win as in CSS
        ":where(td):not(._) { border: 0; }",
        ":where(tr):not(._) { border: 1px solid; }",
        ":where(h1):not(._)::before { content: '§'; }",
        ":where(td):not(._) { border: 3px solid; }",
        ":where(tbody) :where(th):not(._) { border: 0; }",
        ":where(tr) > :where(td):not(._) { padding: 0; }",
        "@media print { :where(nav) :where(a):not(._) { display: none; } }",
        ".btn:where(:hover) { color: blue; }",
        ".own { color: red; }",
    ]
    numbers = get_rules(css, *order[1:])
    assert numbers[:-1] == [*range(numbers[0], numbers[0] + 8)]
    assert numbers[-1] > numbers[-2]


def test_styles_of_a_theme_can_be_a_function() -> None:
    theme = DarkTheme(
        styles=lambda theme: {
            "a": {
                "color": theme.colors.primary.darken(1),
                "padding": f"0 {theme.sizes.m}",
            },
            f"@media (max-width: {theme.measure})": {"b": {"top": "0"}},
        }
    )
    css = get_css(theme)
    assert (
        ":where(a):not(._) { color: var(--ludic-colors-primary-darken-1); "
        "padding: 0 var(--ludic-sizes-m); }\n"
        "@media (max-width: 70ch) { :where(b):not(._) { top: 0; } }"
    ) in css


def test_layouts_in_the_styles_of_a_theme_have_no_space_between_elements() -> None:
    css = get_css(LightTheme(styles={".menu": {"display": "flex"}}))
    assert ", .menu) > * { margin: 0; }" in css


def test_styles_of_a_light_theme_are_for_the_dark_one_too() -> None:
    def get_dark(light: Theme, dark: Theme) -> str:
        html = HtmlPage(Head(theme=light, dark_theme=dark), Body()).to_html()
        return html.partition("ludic-dark-styles")[2].partition("</style>")[0]

    rules: Any = {"th": {"border": "0"}, "td": {"border": "0"}}
    light = LightTheme(
        styles=lambda theme: {"a": {"color": theme.colors.danger.darken(1)}, **rules}
    )
    css = get_dark(light, DarkTheme())
    # The rules are the same, so only the values are needed
    assert ":where" not in css
    danger = DarkTheme().colors.danger
    assert f"--ludic-colors-danger-darken-1: {danger.darken(1)};" in css

    css = get_dark(light, DarkTheme(styles={"th": {"border": "1px solid"}}))
    assert css.count(":where(") == css.count(":where(th):not(._) { border: 1px") == 1
    assert "_light_styles" not in repr(from_loaded(theme=light))


def test_the_stronger_rule_of_a_theme_wins() -> None:
    """Also if a weaker one is after it, but never over the rules of another theme."""
    styles: Any = {
        ".big .stat-value": {"font-size": "3rem"},
        ".big > p": {"font-size": "1.1rem"},
        "p": {"font-size": "1rem"},
    }
    css = get_css(LightTheme(styles=styles))
    numbers = [css.index(f"font-size: {x};") for x in ("1rem", "1.1rem", "3rem")]
    assert numbers == sorted(numbers)

    # Colors of their own, because the page has the components of other tests too
    light = LightTheme(styles={".a .b": {"color": "#010203"}})
    dark = DarkTheme(styles={".b": {"color": "#030201"}})
    page = HtmlPage(Head(theme=light, dark_theme=dark), Body()).to_html()
    assert page.rindex("color: #030201") > page.rindex("color: #010203")


def test_only_one_theme_has_styles() -> None:
    dark = DarkTheme(styles={"th": {"border": "0"}})
    page = HtmlPage(Head(theme=LightTheme(), dark_theme=dark), Body())
    sheets = re.findall(r"<style([^>]*)>(.*?)</style>", page.to_html(), re.DOTALL)
    rule = ":where(th):not(._) { border: 0; }"
    assert ["dark" in attrs for attrs, css in sheets if rule in css] == [True]


def test_mistakes_in_the_styles_of_a_theme_are_reported() -> None:
    wrong: Any = {"color": "red"}

    @dataclass
    class Wrong(LightTheme):
        name: str = "wrong"
        styles: Any = field(default_factory=lambda: {"th": {"padding": 5}})

    check_attributes()
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            get_css(Wrong())
            get_css(LightTheme(styles=wrong))
    finally:
        check_attributes(False)
    first, second = (str(warning.message) for warning in caught)
    assert first.startswith("Wrong.styles: padding=5 has no unit")
    assert second.startswith("LightTheme.styles: ")


def test_objects_of_older_versions_still_work() -> None:
    theme = LightTheme(
        fonts=Fonts(size=Size(1.25, "em")),
        sizes=Sizes(m=SizeClamp(1, 1, 2)),
        headers=Headers(h1=Header(size=Size(3))),
        measure=Size(50, "ch"),
    )
    assert type(theme.fonts.size) is Size
    assert theme.headers.h1.size == "3rem"
    assert theme.measure + 10 == "60ch"
