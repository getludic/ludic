import re
from collections.abc import Callable, Mapping
from typing import (
    TYPE_CHECKING,
    Any,
    Final,
    Literal,
    LiteralString,
    Self,
    SupportsIndex,
    TypedDict,
    TypeVar,
)

from .utils import (
    clamp,
    darken_color,
    get_contrast,
    hex_to_rgb,
    lighten_color,
    pick_readable_color_for,
)

if TYPE_CHECKING:
    from .themes import Theme

TTheme = TypeVar("TTheme", bound="Theme", default="Theme")
SizeUnit = Literal["px", "ex", "em", "ch", "rem", "vw", "vh", "vmin", "vmax", "%"]


def format_unit(value: float, unit: SizeUnit = "rem") -> str:
    match unit:
        case "px" | "ch":
            formatted = f"{value:.0f}{unit}"
        case _:
            formatted = f"{value:.2f}".rstrip("0").rstrip(".")
            if not formatted or formatted == "0":
                formatted = f"0{unit}"
            else:
                formatted = f"{formatted}{unit}"
    return formatted


class Color(str):
    """Color class."""

    palette: tuple[str, ...] | None = None
    """The background and the text of the theme, if the color was given as a text."""

    is_computed: bool = False
    """Whether a group of colors made it from the others, because it was not given."""

    was_computed: bool = False
    """The same for a value of an older group, from which ``replace`` made this one."""

    _text: str | None = None
    _page_text: str | None = None
    """The shade for links that a theme found, because nobody gave one."""

    def _keep_palette(self, color: Self) -> Self:
        color.palette = self.palette
        return color

    @property
    def rgb(self) -> tuple[int, int, int]:
        """RGB color."""
        return hex_to_rgb(self)

    def darken(self, shift: int = 1) -> Self:
        """Pick darker color from the range by given shift.

        Args:
            shift (int, optional): Darkening shift. Defaults to 1.

        Returns:
            str: Darkened color.
        """
        return self._keep_palette(type(self)(darken_color(self, shift / 20)))

    def lighten(self, shift: int = 1) -> Self:
        """Pick lighter color from the range by given shift.

        Args:
            shift (int, optional): Lightening shift. Defaults to 1.

        Returns:
            str: Lightened color.
        """
        return self._keep_palette(type(self)(lighten_color(self, shift / 20)))

    def readable(self) -> Self:
        """Pick a text that is readable on this color.

        Returns:
            str: White or black, with the contrast of at least 4.5:1. For a color that
                was given to a theme as a text, one of the theme if it can be read.
        """
        if self.palette:
            best = max(self.palette, key=lambda text: get_contrast(text, self))
            if get_contrast(best, self) >= 4.5:
                return type(self)(best)
        return type(self)(pick_readable_color_for(self))

    @property
    def text(self) -> Color:
        """The shade for text such as links, which is the color itself by default.

        For the primary color of a theme, it can be read on the page.
        """
        text = self._text or self._page_text
        return self if text is None else Color(text)


class ColorRange(Color):
    """Shades of one color from the darkest to the lightest.

    The color itself is the shade at the ``position``, the middle one by default. If it
    is not readable as text, such as links on the page, set another shade as ``text``:

        ColorRange(["#276662", "#4ecdc4", "#dbf5f3"], text="#237a74")
    """

    variants: list[str]
    position: int

    def __new__(
        cls,
        variants: list[str] | str,
        position: int | None = None,
        text: str | None = None,
    ) -> ColorRange:
        if isinstance(variants, str):
            variants = [variants]

        if position is None:
            position = len(variants) // 2

        self = super().__new__(cls, variants[position])
        self.variants = variants
        self.position = position
        self._text = text
        return self

    def darken(self, shift: int = 1) -> Self:
        return self._pick(self.position - shift, 0)

    def lighten(self, shift: int = 1) -> Self:
        return self._pick(self.position + shift, len(self.variants) - 1)

    def _pick(self, position: int, default: int) -> Self:
        if not 0 <= position < len(self.variants):
            position = default
        return self._keep_palette(type(self)(self.variants, position))


def _restore_size[T: BaseSize](cls: type[T], text: str) -> T:
    """Create a copied or unpickled size without its arguments."""
    return str.__new__(cls, text)


type _Factor = float | int | LiteralString | SupportsIndex


class BaseSize(str):
    """Base size class, whose numbers can be computed with.

    Another factor or value than a number changes nothing.
    """

    def __reduce__(self) -> tuple[Any, ...]:
        # By default, ``copy`` and ``pickle`` call ``__new__`` with the text only, but
        # the subclasses need numbers. The attributes are set from the state.
        return _restore_size, (type(self), str(self)), self.__getstate__()

    def _change(self, change: Callable[[float], float]) -> Self:
        """Get the size with other numbers."""
        raise NotImplementedError

    def __mul__(self, factor: _Factor) -> Self:
        """Scale the size by a factor."""
        if not isinstance(factor, float | int):
            return self
        return self._change(lambda number: number * factor)

    # Adds to the number, unlike ``str.__add__``, which joins two strings.
    def __add__(  # ty: ignore[incompatible-method-override]
        self, value: _Factor
    ) -> Self:
        """Add a number in the unit of the size."""
        if not isinstance(value, float | int):
            return self
        return self._change(lambda number: number + value)

    def __sub__(self, value: _Factor) -> Self:
        """Subtract a number in the unit of the size."""
        return self + -value if isinstance(value, float | int) else self


class Size(BaseSize):
    """Size class."""

    value: float
    unit: SizeUnit = "rem"

    def __new__(cls, value: float, unit: SizeUnit = "rem") -> Size:
        self = super().__new__(cls, format_unit(value, unit))
        self.value = value
        self.unit = unit
        return self

    def _change(self, change: Callable[[float], float]) -> Self:
        return type(self)(change(self.value), self.unit)


class SizeClamp(BaseSize):
    """Size clamp class."""

    minimum: float
    value: float
    maximum: float
    base_unit: SizeUnit = "rem"
    viewport_unit: SizeUnit = "vw"

    def __new__(
        cls,
        minimum: float,
        value: float,
        maximum: float,
        base_unit: SizeUnit = "rem",
        viewport_unit: SizeUnit = "vw",
    ) -> SizeClamp:
        low = format_unit(minimum, base_unit)
        middle = f"{low} + {format_unit(value, viewport_unit)}"
        text = clamp(low, middle, format_unit(maximum, base_unit))
        self = super().__new__(cls, text)
        self.minimum = minimum
        self.value = value
        self.maximum = maximum
        self.base_unit = base_unit
        self.viewport_unit = viewport_unit
        return self

    def _change(self, change: Callable[[float], float]) -> Self:
        low, middle, high = map(change, (self.minimum, self.value, self.maximum))
        return type(self)(low, middle, high, self.base_unit, self.viewport_unit)


class Length(BaseSize):
    """A size as it is written in CSS, such as ``1.125rem`` or ``clamp(...)``."""

    value: float | None
    unit: str

    def __new__(cls, text: str) -> Length:
        text = str(text).strip()
        self = super().__new__(cls, text)
        match = _LENGTH.fullmatch(text)
        self.value = float(match[1]) if match else None
        self.unit = match[2] if match else ""
        if not text or set(text) & set(";{}"):
            raise ValueError('This is not a size. Write it as in CSS, such as "1rem".')
        if self.value and not self.unit:
            raise ValueError(f'It has no unit. Write for example "{text}rem".')
        return self

    def _compute(self, value: float, sign: str, unit: str = "") -> Self:
        return type(self)(
            f"calc({self} {sign} {value:g}{unit})"
            if self.value is None
            else f"{self.value * value if sign == '*' else self.value + value:.6g}"
            f"{self.unit}"
        )

    def __mul__(self, factor: _Factor) -> Self:
        return self._compute(factor, "*") if isinstance(factor, float | int) else self

    def __add__(self, value: _Factor) -> Self:
        """Add a number in the unit of the size, or in ``rem`` to a function."""
        if not isinstance(value, float | int):
            return self
        return self._compute(value, "+", "rem")


_LENGTH: Final = re.compile(r"([+-]?(?:\d+\.?\d*|\.\d+))([a-z]*|%)", re.IGNORECASE)


_Length = str | Literal[0]
"""Browsers ignore a length without a unit, only zero does not need one."""

_Number = str | float

_Wide = Literal["inherit", "initial", "unset", "revert", "revert-layer"]
"""Every property has these words.

A property has a list of its words only if CSS allows nothing else than one of them, so
that a mistake such as ``display: blok`` is found. It is a text if CSS allows a list,
two values, a length or a name, because a wrong error is worse than a missing one.
"""


CSSProperties = TypedDict(
    "CSSProperties",
    {
        # Prefixed, but standard or still needed
        "-moz-appearance": str,
        "-moz-osx-font-smoothing": str,
        "-webkit-appearance": str,
        "-webkit-backdrop-filter": str,
        "-webkit-background-clip": str,
        "-webkit-box-orient": _Wide | Literal["horizontal", "vertical"],
        "-webkit-font-smoothing": str,
        "-webkit-hyphens": str,
        "-webkit-line-clamp": float | str,
        "-webkit-mask": _Length,
        "-webkit-mask-image": str,
        "-webkit-overflow-scrolling": str,
        "-webkit-print-color-adjust": str,
        "-webkit-tap-highlight-color": str,
        "-webkit-text-decoration": str,
        "-webkit-text-fill-color": str,
        "-webkit-text-stroke": _Length,
        "-webkit-text-stroke-color": str,
        "-webkit-text-stroke-width": _Length,
        "-webkit-text-size-adjust": str,
        "-webkit-user-select": str,
        # A
        "accent-color": str,
        "align-content": _Wide
        | Literal[
            "center",
            "flex-start",
            "flex-end",
            "space-between",
            "space-around",
            "stretch",
            "normal",
            "start",
            "end",
            "space-evenly",
            "baseline",
            "first baseline",
            "last baseline",
            "safe center",
            "safe start",
            "safe end",
            "safe flex-start",
            "safe flex-end",
            "unsafe center",
            "unsafe start",
            "unsafe end",
            "unsafe flex-start",
            "unsafe flex-end",
        ],
        "align-items": _Wide
        | Literal[
            "stretch",
            "center",
            "flex-start",
            "flex-end",
            "baseline",
            "normal",
            "start",
            "end",
            "self-start",
            "self-end",
            "anchor-center",
            "first baseline",
            "last baseline",
            "safe center",
            "safe start",
            "safe end",
            "safe flex-start",
            "safe flex-end",
            "unsafe center",
            "unsafe start",
            "unsafe end",
            "unsafe flex-start",
            "unsafe flex-end",
        ],
        "align-self": _Wide
        | Literal[
            "auto",
            "stretch",
            "center",
            "flex-start",
            "flex-end",
            "baseline",
            "normal",
            "start",
            "end",
            "self-start",
            "self-end",
            "anchor-center",
            "first baseline",
            "last baseline",
            "safe center",
            "safe start",
            "safe end",
            "safe flex-start",
            "safe flex-end",
            "unsafe center",
            "unsafe start",
            "unsafe end",
            "unsafe flex-start",
            "unsafe flex-end",
        ],
        "alignment-baseline": _Wide
        | Literal[
            "baseline",
            "alphabetic",
            "ideographic",
            "middle",
            "central",
            "mathematical",
            "text-before-edge",
            "text-after-edge",
            "text-bottom",
            "text-top",
            "hanging",
            "top",
            "center",
            "bottom",
        ],
        "all": str,
        "anchor-name": str,
        "anchor-scope": str,
        "animation": str,
        "animation-composition": str,
        "animation-delay": str,
        "animation-direction": str,
        "animation-duration": str,
        "animation-fill-mode": str,
        "animation-iteration-count": _Number,
        "animation-name": str,
        "animation-play-state": str,
        "animation-range": _Length,
        "animation-range-end": _Length,
        "animation-range-start": _Length,
        "animation-timeline": str,
        "animation-timing-function": str,
        "animation-trigger": str,
        "appearance": _Wide
        | Literal[
            "none",
            "auto",
            "base-select",
            "button",
            "checkbox",
            "listbox",
            "menulist",
            "menulist-button",
            "meter",
            "progress-bar",
            "radio",
            "searchfield",
            "textarea",
            "textfield",
        ],
        "aspect-ratio": _Number,
        # B
        "backdrop-filter": str,
        "backface-visibility": _Wide | Literal["visible", "hidden"],
        "background": _Length,
        "background-attachment": str,
        "background-blend-mode": str,
        "background-clip": str,
        "background-color": str,
        "background-image": str,
        "background-origin": str,
        "background-position": _Length,
        "background-position-x": _Length,
        "background-position-y": _Length,
        "background-repeat": str,
        "background-size": _Length,
        "baseline-shift": _Length,
        "baseline-source": _Wide | Literal["auto", "first", "last"],
        "block-size": _Length,
        "border": _Length,
        "border-block": _Length,
        "border-block-color": str,
        "border-block-end": _Length,
        "border-block-end-color": str,
        "border-block-end-style": str,
        "border-block-end-width": _Length,
        "border-block-start": _Length,
        "border-block-start-color": str,
        "border-block-start-style": str,
        "border-block-start-width": _Length,
        "border-block-style": str,
        "border-block-width": _Length,
        "border-bottom": _Length,
        "border-bottom-color": str,
        "border-bottom-left-radius": _Length,
        "border-bottom-right-radius": _Length,
        "border-bottom-style": str,
        "border-bottom-width": _Length,
        "border-collapse": _Wide | Literal["collapse", "separate"],
        "border-color": str,
        "border-end-end-radius": _Length,
        "border-end-start-radius": _Length,
        "border-image": str,
        "border-image-outset": _Number,
        "border-image-repeat": str,
        "border-image-slice": _Number,
        "border-image-source": str,
        "border-image-width": _Number,
        "border-inline": _Length,
        "border-inline-color": str,
        "border-inline-end": _Length,
        "border-inline-end-color": str,
        "border-inline-end-style": str,
        "border-inline-end-width": _Length,
        "border-inline-start": _Length,
        "border-inline-start-color": str,
        "border-inline-start-style": str,
        "border-inline-start-width": _Length,
        "border-inline-style": str,
        "border-inline-width": _Length,
        "border-left": _Length,
        "border-left-color": str,
        "border-left-style": str,
        "border-left-width": _Length,
        "border-radius": _Length,
        "border-right": _Length,
        "border-right-color": str,
        "border-right-style": str,
        "border-right-width": _Length,
        "border-shape": str,
        "border-spacing": _Length,
        "border-start-end-radius": _Length,
        "border-start-start-radius": _Length,
        "border-style": str,
        "border-top": _Length,
        "border-top-color": str,
        "border-top-left-radius": _Length,
        "border-top-right-radius": _Length,
        "border-top-style": str,
        "border-top-width": _Length,
        "border-width": _Length,
        "bottom": _Length,
        "box-decoration-break": _Wide | Literal["slice", "clone"],
        "box-shadow": str,
        "box-sizing": _Wide | Literal["content-box", "border-box"],
        "break-after": _Wide
        | Literal[
            "auto",
            "avoid",
            "always",
            "all",
            "avoid-page",
            "page",
            "left",
            "right",
            "recto",
            "verso",
            "avoid-column",
            "column",
            "avoid-region",
            "region",
        ],
        "break-before": _Wide
        | Literal[
            "auto",
            "avoid",
            "always",
            "all",
            "avoid-page",
            "page",
            "left",
            "right",
            "recto",
            "verso",
            "avoid-column",
            "column",
            "avoid-region",
            "region",
        ],
        "break-inside": _Wide
        | Literal["auto", "avoid", "avoid-page", "avoid-column", "avoid-region"],
        # C
        "caption-side": _Wide
        | Literal[
            "top", "bottom", "block-start", "block-end", "inline-start", "inline-end"
        ],
        "caret": str,
        "caret-animation": _Wide | Literal["auto", "manual"],
        "caret-color": str,
        "caret-shape": _Wide | Literal["auto", "bar", "block", "underscore"],
        "clear": _Wide
        | Literal["none", "left", "right", "both", "inline-start", "inline-end"],
        "clip": str,
        "clip-path": str,
        "clip-rule": _Wide | Literal["nonzero", "evenodd"],
        "color": str,
        "color-interpolation": str,
        "color-interpolation-filters": _Wide | Literal["auto", "sRGB", "linearRGB"],
        "color-scheme": str,
        "column-count": _Number,
        "column-fill": _Wide | Literal["auto", "balance"],
        "column-gap": _Length,
        "column-height": _Length,
        "column-rule": _Length,
        "column-rule-color": str,
        "column-rule-style": str,
        "column-rule-width": _Length,
        "column-span": _Wide | Literal["none", "all"],
        "column-width": _Length,
        "column-wrap": _Wide | Literal["auto", "nowrap", "wrap"],
        "columns": _Number,
        "contain": str,
        "contain-intrinsic-block-size": _Length,
        "contain-intrinsic-height": _Length,
        "contain-intrinsic-inline-size": _Length,
        "contain-intrinsic-size": _Length,
        "contain-intrinsic-width": _Length,
        "container": str,
        "container-name": str,
        "container-type": str,
        "content": str,
        "content-visibility": _Wide | Literal["visible", "auto", "hidden"],
        "corner-block-end-shape": str,
        "corner-block-start-shape": str,
        "corner-bottom-left-shape": str,
        "corner-bottom-right-shape": str,
        "corner-bottom-shape": str,
        "corner-end-end-shape": str,
        "corner-end-start-shape": str,
        "corner-inline-end-shape": str,
        "corner-inline-start-shape": str,
        "corner-left-shape": str,
        "corner-right-shape": str,
        "corner-shape": str,
        "corner-start-end-shape": str,
        "corner-start-start-shape": str,
        "corner-top-left-shape": str,
        "corner-top-right-shape": str,
        "corner-top-shape": str,
        "counter-increment": str,
        "counter-reset": str,
        "counter-set": str,
        "cursor": str,
        "cx": _Length,
        "cy": _Length,
        # D
        "d": str,
        "direction": _Wide | Literal["ltr", "rtl"],
        "display": _Wide
        | Literal[
            "block",
            "contents",
            "flex",
            "grid",
            "inline",
            "inline-block",
            "inline-flex",
            "inline-grid",
            "inline-table",
            "list-item",
            "run-in",
            "table",
            "table-caption",
            "table-cell",
            "table-column",
            "table-column-group",
            "table-footer-group",
            "table-header-group",
            "table-row",
            "table-row-group",
            "none",
            "flow",
            "flow-root",
            "math",
            "ruby",
            "ruby-base",
            "ruby-text",
            "block flow",
            "block flow-root",
            "block flex",
            "block grid",
            "inline flow",
            "inline flow-root",
            "inline flex",
            "inline grid",
            "grid-lanes",
            "inline-grid-lanes",
            "-webkit-box",
            "-webkit-inline-box",
        ],
        "dominant-baseline": _Wide
        | Literal[
            "auto",
            "text-bottom",
            "alphabetic",
            "ideographic",
            "middle",
            "central",
            "mathematical",
            "hanging",
            "text-top",
            "text-before-edge",
            "text-after-edge",
        ],
        "dynamic-range-limit": str,
        # E
        "empty-cells": _Wide | Literal["show", "hide"],
        # F
        "field-sizing": _Wide | Literal["content", "fixed"],
        "fill": str,
        "fill-opacity": float | str,
        "fill-rule": _Wide | Literal["nonzero", "evenodd"],
        "filter": str,
        "flex": _Number,
        "flex-basis": float | str,
        "flex-direction": _Wide
        | Literal["row", "row-reverse", "column", "column-reverse"],
        "flex-flow": str,
        "flex-grow": float | str,
        "flex-line-count": float | str,
        "flex-shrink": float | str,
        "flex-wrap": _Wide | Literal["nowrap", "wrap", "wrap-reverse"],
        "float": _Wide | Literal["left", "right", "none", "inline-start", "inline-end"],
        "flood-color": str,
        "flood-opacity": float | str,
        "font": str,
        "font-family": str,
        "font-feature-settings": str,
        "font-kerning": _Wide | Literal["auto", "normal", "none"],
        "font-language-override": str,
        "font-optical-sizing": _Wide | Literal["auto", "none"],
        "font-palette": str,
        "font-size": _Length,
        "font-size-adjust": _Number,
        "font-stretch": str,
        "font-style": str,
        "font-synthesis": str,
        "font-synthesis-position": _Wide | Literal["auto", "none"],
        "font-synthesis-small-caps": _Wide | Literal["auto", "none"],
        "font-synthesis-style": _Wide | Literal["auto", "none"],
        "font-synthesis-weight": _Wide | Literal["auto", "none"],
        "font-variant": str,
        "font-variant-alternates": str,
        "font-variant-caps": _Wide
        | Literal[
            "normal",
            "small-caps",
            "all-small-caps",
            "petite-caps",
            "all-petite-caps",
            "unicase",
            "titling-caps",
        ],
        "font-variant-east-asian": str,
        "font-variant-emoji": _Wide | Literal["normal", "text", "emoji", "unicode"],
        "font-variant-ligatures": str,
        "font-variant-numeric": str,
        "font-variant-position": _Wide | Literal["normal", "sub", "super"],
        "font-variation-settings": str,
        "font-weight": _Number,
        "font-width": str,
        "forced-color-adjust": _Wide | Literal["auto", "none", "preserve-parent-color"],
        "frame-sizing": _Wide
        | Literal[
            "auto",
            "content-width",
            "content-height",
            "content-block-size",
            "content-inline-size",
        ],
        # G
        "gap": _Length,
        "grid": str,
        "grid-area": _Number,
        "grid-auto-columns": _Length,
        "grid-auto-flow": _Wide
        | Literal[
            "row",
            "column",
            "dense",
            "row dense",
            "column dense",
            "dense row",
            "dense column",
        ],
        "grid-auto-rows": _Length,
        "grid-column": _Number,
        "grid-column-end": _Number,
        "grid-column-gap": _Length,
        "grid-column-start": _Number,
        "grid-gap": _Length,
        "grid-row": _Number,
        "grid-row-end": _Number,
        "grid-row-gap": _Length,
        "grid-row-start": _Number,
        "grid-template": str,
        "grid-template-areas": str,
        "grid-template-columns": _Length,
        "grid-template-rows": _Length,
        # H
        "hanging-punctuation": str,
        "height": _Length,
        "hyphenate-character": str,
        "hyphenate-limit-chars": _Number,
        "hyphens": _Wide | Literal["none", "manual", "auto"],
        # I
        "image-orientation": str,
        "image-rendering": _Wide
        | Literal[
            "auto",
            "crisp-edges",
            "pixelated",
            "smooth",
            "high-quality",
            "optimizeSpeed",
            "optimizeQuality",
            "-webkit-optimize-contrast",
        ],
        "initial-letter": float | str,
        "inset": str | int,
        "inline-size": _Length,
        "inset-block": str | int,
        "inset-block-end": str | int,
        "inset-block-start": str | int,
        "inset-inline": str | int,
        "inset-inline-end": str | int,
        "inset-inline-start": str | int,
        "interactivity": _Wide | Literal["auto", "inert"],
        "interest-delay": str,
        "interest-delay-end": str,
        "interest-delay-start": str,
        "interpolate-size": _Wide | Literal["numeric-only", "allow-keywords"],
        "isolation": _Wide | Literal["auto", "isolate"],
        # J
        "justify-content": _Wide
        | Literal[
            "flex-start",
            "flex-end",
            "center",
            "space-between",
            "space-around",
            "space-evenly",
            "start",
            "end",
            "left",
            "right",
            "normal",
            "stretch",
            "safe center",
            "safe start",
            "safe end",
            "safe flex-start",
            "safe flex-end",
            "unsafe center",
            "unsafe start",
            "unsafe end",
            "unsafe flex-start",
            "unsafe flex-end",
        ],
        "justify-items": str,
        "justify-self": str,
        # L
        "left": _Length,
        "letter-spacing": _Length,
        "lighting-color": str,
        "line-break": _Wide | Literal["auto", "loose", "normal", "strict", "anywhere"],
        "line-clamp": float | str,
        "line-height": float | str,
        "list-style": str,
        "list-style-image": str,
        "list-style-position": _Wide | Literal["inside", "outside"],
        "list-style-type": str,
        # M
        "margin": _Length,
        "margin-block": _Length,
        "margin-block-end": _Length,
        "margin-block-start": _Length,
        "margin-bottom": _Length,
        "margin-inline": _Length,
        "margin-inline-end": _Length,
        "margin-inline-start": _Length,
        "margin-left": _Length,
        "margin-right": _Length,
        "margin-top": _Length,
        "margin-trim": str,
        "marker": str,
        "marker-end": str,
        "marker-mid": str,
        "marker-start": str,
        "mask": _Length,
        "mask-border": str,
        "mask-border-mode": _Wide | Literal["alpha", "luminance"],
        "mask-border-outset": _Number,
        "mask-border-repeat": str,
        "mask-border-slice": _Number,
        "mask-border-source": str,
        "mask-border-width": _Number,
        "mask-clip": str,
        "mask-composite": str,
        "mask-image": str,
        "mask-mode": str,
        "mask-origin": str,
        "mask-position": _Length,
        "mask-repeat": str,
        "mask-size": _Length,
        "mask-type": _Wide | Literal["alpha", "luminance"],
        "math-depth": float | str,
        "math-shift": _Wide | Literal["normal", "compact"],
        "math-style": _Wide | Literal["normal", "compact"],
        "max-block-size": _Length,
        "max-height": _Length,
        "max-inline-size": _Length,
        "max-width": _Length,
        "min-block-size": _Length,
        "min-height": _Length,
        "min-inline-size": _Length,
        "min-width": _Length,
        "mix-blend-mode": _Wide
        | Literal[
            "normal",
            "multiply",
            "screen",
            "overlay",
            "darken",
            "lighten",
            "color-dodge",
            "color-burn",
            "hard-light",
            "soft-light",
            "difference",
            "exclusion",
            "hue",
            "saturation",
            "color",
            "luminosity",
            "plus-darker",
            "plus-lighter",
        ],
        # O
        "object-fit": _Wide
        | Literal[
            "fill",
            "contain",
            "cover",
            "none",
            "scale-down",
            "contain scale-down",
            "cover scale-down",
        ],
        "object-position": _Length,
        "object-view-box": str,
        "offset": _Length,
        "offset-anchor": _Length,
        "offset-distance": _Length,
        "offset-path": str,
        "offset-position": _Length,
        "offset-rotate": str,
        "opacity": _Number,
        "order": _Number,
        "orphans": float | str,
        "outline": _Length,
        "outline-color": str,
        "outline-offset": _Length,
        "outline-style": str,
        "outline-width": _Length,
        "overflow": str,
        "overflow-anchor": _Wide | Literal["auto", "none"],
        "overflow-block": _Wide
        | Literal["auto", "scroll", "visible", "hidden", "clip"],
        "overflow-clip-margin": str,
        "overflow-inline": _Wide
        | Literal["auto", "scroll", "visible", "hidden", "clip"],
        "overflow-wrap": _Wide | Literal["normal", "break-word", "anywhere"],
        "overflow-x": _Wide | Literal["auto", "hidden", "scroll", "visible", "clip"],
        "overflow-y": _Wide | Literal["auto", "hidden", "scroll", "visible", "clip"],
        "overlay": _Wide | Literal["none", "auto"],
        "overscroll-behavior": str,
        "overscroll-behavior-block": _Wide | Literal["contain", "none", "auto"],
        "overscroll-behavior-inline": _Wide | Literal["contain", "none", "auto"],
        "overscroll-behavior-x": _Wide | Literal["contain", "none", "auto"],
        "overscroll-behavior-y": _Wide | Literal["contain", "none", "auto"],
        # P
        "padding": _Length,
        "padding-block": _Length,
        "padding-block-end": _Length,
        "padding-block-start": _Length,
        "padding-bottom": _Length,
        "padding-inline": _Length,
        "padding-inline-end": _Length,
        "padding-inline-start": _Length,
        "padding-left": _Length,
        "padding-right": _Length,
        "padding-top": _Length,
        "page": str,
        "page-break-after": _Wide | Literal["auto", "always", "avoid", "left", "right"],
        "page-break-before": _Wide
        | Literal["auto", "always", "avoid", "left", "right"],
        "page-break-inside": _Wide | Literal["auto", "avoid"],
        "paint-order": str,
        "path-length": _Number,
        "perspective": _Length,
        "perspective-origin": _Length,
        "place-content": str,
        "place-items": str,
        "place-self": str,
        "pointer-events": _Wide
        | Literal[
            "auto",
            "none",
            "visiblePainted",
            "visibleFill",
            "visibleStroke",
            "visible",
            "painted",
            "fill",
            "stroke",
            "all",
            "bounding-box",
        ],
        "position": _Wide
        | Literal[
            "static", "relative", "absolute", "fixed", "sticky", "-webkit-sticky"
        ],
        "position-anchor": str,
        "position-area": str,
        "position-try": str,
        "position-try-fallbacks": str,
        "position-try-order": str,
        "position-visibility": str,
        "print-color-adjust": _Wide | Literal["economy", "exact"],
        # Q
        "quotes": str,
        # R
        "r": _Length,
        "reading-flow": _Wide
        | Literal[
            "normal",
            "source-order",
            "flex-visual",
            "flex-flow",
            "grid-rows",
            "grid-columns",
            "grid-order",
        ],
        "reading-order": float | str,
        "resize": _Wide
        | Literal["none", "both", "horizontal", "vertical", "block", "inline"],
        "right": _Length,
        "rotate": str,
        "row-gap": _Length,
        "ruby-align": _Wide
        | Literal["start", "center", "space-between", "space-around"],
        "ruby-overhang": _Wide | Literal["auto", "none"],
        "ruby-position": str,
        "rx": _Length,
        "ry": _Length,
        # S
        "scale": float | str,
        "scroll-axis-lock": _Wide | Literal["auto", "none"],
        "scroll-behavior": _Wide | Literal["auto", "smooth"],
        "scroll-initial-target": _Wide | Literal["none", "nearest"],
        "scroll-margin": _Length,
        "scroll-margin-block": _Length,
        "scroll-margin-block-end": _Length,
        "scroll-margin-block-start": _Length,
        "scroll-margin-bottom": _Length,
        "scroll-margin-inline": _Length,
        "scroll-margin-inline-end": _Length,
        "scroll-margin-inline-start": _Length,
        "scroll-margin-left": _Length,
        "scroll-margin-right": _Length,
        "scroll-margin-top": _Length,
        "scroll-marker-group": str,
        "scroll-padding": _Length,
        "scroll-padding-block": _Length,
        "scroll-padding-block-end": _Length,
        "scroll-padding-block-start": _Length,
        "scroll-padding-bottom": _Length,
        "scroll-padding-inline": _Length,
        "scroll-padding-inline-end": _Length,
        "scroll-padding-inline-start": _Length,
        "scroll-padding-left": _Length,
        "scroll-padding-right": _Length,
        "scroll-padding-top": _Length,
        "scroll-snap-align": str,
        "scroll-snap-stop": _Wide | Literal["normal", "always"],
        "scroll-snap-type": str,
        "scroll-target-group": _Wide | Literal["none", "auto"],
        "scroll-timeline": str,
        "scroll-timeline-axis": str,
        "scroll-timeline-name": str,
        "scrollbar-color": str,
        "scrollbar-gutter": _Wide | Literal["auto", "stable", "stable both-edges"],
        "scrollbar-width": _Wide | Literal["auto", "thin", "none"],
        "shape-image-threshold": _Number,
        "shape-margin": _Length,
        "shape-outside": str,
        "shape-rendering": _Wide
        | Literal["auto", "optimizeSpeed", "crispEdges", "geometricPrecision"],
        "speak-as": str,
        "stop-color": str,
        "stop-opacity": float | str,
        "stroke": str,
        "stroke-color": str,
        "stroke-dasharray": _Number,
        "stroke-dashoffset": float | str,
        "stroke-linecap": _Wide | Literal["butt", "round", "square"],
        "stroke-linejoin": _Wide
        | Literal["miter", "miter-clip", "round", "bevel", "arcs"],
        "stroke-miterlimit": float | str,
        "stroke-opacity": float | str,
        "stroke-width": float | str,
        # T
        "tab-size": _Number,
        "table-layout": _Wide | Literal["auto", "fixed"],
        "text-align": _Wide
        | Literal[
            "left",
            "right",
            "center",
            "justify",
            "start",
            "end",
            "match-parent",
            "justify-all",
            "-webkit-center",
            "-webkit-match-parent",
        ],
        "text-align-last": _Wide
        | Literal[
            "auto", "left", "right", "center", "justify", "start", "end", "match-parent"
        ],
        "text-anchor": _Wide | Literal["start", "middle", "end"],
        "text-autospace": str,
        "text-autospace-size": float | str,
        "text-box": str,
        "text-box-edge": str,
        "text-box-trim": _Wide | Literal["none", "trim-start", "trim-end", "trim-both"],
        "text-combine-upright": str,
        "text-decoration": _Length,
        "text-decoration-color": str,
        "text-decoration-inset": _Length,
        "text-decoration-line": str,
        "text-decoration-skip-ink": _Wide | Literal["auto", "all", "none"],
        "text-decoration-skip-spaces": str,
        "text-decoration-style": _Wide
        | Literal["solid", "double", "dotted", "dashed", "wavy"],
        "text-decoration-thickness": _Length,
        "text-emphasis": str,
        "text-emphasis-color": str,
        "text-emphasis-position": str,
        "text-emphasis-style": str,
        "text-fit": str,
        "text-indent": _Length,
        "text-justify": _Wide
        | Literal[
            "auto",
            "inter-word",
            "inter-character",
            "none",
            "distribute",
            "distribute-all-lines",
        ],
        "text-orientation": _Wide
        | Literal[
            "mixed", "upright", "sideways", "sideways-right", "use-glyph-orientation"
        ],
        "text-overflow": str,
        "text-rendering": _Wide
        | Literal["auto", "optimizeSpeed", "optimizeLegibility", "geometricPrecision"],
        "text-shadow": str,
        "text-size-adjust": str,
        "text-spacing-trim": str,
        "text-transform": _Wide
        | Literal[
            "none",
            "capitalize",
            "uppercase",
            "lowercase",
            "full-width",
            "full-size-kana",
            "math-auto",
            "uppercase full-width",
            "capitalize full-width",
            "lowercase full-width",
        ],
        "text-underline-offset": _Length,
        "text-underline-position": str,
        "text-wrap": str,
        "text-wrap-mode": _Wide | Literal["wrap", "nowrap"],
        "text-wrap-style": _Wide | Literal["auto", "balance", "stable", "pretty"],
        "timeline-scope": str,
        "timeline-trigger": _Length,
        "timeline-trigger-activation-range": _Length,
        "timeline-trigger-activation-range-end": _Length,
        "timeline-trigger-activation-range-start": _Length,
        "timeline-trigger-active-range": _Length,
        "timeline-trigger-active-range-end": _Length,
        "timeline-trigger-active-range-start": _Length,
        "timeline-trigger-name": str,
        "timeline-trigger-source": str,
        "top": _Length,
        "touch-action": str,
        "transform": str,
        "transform-box": _Wide
        | Literal["border-box", "fill-box", "view-box", "content-box", "stroke-box"],
        "transform-origin": _Length,
        "transform-style": _Wide | Literal["flat", "preserve-3d"],
        "transition": str,
        "transition-behavior": str,
        "transition-delay": str,
        "transition-duration": str,
        "transition-property": str,
        "transition-timing-function": str,
        "translate": _Length,
        "trigger-scope": str,
        # U
        "unicode-bidi": _Wide
        | Literal[
            "normal",
            "embed",
            "bidi-override",
            "isolate",
            "isolate-override",
            "plaintext",
        ],
        "user-select": _Wide | Literal["auto", "text", "none", "contain", "all"],
        # V
        "vector-effect": _Wide
        | Literal[
            "none",
            "non-scaling-stroke",
            "non-scaling-size",
            "non-rotation",
            "fixed-position",
        ],
        "vertical-align": _Length,
        "view-timeline": str,
        "view-timeline-axis": str,
        "view-timeline-inset": _Length,
        "view-timeline-name": str,
        "view-transition-class": str,
        "view-transition-group": str,
        "view-transition-name": str,
        "view-transition-scope": _Wide | Literal["none", "all"],
        "visibility": _Wide | Literal["visible", "hidden", "collapse"],
        # W
        "white-space": _Wide
        | Literal[
            "normal",
            "nowrap",
            "pre",
            "pre-line",
            "pre-wrap",
            "break-spaces",
            "collapse",
            "preserve",
            "preserve nowrap",
            "wrap",
            "balance",
            "pretty",
        ],
        "white-space-collapse": _Wide
        | Literal[
            "collapse", "preserve", "preserve-breaks", "preserve-spaces", "break-spaces"
        ],
        "widows": _Number,
        "width": _Length,
        "will-change": str,
        "window-drag": _Wide | Literal["none", "move"],
        "word-break": _Wide
        | Literal[
            "normal", "break-all", "keep-all", "break-word", "auto-phrase", "manual"
        ],
        "word-spacing": _Length,
        "word-wrap": _Wide | Literal["normal", "break-word", "anywhere"],
        "writing-mode": _Wide
        | Literal[
            "horizontal-tb", "vertical-rl", "vertical-lr", "sideways-rl", "sideways-lr"
        ],
        # X
        "x": _Length,
        # Y
        "y": _Length,
        # Z
        "z-index": _Number,
        "zoom": float | str,
        # Only in ``@page``
        "bleed": _Length,
        "marks": str,
        "page-orientation": _Wide | Literal["upright", "rotate-left", "rotate-right"],
        "size": str,
        # Only in ``@font-face``
        "ascent-override": str,
        "descent-override": str,
        "font-display": Literal["auto", "block", "swap", "fallback", "optional"],
        "line-gap-override": str,
        "size-adjust": str,
        "src": str,
        "unicode-range": str,
        # Only in ``@property``
        "inherits": Literal["true", "false"],
        "initial-value": _Number,
        "syntax": str,
    },
    total=False,
)

# FIXME: Currently, it is impossible to properly type nested CSS properties
# defined similar as in SCSS, it will be possible when the following PEP is
# implemented and supported by type checkers: https://peps.python.org/pep-0728/
GlobalStyles = Mapping[str | tuple[str, ...], "CSSProperties | GlobalStyles"]
"""CSS styles for elements or components which are defined by setting the ``styles``
class property.

Example usage:

    class Page(Component[AnyChildren, NoAttrs]):
        styles = {
            "body": {
                "background-color": "red",
            },
        }

Rules can be nested as in SCSS and in CSS: a nested selector is for the elements inside
of its parent, ``&`` is the parent itself, and commas separate selectors:

        styles = {
            ".card": {
                "&": {"color": "black"},  # .card
                "h2, h3": {"color": "red"},  # .card h2, .card h3
                "&:hover": {"color": "blue"},  # .card:hover
                "@media print": {"color": "gray"},
            },
        }

A property can also be next to nested rules, without ``&``, but type checkers report it,
because they cannot describe such a dictionary yet.

Inside of a rule, a dictionary as the value of a property raises a ``TypeError``.
"""
