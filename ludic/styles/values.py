"""The fields of a theme, which take a text as in CSS.

``Colors(primary="#5b21b6")`` gives a :class:`Color`, for type checkers too. A group of
values such as ``Colors`` remembers only what somebody wrote, and a theme adds the rest
from its own values. So ``DarkTheme(colors=Colors(primary="#5b21b6"))`` stays dark.
"""

import re
from collections.abc import Callable, Sequence
from copy import copy
from dataclasses import fields, is_dataclass
from functools import lru_cache
from inspect import getattr_static
from typing import Any, Final, Self, cast, overload

from .types import BaseSize, Color, ColorRange, Length
from .utils import (
    find_shade,
    get_contrast,
    get_next_shade,
    hex_to_rgb,
    is_dark,
    make_shade,
    rgb_to_hex,
)

_HEX: Final = re.compile(r"#(?:[0-9a-f]{3}|[0-9a-f]{6})", re.IGNORECASE)
NOT_GIVEN: Final[Any] = type("NotGiven", (), {"__repr__": lambda _: "..."})()


class Value[T, S]:
    """A field of a group of values.

    Args:
        default: The value that nobody has to write.
        convert: Gets the value from a text. It raises an error that says what to write.
        get: Gets the default from the other values of the group.
        names: The fields that have the value instead of this one.
    """

    def __init__(
        self,
        default: T = NOT_GIVEN,
        convert: Callable[[Any], Any] | None = None,
        get: Callable[[Any], T] | None = None,
        names: Sequence[str] = (),
    ) -> None:
        self.default = default
        self.convert = convert
        self.get = get
        self.names = names

    def __set_name__(self, owner: type, name: str) -> None:
        self.name = name
        self.names = self.names or (name,)

    @overload
    def __get__(self, group: None, owner: type) -> T: ...
    @overload
    def __get__(self, group: object, owner: type) -> T: ...
    def __get__(self, group: object | None, owner: type) -> T:
        if group is None:  # A dataclass asks for the default
            return cast(T, NOT_GIVEN)
        given = vars(group)
        # The copy of a theme for ``styles`` has all of them with their names
        if (name := self.name) in given or (name := self.names[0]) in given:
            value = given[name]
        elif self.get is None:
            value = self.default
            if is_dataclass(value) or isinstance(value, dict):  # It can be changed
                value = given[self.name] = copy(cast(Any, value))
            return cast(T, value)
        else:
            value = self.get(group)
        if self.get is not None and self.name not in given:
            color: Any = copy(value)
            color.is_computed = True
            return cast(T, color)
        return cast(T, value)

    def __set__(self, group: object, value: S) -> None:
        # ``dataclasses.replace`` gives all values, also those from the others
        if _is_computed(value) and vars(group).keys() >= {
            "dark",
            "light",
            "white",
            "warning",
        }:
            return
        if value is None and self.default is not None:  # Nobody gave it
            return
        result: Any = value
        if self.convert is not None and value is not None:
            try:
                result = self.convert(value)
            except ValueError as error:
                name = f"{type(group).__name__}({self.name}={value!r})"
                raise ValueError(f"{name}: {error}") from None
        for name in self.names:
            vars(group)[name] = result


@lru_cache(maxsize=1024)
def _get_lost_value(cls: type, name: str) -> Value[Any, Any] | None:
    """Get the field with the default if the class itself has something else there.

    With ``slots=True``, a class has all fields again without the defaults.
    """
    if isinstance(getattr_static(cls, name, None), Value | property):
        return None
    values = (vars(parent).get(name) for parent in cls.__mro__)
    return next(value for value in values if isinstance(value, Value))


class Group:
    """A theme or a group of its values, a dataclass with fields of :class:`Value`."""

    def __setattr__(self, name: str, value: Any) -> None:
        if value is NOT_GIVEN:
            cls: Any = type(self)
            if (field := _get_lost_value(cls, name)) is None:
                return
            value = copy(field.default) if field.get is None else field.get(self)
        super().__setattr__(name, value)


def to_color(value: Any) -> Color:
    if isinstance(value, Color):
        return copy_without_mark(value)
    if not isinstance(value, str) or not _HEX.fullmatch(value.strip()):
        raise ValueError('This is not a color. Write it as "#5b21b6" or "#fff".')
    color = Color(value.strip())
    color.palette = ()
    return color


def copy_without_mark(color: Color) -> Color:
    if color.is_computed:
        color = copy(color)
        color.is_computed, color.was_computed = False, True
    return color


def to_range(value: Any) -> Color:
    """Get a color with its shades."""
    color = to_color(value)
    return color if color.palette is None else get_range(str(color))


def to_size(value: Any) -> BaseSize:
    return value if isinstance(value, BaseSize) else Length(value)


@lru_cache(maxsize=1024)
def get_range(
    color: str,
    backgrounds: tuple[str, ...] = ("#ffffff", "#f2f2f2"),
    palette: tuple[str, ...] = (),
) -> ColorRange:
    """Get the shades of one color, which can be read on the backgrounds of a theme.

    The first one is for a text with a background of its own such as ``code``, the
    middle one is the color itself, and the last one is a background.
    """
    dark = is_dark(backgrounds[0])
    result = ColorRange(
        [
            find_shade(color, backgrounds, dark, shift=0.08),
            color,
            make_shade(color, 0.32 if dark else 0.95, 0.05),
        ],
        text=find_shade(color, backgrounds, dark),
    )
    result.palette = palette
    return result


def fill[T](value: T, base: Any, follow: bool = True, repair: bool = False) -> T:
    """Get a group of values with those of the base which it does not have.

    With another background, the colors of the base are not right, unless they were
    made for it: ``follow=False``. With ``repair=True``, a text that nobody chose and
    that cannot be read is the same as one that is missing.
    """
    given, known = vars(value), vars(base)
    result: dict[str, Any] = {}
    if follow and "white" in given:
        result = _follow_given_background(given, base, repair)
    elif follow and "primary" in given and _is_computed(known.get("light")):
        # The background is from the class of the theme, and only the brand is another
        own = {name: x for name, x in known.items() if not _is_computed(x)}
        result = _follow_background(own | given, base)
    for name, item in known.items():
        if name not in given and name not in result:
            result[name] = copy(item) if is_dataclass(item) else item
    for name, item in given.items():
        if is_dataclass(item) and is_dataclass(other := getattr(base, name, None)):
            if (new := fill(item, other)) is not item:
                result[name] = new
    if not result:
        return value
    value = copy(value)  # Themes can share it
    vars(value).update(result)
    return value


def _is_computed(value: Any) -> bool:
    return getattr(value, "is_computed", False)


# The texts and surfaces of ``Colors``, ``LightTheme`` and ``DarkTheme``
_BUILT_IN: Final = {
    "dark": ("#414549", "#2a2d30", "#cab8a5"),
    "black": ("#222", "#ebe4da"),
    "light": ("#f2f2f2", "#43392f"),
}


def is_chosen(name: str, color: Color) -> bool:
    """Check that the application chose the color, and did not only pass it on.

    ``dataclasses.replace`` gives a new group all values of the old one.
    """
    return not (color in _BUILT_IN[name] or color.is_computed or color.was_computed)


def mark_computed(colors: Any) -> None:
    """Remember that a design made these colors, so nobody chose them."""
    for name, color in vars(colors).items():
        if isinstance(color, Color) and not color.is_computed:
            vars(colors)[name] = color = copy(color)
            color.was_computed = True


def _follow_given_background(
    given: dict[str, Any], base: Any, repair: bool
) -> dict[str, Any]:
    """Get the other colors, and those that replace a text that cannot be read."""
    kept = _leave_out_unreadable(given, base) if repair else given
    result = _follow_background(kept, base)
    if kept is not given:
        result["white"] = kept["white"]
        for name in given.keys() - kept.keys():
            result.setdefault(name, getattr(base, name))
    elif given["white"] == base.white and base.white.palette is not None:
        # The class of the theme has it too, and its text follows it already
        result["white"] = copy(base.white)
    return result


def _leave_out_unreadable(given: dict[str, Any], base: Any) -> dict[str, Any]:
    """Get the given colors without a text that nobody chose, if it cannot be read.

    The text and what belongs to it follow the background then, however it is written.
    """
    background, text = given["white"], given.get("dark", base.dark)
    if not (_HEX.fullmatch(background) and _HEX.fullmatch(text)):
        return given
    if is_chosen("dark", text) or get_contrast(text, background) >= 4.5:
        return given
    result = {
        name: color
        for name, color in given.items()
        if name not in _BUILT_IN or is_chosen(name, color)
    }
    result["white"] = copy(background)
    result["white"].palette = background.palette or ()
    return result


def _follow_background(given: dict[str, Any], base: Any) -> dict[str, Any]:
    """Get the other colors for a background, if nobody gave them with it."""
    background = given["white"]
    if background.palette is None:  # An object, which changes only itself
        return {}
    dark = is_dark(background)
    result: dict[str, Any] = {}
    if (card := given.get("card")) is None:
        # Not as light as the surface, because a card can be on it
        card = get_next_shade(background, 1.06) if dark else "#ffffff"
        card = result["card"] = to_color(card)
    if (surface := given.get("light")) is None:
        # A gray stays a gray
        brand = given.get("primary") if len({*hex_to_rgb(background)}) > 1 else None
        if brand is None or not _HEX.fullmatch(brand):
            surface = to_color(get_next_shade(background))
        else:
            surface = to_color(get_next_shade(background, 1.13, str(brand)))
            if "line" not in given:
                line = get_next_shade(background, 1.27, str(brand), 0.1)
                result["line"] = to_color(line)
        result["light"] = surface
    backgrounds = [x for x in (background, surface, card) if _HEX.fullmatch(x)]
    for name, shift in (("dark", 0), ("black", 0.05)):
        text = getattr(base, name)
        if name in given or not _HEX.fullmatch(text):
            continue
        if min(get_contrast(text, color) for color in backgrounds) < 4.5:
            text = make_shade(background, 0.88 + shift if dark else 0.3 - shift, 0.02)
            result[name] = to_color(find_shade(text, backgrounds, dark))
    for color in result.values():
        color.is_computed = True
    return result


def adapt_colors[T](
    colors: T,
    background: Color,
    text: Color,
    surface: Color,
    card: Color,
    adapts_links: bool = True,
) -> T:
    """Get the colors given as a text with shades for the backgrounds of the theme.

    The primary one has a shade for links that can be read, also if it is an object.
    """
    palette = (str(background), str(text))
    result: dict[str, Any] = {}
    primary: Color = getattr(colors, "primary", background)
    if primary.palette is None:
        areas = (background, surface, card)
        link = _find_link(primary, *areas) if adapts_links else None
        if link != primary._page_text:
            result["primary"] = primary = copy(primary)
            primary._page_text = link
    for name, color in vars(colors).items():
        if isinstance(color, Color) and color.palette is not None:
            if name == "light" and is_dark(color):
                # Its lines are lighter, and those of fields even more
                line = get_next_shade(color)
                field = get_next_shade(get_next_shade(line))
                shades = [field, line, str(color), palette[0]]
                result[name] = shade = ColorRange(shades, position=2)
                shade.palette = palette
                shade.is_computed = color.is_computed
                shade.was_computed = color.was_computed
            elif isinstance(color, ColorRange):
                backgrounds = (
                    *(palette[0], str(surface), _get_tint(palette[0])),
                    *((str(card),) if _HEX.fullmatch(card) else ()),
                )
                result[name] = get_range(str(color), backgrounds, palette)
            else:
                result[name] = copy(color)
                result[name].palette = palette
    if result:
        colors = copy(colors)
        vars(colors).update(result)
    return colors


def _find_link(primary: Color, background: Color, *areas: Color) -> str | None:
    """Get the shade for links if they could not be read on the page."""
    if not (_HEX.fullmatch(primary) and _HEX.fullmatch(background)):
        return None
    if get_contrast(primary, background) >= 4.5:
        return None
    dark = is_dark(background)
    others = [x for x in areas if _HEX.fullmatch(x) and is_dark(x) == dark]
    backgrounds = (background, _get_tint(str(background)), *others)
    return find_shade(primary, backgrounds, dark)


@lru_cache
def _get_tint(background: str) -> str:
    """Get the most different background of a message, with 8 % of black or white."""
    white = 255 * 0.08 if is_dark(background) else 0
    red, green, blue = (0.92 * x + white for x in hex_to_rgb(background))
    return rgb_to_hex((red, green, blue))


class Scaled(Group):
    """A group of sizes, all of which can be larger or smaller: ``Sizes() * 0.85``."""

    def __mul__(self, factor: float) -> Self:
        names = (item.name for item in fields(cast(Any, self)))
        return type(self)(**{name: getattr(self, name) * factor for name in names})
