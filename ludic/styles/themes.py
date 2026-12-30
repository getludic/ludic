from abc import ABCMeta, abstractmethod
from collections.abc import Callable, Mapping
from copy import copy
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import import_module
from types import FunctionType
from typing import TYPE_CHECKING, Any, Final, Literal, Self, get_args
from weakref import WeakValueDictionary

from ludic.base import BaseElement

from .types import BaseSize, Color, ColorRange, GlobalStyles, Size, SizeClamp
from .utils import is_dark
from .values import (
    Group,
    Scaled,
    Value,
    adapt_colors,
    fill,
    mark_computed,
    to_color,
    to_range,
    to_size,
)

if TYPE_CHECKING:
    from pygments.style import Style

highlight_light: str | type[Style] = "default"
highlight_dark: str | type[Style] = "default"
try:
    from .highlight import LudicDark, LudicLight

    highlight_light = LudicLight
    highlight_dark = LudicDark
except ImportError:
    pass


type _Color = Value[Color, str | None]
type _Size = Value[BaseSize, str]
type _Text = Value[str, str]
type _Number = Value[int, int]
type _Styles = GlobalStyles | Callable[[Any], GlobalStyles]
type Look = Literal[
    "blueprint", "board", "label", "newspaper", "pebble", "poster", "1.6"
]


@dataclass
class Colors(Group):
    """Colors for a theme, written as in CSS: ``Colors(primary="#5b21b6")``.

    For ``primary`` and the others up to ``danger``, one color is enough. Ludic makes
    its shades: one for links, which can be read on the backgrounds of the theme, one
    for ``code`` and one for the title of a message. ``ColorRange`` sets them by hand.
    """

    primary: _Color = Value(ColorRange(["#276662", "#4ecdc4", "#dbf5f3"]), to_range)
    secondary: _Color = Value(ColorRange(["#212529", "#414549", "#616569"]), to_range)
    success: _Color = Value(ColorRange(["#637a32", "#c7f464", "#eefbd0"]), to_range)
    info: _Color = Value(ColorRange(["#978801", "#fce303", "#fef9cc"]), to_range)
    warning: _Color = Value(ColorRange(["#7e4801", "#fc9003", "#fee8cc"]), to_range)
    danger: _Color = Value(ColorRange(["#711414", "#e32929", "#f9d4d4"]), to_range)

    # The older names of ``surface``, ``text`` and ``background``
    light: _Color = Value(Color("#f2f2f2"), to_color)
    dark: _Color = Value(Color("#414549"), to_color)
    white: _Color = Value(Color("#fff"), to_color)
    black: _Color = Value(Color("#222"), to_color)

    text: _Color = Value(
        convert=to_color, get=lambda colors: colors.dark, names=("dark", "black")
    )
    """The text of the page and of the buttons without a color."""

    background: _Color = Value(
        convert=to_color, get=lambda colors: colors.white, names=("white",)
    )
    """The background of the page."""

    card: _Color = Value(convert=to_color, get=lambda colors: colors.white)
    """The background of cards, of fields and of the buttons without a color.

    It is lighter than a ``background`` given as a text: white, or on a dark page
    a little lighter than the page.
    """

    surface: _Color = Value(
        convert=to_color, get=lambda colors: colors.light, names=("light",)
    )
    """The background of boxes, of code and of the title of a message."""

    line: _Color = Value(convert=to_color, get=lambda colors: colors.light.darken(1))
    """The borders."""

    mark: _Color = Value(convert=to_color, get=lambda colors: colors.warning.lighten(1))
    """The background of ``mark``."""


@dataclass
class Header(Group):
    """Header for a theme."""

    size: _Size = Value(SizeClamp(1.5, 2, 2.5), to_size)
    anchor: Value[bool, bool] = Value(False)


type _Header = Value[Header, Header | str]


def _heading(minimum: float, value: float, maximum: float) -> _Header:
    return Value(
        Header(size=SizeClamp(minimum, value, maximum)),
        lambda value: value if isinstance(value, Header) else Header(size=value),
    )


@dataclass
class Headers(Group):
    """Headings for a theme: ``Headers(h1="clamp(2rem, 1rem + 2vw, 3rem)")``.

    A heading can also be a ``Header``, whose ``anchor=True`` adds a link to it.
    """

    h1: _Header = _heading(1.8, 0.9, 2.75)
    h2: _Header = _heading(1.35, 0.45, 1.9)
    h3: _Header = _heading(1.1, 0.2, 1.3)
    h4: _Header = _heading(1, 0.1, 1.1)
    h5: _Header = _heading(1, 0, 1)
    h6: _Header = _heading(0.875, 0, 0.875)

    weight: Value[str | int | None, str | int | None] = Value(None)
    """By default, browsers make them bold."""
    line_height: Value[float | None, float | None] = Value(None)
    """By default, it is 0.8 of the one of the theme."""
    letter_spacing: Value[str | None, str | None] = Value(None)


@dataclass
class Fonts(Group):
    """Fonts for a theme."""

    primary: _Text = Value(
        "-apple-system, Segoe UI, Roboto, system-ui, Arial, sans-serif"
    )
    secondary: _Text = Value(
        "-apple-system, Segoe UI, Roboto, system-ui, Arial, sans-serif"
    )
    monospace: _Text = Value("ui-monospace, SFMono-Regular, Menlo, Consolas, monospace")

    size: _Size = Value(Size(1, "em"), to_size)


@dataclass
class Sizes(Scaled):
    """The spaces of a theme. ``Sizes() * 0.85`` makes all of them smaller."""

    xxxxs: _Size = Value(SizeClamp(0.39, 0, 0.47), to_size)
    xxxs: _Size = Value(SizeClamp(0.47, 0.1, 0.69), to_size)
    xxs: _Size = Value(SizeClamp(0.57, 0.15, 0.69), to_size)
    xs: _Size = Value(SizeClamp(0.69, 0.2, 0.84), to_size)
    s: _Size = Value(SizeClamp(0.84, 0.25, 1), to_size)
    m: _Size = Value(SizeClamp(1, 0.3, 1.16), to_size)
    l: _Size = Value(SizeClamp(1.16, 0.35, 1.4), to_size)  # noqa: E741
    xl: _Size = Value(SizeClamp(1.4, 0.4, 1.68), to_size)
    xxl: _Size = Value(SizeClamp(1.68, 0.45, 2.01), to_size)
    xxxl: _Size = Value(SizeClamp(2.01, 0.5, 2.41), to_size)
    xxxxl: _Size = Value(SizeClamp(2.41, 0.55, 2.88), to_size)


@dataclass
class Borders(Scaled):
    """Border sizes for a theme."""

    thin: _Size = Value(Size(0.1), to_size)
    normal: _Size = Value(Size(0.23), to_size)
    thick: _Size = Value(Size(0.42), to_size)


@dataclass
class Rounding(Scaled):
    """Border rounding for a theme. ``Rounding() * 0`` has no round corners."""

    less: _Size = Value(Size(0.20), to_size)
    normal: _Size = Value(Size(0.25), to_size)
    more: _Size = Value(Size(0.35), to_size)


@dataclass
class Sidebar(Group):
    """Sidebar layout config for a theme."""

    # The width of the sidebar (empty means not set; defaults to the content width)
    side_width: Value[str | None, str | None] = Value(None)

    # The narrowest the content element can be before wrapping. Should be a percentage.
    content_min_width: _Text = Value("60%")


@dataclass
class Switcher(Group):
    """Switcher layout config for a theme."""

    # The container width at which the component switches between a horizontal and
    # vertical layout
    threshold: _Size = Value(Size(40, "rem"), to_size)

    # The maximum number of elements allowed to appear in the horizontal configuration
    limit: _Number = Value(4)


@dataclass
class Cover(Group):
    """Cover layout config for a theme."""

    # The minimum height of the cover
    min_height: _Size = Value(Size(100, "vh"), to_size)

    # The minimum space between and around the child elements
    element: _Text = Value("h1")


@dataclass
class Grid(Group):
    """Grid layout config for a theme."""

    # The size of the grid cells
    cell_size: _Size = Value(Size(250, "px"), to_size)


@dataclass
class Frame(Group):
    """Frame layout config for a theme."""

    # The width of the frame as fraction
    numerator: _Number = Value(16)

    # The height of the frame as fraction
    denominator: _Number = Value(9)


@dataclass
class Layouts(Group):
    """Layout configuration for a theme."""

    sidebar: Sidebar = field(default_factory=Sidebar)
    switcher: Switcher = field(default_factory=Switcher)
    cover: Cover = field(default_factory=Cover)
    grid: Grid = field(default_factory=Grid)
    frame: Frame = field(default_factory=Frame)


@dataclass
class CodeBlock(Group):
    """Code block config for a theme."""

    color: _Color = Value(Color("#414549"), to_color)
    background_color: _Color = Value(Color("#f2f2f2"), to_color)
    line_number_color: _Color = Value(Color("#c2c2c2"), to_color)
    line_numbers: Value[bool, bool] = Value(True)
    font_size: _Size = Value(Size(0.9), to_size)
    style: Value[str | type[Style], str | type[Style]] = Value(highlight_light)


@dataclass
class Buttons(Group):
    """Button config for a theme.

    The colors apply to the default :class:`ludic.catalog.buttons.Button` and
    to :class:`ludic.catalog.buttons.ButtonLink`. Without them, the default
    button has the background of ``colors.card`` and the text of
    ``colors.text``. The other buttons, such as ``ButtonPrimary``, take their
    colors from ``colors``.
    """

    color: Value[Color | None, str | None] = Value(None, to_color)
    background_color: Value[Color | None, str | None] = Value(None, to_color)


MADE_THEMES: Final[WeakValueDictionary[int, Theme]] = WeakValueDictionary()
"""The themes that the application still has. See ``linked.py``."""


@dataclass
class Theme(Group, metaclass=ABCMeta):
    """An abstract base class for theme configuration."""

    look: Look | None = field(default=None, kw_only=True)
    """A whole design. Choose it by the customer, and give their color::

        LightTheme(look="label", colors=Colors(primary="#8a4516"))

    - ``"label"``: somebody who sells a few good things under their own name: a bakery,
      a restaurant, a winery, a workshop, a museum.
    - ``"newspaper"``: somebody who has something to say: an association, a school, a
      town, a cooperative, long texts, many numbers. Not for a tool that people work
      with the whole day.
    - ``"poster"``: somebody who wants to be seen: an event, a club, a campaign, a shop.
      Not for a tool that people work with the whole day.
    - ``"pebble"``: people who are not good with computers or read without glasses: a
      pharmacy, a doctor for children, a community. Also when nothing else fits.
    - ``"blueprint"``: somebody whose prices, times and numbers people look up: a repair
      shop, a technician. Only where something is measured, built or repaired.
    - ``"board"``: a tool that people work with the whole day, with ``compact=True``.
      Not for a website.

    - ``"1.6"``: no design, but how pages looked before 1.7, for finished applications.
      It goes away in Ludic 2.0.

    Without it, the page is calm, in the colors of the customer.

    All other values and ``styles`` win over it. A page with a dark theme needs it in
    both: ``DarkTheme(look="label", colors=...)``. A look calculates with the colors, so
    write them as ``"#8a4516"`` and not as a variable of CSS.
    """

    measure: _Size = Value(Size(70, "ch"), to_size)
    page_width: _Size = Value(Size(64), to_size)
    """The width of a page with the space at its edges left out."""

    line_height: float = 1.5
    color_scheme: Literal["light", "dark"] = "light"
    """Whether the theme has dark text on a light background or the opposite.

    Browsers use it for form controls and scrollbars, and the catalog uses it to
    show the right icon in :class:`ludic.catalog.pages.ColorSchemeToggle`.
    """

    fonts: Fonts = field(default_factory=Fonts)
    colors: Colors = field(default_factory=Colors)
    sizes: Sizes = field(default_factory=Sizes)

    borders: Borders = field(default_factory=Borders)
    rounding: Rounding = field(default_factory=Rounding)
    headers: Headers = field(default_factory=Headers)

    layouts: Layouts = field(default_factory=Layouts)
    code: CodeBlock = field(default_factory=CodeBlock)
    buttons: Buttons = field(default_factory=Buttons)

    style_plain_elements: bool = True
    """Whether plain elements in a page look like components of the catalog.

    See :class:`ludic.catalog.pages.Head`, which can turn it off for a page.
    """

    styles: Value[_Styles, _Styles] = Value({})
    """Rules for everything that the other fields cannot say.

    It is a dictionary as in a component, or a function that gets the theme::

        styles={
            "th, td": {"border": "none", "padding": "0.3rem 1rem"},
            "h1 + p": {"font-size": "1.35rem"},
        }

    They win over all rules of Ludic. Among them, it is as always in CSS: the one with
    the stronger selector wins, and the later one if they are equal. One class of the
    application wins over them. In a page with a dark theme, they are for both, with the
    values of each.
    """

    def __post_init__(self) -> None:
        self._check_types()
        if self.look is not None:
            self._add_values_of_look(self.look)
        # A page of 1.6 has its colors, also those that cannot be read
        is_new = self.look != "1.6"
        # What a group of values does not say comes from the class of the theme
        for name, base in _get_groups(type(self)).items():
            if type(value := getattr(self, name)) is type(base):
                setattr(self, name, fill(value, base, repair=is_new))
        colors = self.colors
        self.colors = adapt_colors(
            colors,
            *(colors.background, colors.text, colors.surface, colors.card),
            adapts_links=is_new,
        )
        if colors.background.palette is not None:
            # On another background, the code has the colors of the other theme
            code, other = (_get_groups(cls)["code"] for cls in (LightTheme, DarkTheme))
            if is_dark(colors.background):
                code, other = other, code
            if self.code == other:
                self.code = copy(code)
        MADE_THEMES[id(self)] = self

    def _check_types(self) -> None:
        """Say what to write instead of a value that only looks like the right one."""
        name = type(self).__name__
        for key, base in _get_groups(type(self)).items():
            if isinstance(value := getattr(self, key), Mapping | str | type | None):
                write = f"{key}={type(base).__name__}(...)"
                raise TypeError(f"{name} got {key}={value!r:.80}. Write {write}.")
        if not isinstance(self.styles, Mapping) and not callable(self.styles):
            raise TypeError(
                f"{name} got styles={self.styles!r:.80}. Write a dictionary as in a "
                "component, such as styles={'h1': {'color': 'red'}}."
            )

    def _add_values_of_look(self, look: Look) -> None:
        if look not in (names := get_args(Look.__value__)):
            raise ValueError(
                f"{type(self).__name__} got look={look!r}. "
                f"It can be {', '.join(map(repr, names))} or nothing."
            )
        theme = copy(self)
        theme.look = None
        Theme.__post_init__(theme)
        if self.colors in (_get_groups(x)["colors"] for x in (LightTheme, DarkTheme)):
            self.colors = Colors()  # Nobody gave them
        if "white" in vars(self.colors):
            vars(theme)["_page"] = theme.colors.background
        for name, value in load_look(look).get_values(theme).items():
            if isinstance(value, Group):
                if isinstance(value, Colors):
                    mark_computed(value)
                setattr(self, name, fill(getattr(self, name), value, follow=False))
            elif name not in vars(self):
                setattr(self, name, value)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Theme) and self.name == other.name

    @property
    @abstractmethod
    def name(self) -> str:
        """Name of the theme."""
        raise NotImplementedError

    def with_plain_elements(self, styled: bool) -> Self:
        """Get this theme with or without the look of plain elements."""
        if self.style_plain_elements == styled:
            return self
        theme = copy(self)
        theme.style_plain_elements = styled
        return theme

    def _with_styles_of(self, light_theme: Theme) -> Self:
        """Get this theme for a page where the styles of the light one apply too."""
        if self.look != light_theme.look:
            raise ValueError(
                "Both themes of a page need the same look, but "
                f"{type(light_theme).__name__} has look={light_theme.look!r} "
                f"and {type(self).__name__} has look={self.look!r}."
            )
        if not light_theme.styles or light_theme.styles == self.styles:
            return self
        theme = copy(self)
        vars(theme)["_light_styles"] = light_theme.styles
        return theme

    def use[T: "BaseElement"](self, element: T) -> T:
        """Apply the theme to an element and everything in it.

        Components read it from ``self.theme`` and a ``style`` element passes it to its
        function. For a page, the styles in its :class:`ludic.catalog.pages.Head` are
        rendered with it too::

            dark.use(HtmlPage(Head(title="Orders"), Body(...)))

        The theme used for a part of the page wins there over the one of the page. The
        styles of components are in the head only once, so a part does not change them.

        Args:
            element (_T): Element to apply the theme to.

        Returns:
            _T: The element with the theme applied.
        """
        element.context["theme"] = self
        return element


def load_look(name: Look) -> Any:
    """Get the module of a design, see ``ludic.styles.looks``."""
    module = "v1_6" if name == "1.6" else name
    return import_module(f"ludic.styles.looks.{module}")


@lru_cache
def _get_groups(cls: Any) -> dict[str, Any]:
    """Get the groups of values of a theme together with those of its parents."""
    groups: dict[str, Any] = {}
    for parent in cls.__mro__:
        for name, item in vars(parent).get("__dataclass_fields__", {}).items():
            if isinstance(factory := item.default_factory, type | FunctionType):
                group = factory()
                if name in groups:
                    if type(groups[name]) is type(group):
                        groups[name] = fill(groups[name], group, repair=True)
                elif type(group) in _GROUPS:
                    groups[name] = group
    return groups


_GROUPS: Final = (
    *(Colors, Fonts, Sizes, Borders, Rounding, Headers, Layouts, CodeBlock, Buttons),
)


@dataclass
class DarkTheme(Theme):
    """The dark theme."""

    name: str = "dark"
    color_scheme: Literal["light", "dark"] = "dark"

    colors: Colors = field(
        default_factory=lambda: Colors(
            primary=ColorRange(["#de946f", "#bd7b5b", "#9e674c"], text="#de946f"),
            secondary=Color("#a79272"),
            success=Color("#56A677"),
            info=Color("#518eb5"),
            warning=Color("#d09d3c"),
            danger=Color("#e15c4d"),
            light=ColorRange(["#665949", "#43392f", "#302a22"]),
            dark=ColorRange(["#cfc5b6", "#cab8a5", "#b1a394"]),
            white=ColorRange(["#302a22", "#231f1a", "#12100e"]),
            black=ColorRange(["#f2ebe1", "#ebe4da", "#cfc5b6"]),
        ),
    )
    code: CodeBlock = field(
        default_factory=lambda: CodeBlock(
            color=ColorRange(["#ebe4da", "#cfc5b6", "#cab8a5"]),
            background_color=ColorRange(["#52473a", "#302a22", "#231f1a"]),
            line_number_color=Color("#a69685"),
            style=highlight_dark,
        )
    )


@dataclass
class LightTheme(Theme):
    """Light theme."""

    name: str = "light"

    # The defaults of ``Colors`` and ``CodeBlock`` stay as they are, because other
    # themes combine them with their own colors.
    colors: Colors = field(
        default_factory=lambda: Colors(
            primary=ColorRange(["#175450", "#1f6f69", "#dcefed"]),
            success=ColorRange(["#1d5230", "#2b7345", "#e2f1e6"]),
            info=ColorRange(["#1c4668", "#2a6594", "#e1edf7"]),
            warning=ColorRange(["#6b4300", "#96600a", "#fbedd0"]),
            danger=ColorRange(["#7f1a16", "#b3302a", "#f9e3e1"]),
            dark=Color("#2a2d30"),
        ),
    )
    code: CodeBlock = field(
        default_factory=lambda: CodeBlock(
            color=Color("#3e4246"),
            line_number_color=Color("#6e6e6e"),
            style=highlight_light,
        )
    )


_DEFAULT_THEME: Theme = LightTheme()

PAGE_THEME: Final = "_page_theme"
"""The key in the context for the theme in the head of the page.

The context of a parent wins over the one of an element, so with the key "theme", it
would win over ``theme.use(...)`` for a part of the page.
"""


def get_default_theme() -> Theme:
    """Get the default theme."""
    return _DEFAULT_THEME


def get_context_theme(context: Mapping[str, Any]) -> Theme:
    """Get the theme that an element with this context uses."""
    for key in ("theme", PAGE_THEME):
        if isinstance(theme := context.get(key), Theme):
            return theme
    return _DEFAULT_THEME


def set_default_theme(theme: Theme) -> None:
    """Set the default theme."""
    global _DEFAULT_THEME
    _DEFAULT_THEME = theme
