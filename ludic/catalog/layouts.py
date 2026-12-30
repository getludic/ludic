"""Layouts after the book Every Layout.

The values of a layout are attributes, all of them optional. Without them, it takes the
values of the theme: ``theme.sizes`` and ``theme.layouts``.

- ``gap`` and ``padding`` are names of ``theme.sizes`` from ``"xxxxs"`` to ``"xxxxl"``,
  ``"none"``, or a length of CSS such as ``"2rem"``.
- ``justify`` and ``align`` say where the children are in the direction of the layout
  and across it.
- All others are a length, such as ``side_width="20rem"``, or what their layout says.

A name is a class in the HTML, such as ``gap-m``. A length is a variable in ``style``,
which a strict Content Security Policy blocks. Every layout sets the defaults of all its
variables, so it does not inherit the values of another one around it.
"""

import re
from collections.abc import Iterable
from typing import Any, Final, Literal, Never, Unpack, get_args, override

from ludic.attrs import AttrText, GlobalAttrs, _GlobalAttrs
from ludic.base import BaseElement
from ludic.components import Block, Component, ComponentStrict, _get_list
from ludic.html import div, style
from ludic.styles.themes import Theme
from ludic.styles.types import GlobalStyles
from ludic.styles.variables import name_value
from ludic.types import AnyChildren, Nested

from . import shared

type SizeName = Literal[
    "none", "xxxxs", "xxxs", "xxs", "xs", "s", "m", "l", "xl", "xxl", "xxxl", "xxxxl"
]
type Justify = Literal[
    "start", "center", "end", "space-between", "space-around", "space-evenly"
]
type Align = Literal["start", "center", "end", "stretch", "baseline"]

_SIZES: Final = get_args(SizeName.__value__)
_NAMES: Final = {
    "gap": _SIZES,
    "padding": _SIZES,
    "justify": get_args(Justify.__value__),
    "align": get_args(Align.__value__),
}
_LENGTH: Final = (
    "a length such as '20rem'",
    r"(?:\d+(?:\.\d+)?|\.\d+)(?:%|r?em|r?ex|r?ch|r?lh|r?cap|r?ic|px|cm|mm|Q|in|pc|pt"
    r"|[sld]?v(?:w|h|i|b|min|max)|cq(?:w|h|i|b|min|max))"
    r"|(?:calc|min|max|clamp|var)\([\w\s.,()+*/%-]+\)",
)
# What else a value can be, for people and as a pattern
_KINDS: Final = {
    **dict.fromkeys(
        "gap padding side_width content_min_width threshold cell_size item_width "
        "min_height max_width".split(),
        _LENGTH,
    ),
    "columns": ("a number such as 3", r"[1-9]\d*"),
    "ratio": ("a ratio such as '16/9'", r"\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?"),
    **dict.fromkeys(("wrap", "invert", "transparent"), ("True or False", "True|False")),
}
# The values that have a class
_SWITCHES: Final = {
    "wrap": ("False", "flex-nowrap"),
    "invert": ("True", "invert"),
    "transparent": ("True", "transparent"),
}


def _get_name(key: str) -> str:
    return f"--_ludic-{key.replace('_', '-')}"


def _var(key: str) -> str:
    return f"var({_get_name(key)})"


def _set(**values: Any) -> Any:
    """Set default values. In ``:where()``, a class such as ``gap-m`` is stronger."""
    return {_get_name(key): str(value) for key, value in values.items()}


def _get_sizes(theme: Theme, key: str) -> GlobalStyles:
    """Get the rules of the classes such as ``gap-m``."""
    return {
        f".{key}-{name}": _set(**{key: getattr(theme.sizes, name, "0px")})
        for name in _SIZES
    }


def _read_value(component: BaseElement, key: str, value: Any) -> str:
    """Get the value of an attribute if it is a right one, and nothing else."""
    text, names = str(value).strip(), _NAMES.get(key, ())
    kind, pattern = _KINDS.get(key, ("", ""))
    if text in names:
        return text
    if kind and re.fullmatch(pattern, text) and text.count("(") == text.count(")"):
        return text
    if text == "0" and pattern == _LENGTH[1]:
        return "0px"  # Without a unit, it could not be in ``calc``
    kinds = " or ".join(filter(None, [", ".join(map(repr, names)), kind]))
    name = type(component).__name__
    raise ValueError(f"{name} got {key}={value!r}. It can be {kinds}.")


def _get_attrs(component: BaseElement) -> dict[str, Any]:
    """Get the attributes for the element, with the values as classes and variables."""
    attrs: dict[str, Any] = {}
    classes, variables = [], {}
    for key, value in component.attrs.items():
        if key not in _NAMES and key not in _KINDS:
            attrs[key] = value
        elif value is None:
            continue
        elif (text := _read_value(component, key, value)) in _NAMES.get(key, ()):
            classes.append(f"{key}-{text}")
        elif key not in _SWITCHES:
            variables[_get_name(key)] = text
        elif text == _SWITCHES[key][0]:
            classes.append(_SWITCHES[key][1])
    if classes:
        attrs["classes"] = [*_get_list(attrs.get("classes")), *classes]
    if variables:
        attrs["style"] = variables | (attrs.get("style") or {})
    return attrs


def _get_row_in_cell(theme: Theme) -> Any:
    """Get the rule of a ``Cluster`` that begins with a picture in a table.

    The texts of the other cells stand on its line, and the one of a flexible box is
    below its first child. As a part of a line, it is in the middle of it.
    """
    if theme.look == "1.6":
        return {}
    first = ":is(img, progress, meter):first-child"
    return {
        f":where(td, th) > .cluster:where(:has(> {first}))": {
            "display": "inline-flex",
            "inline-size": "100%",
            "vertical-align": "middle",
        },
    }


def _get_row_of_fields(theme: Theme) -> Any:
    """Get the rule of a ``Cluster`` with a field that has a label or an error."""
    if theme.look == "1.6":
        return {}
    named = "> .form-field > :is(label, .form-label, .form-error)"
    plain = "> label > :is(input, select, textarea)"
    row = f".cluster:where(:has({named}, {plain}))"
    field, choice = ".cluster > .form-field", "[type=checkbox]"
    size = shared.get_checkbox(theme)["width"]
    return {
        **shared.get_field_row(row, field),
        # The last line of a grid is always the error, so this is a block
        f"{field}:has(> {choice} + .form-error)": {
            "display": "block",
            "position": "relative",
        },
        f"{field} > {choice}:has(+ .form-error)": {
            "position": "absolute",
            "inset-block-start": 0,
            "inset-inline-start": 0,
        },
        f"{field} > label:has(+ {choice} + .form-error)": {
            "margin-inline-start": f"calc({size} + {theme.sizes.xxs})",
        },
    }


def _separate(component: BaseElement, *keys: str) -> Iterable[Any]:
    """Get the children, which read these values of the layout.

    The same layout directly in it can have other ones, so it gets a ``div`` around.
    """
    for child in component.children:
        both = type(child) is type(component) and any(
            component.attrs.get(key) != child.attrs.get(key) for key in keys
        )
        yield div(child) if both else child


class _Layout(Block):
    @override
    def render(self) -> div:
        return div(*self.children, **_get_attrs(self))


class _StackAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    gap: SizeName | str | N


class Stack(_Layout):
    """Stack is a block component which renders its children with a space between them.

    Example usage:

        Stack(
            h2("Header 2"),
            p("Hello, World!"),
            p("Goodbye, World!"),
        )

    The space between them is ``theme.sizes.xl``, or ``gap="s"`` or ``gap="3rem"``.
    """

    classes = ["stack"]
    styles = style.use(
        lambda theme: {
            **_get_sizes(theme, "gap"),
            ":where(.stack)": _set(gap="0px"),
            ".stack": {
                "display": "flex",
                "flex-direction": "column",
                "justify-content": "flex-start",
                "gap": _var("gap"),
            },
            ".stack > *": {
                "margin-block": "0",
                "inline-size": "100%",
            },
            # A button is as wide as its text
            ".stack > :where(button, .btn)": {
                "inline-size": "auto",
                "align-self": "flex-start",
            },
            # At the side of a row, everything ends at the edge of the list
            ":where(.entry-side) > .stack > :where(button, .btn, .badge)": {
                "align-self": "flex-end",
            },
            ".stack > * + *": {
                "margin-block-start": theme.sizes.xl,
            },
            ".stack > * + :where(h2)": {
                "margin-block-start": theme.sizes.xxxl * 1.25,
            },
            ".stack > :where(h1, h2) + *": {
                "margin-block-start": theme.sizes.m,
            },
            ".stack > :where(h3, h4, h5, h6) + *": {
                "margin-block-start": theme.sizes.xs,
            },
            # A list of questions, see ``get_plain_elements``
            **(
                {
                    ".stack > :where(details:not([class]) + details:not([class]))": {
                        "margin-block-start": theme.sizes.xxxs,
                    }
                }
                if theme.style_plain_elements
                else {}
            ),
            # The default is a margin, which a class of a child can change
            (
                f'.stack:where([class*="gap-"], [style*="{_get_name("gap")}:"]) > * + *'
            ): {
                "margin-block-start": "0",
            },
            # What htmx fills later has no space until then. The gap is not a margin.
            f".stack > {shared.EMPTY}": {
                "margin-block-start": f"calc(-1 * {_var('gap')})",
            },
            f".stack > {shared.EMPTY}:where(:first-child) + *": {
                "margin-block-start": "0",
            },
            # The forms of finished applications stay where they are
            **(
                {f".stack > {shared.UNSEEN_START} + *": {"margin-block-start": "0"}}
                if theme.look != "1.6"
                else {}
            ),
            # The padding of Center is added to its width
            ".stack > .center": {
                "inline-size": f"calc(100% - 2 * {_get_center_padding(theme)})",
            },
            ".stack.recursive *": {
                "margin-block": "0",
            },
            ".stack.recursive * + *": {
                "margin-block-start": theme.sizes.xl,
            },
            ".stack.tiny > * + *": {
                "margin-block-start": theme.sizes.xxxs,
            },
            ".stack.small > * + *": {
                "margin-block-start": theme.sizes.s,
            },
            ".stack.large > * + *": {
                "margin-block-start": theme.sizes.xxxl,
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_StackAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class _BoxAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    padding: SizeName | str | N
    invert: bool | N
    transparent: bool | N


def _get_other_scheme(theme: Theme) -> str:
    """Get the ``color-scheme`` of an inverted area, for its icons and scrollbars."""
    other = "light" if theme.color_scheme == "dark" else "dark"
    return str(name_value(theme, "color-scheme-invert", other))


def _get_light(theme: Theme) -> str:
    """Get the components with the color of the page in a dark box."""
    return ".card, .message" if theme.look == "1.6" else ".card"


class Box(_Layout):
    """A component which applies padding from all sides.

    It is ``theme.sizes.m``, or for example ``padding="xl"``. With ``invert=True``, the
    text is light on a dark background, and ``transparent=True`` is without a background
    and a border.

    Example usage:

        Box(
            h2("List of Things"),
            ul(
                li("Thing 1"),
                li("Thing 2"),
            )
        )
    """

    classes = ["box"]
    styles = style.use(
        lambda theme: {
            **_get_sizes(theme, "padding"),
            ".box": {
                "padding": f"{_var('padding')} {shared.get_side(_var('padding'))}",
            },
            ".box.small": {
                "padding": theme.sizes.xs,
            },
            ".box.large": {
                "padding": theme.sizes.xl,
            },
            # Without specificity, so any class can change them
            ":where(.box)": (
                _set(padding=theme.sizes.m) | {"color": theme.colors.text}
            ),
            ":where(.box:not(.transparent))": {
                "border": shared.get_line(theme),
                "border-radius": theme.rounding.more,
                "background-color": theme.colors.surface,
            },
            # Without them, the rule for ``*`` gives every element the color of a text
            **(
                {}
                if theme.style_plain_elements
                else {
                    ":where(.box:not(.transparent)) :where(:not(.btn, .badge))": {
                        "color": "inherit",
                    }
                }
            ),
            # Buttons have their own background, so they keep their own color. Errors in
            # forms are readable here too. Cards look as everywhere else.
            (
                ".box.invert :where(:not(.btn, .badge, .form-error, "
                f".invert :where({_get_light(theme)}, "
                ".box:not(.transparent, .invert)) *"
                f"{shared.keep_own_colors(theme)}))"
            ): {
                "color": "inherit",
            },
            ".box.invert": {
                "color": theme.colors.surface,
                "color-scheme": _get_other_scheme(theme),
                "background-color": theme.colors.text,
                "border": f"{theme.borders.thin} solid {theme.colors.text}",
                "border-radius": theme.rounding.more,
            },
            # Browsers print no backgrounds, and light letters would be pale
            "@media print": {
                ":is(.box, .navbar.box).invert": {
                    "color": "#000",
                    "background": "none",
                    "border-block": f"{theme.borders.thin} solid #000",
                },
            },
            # Components with their own background need the color that belongs to it
            ".box.invert .code": {
                "color": theme.colors.primary.darken(1),
            },
            ".box.invert .code-block": {
                "color": theme.code.color,
            },
            (
                ".box.invert .box:not(.invert, .transparent)",
                f".box.invert :where({_get_light(theme)}, .navbar:not(.invert))",
                f".box.invert :where({shared.keep_dark(theme)})",
            ): {
                "color": theme.colors.text,
                "color-scheme": theme.color_scheme,
            },
            ".box.invert :where(.anchor, .table-of-contents a):hover": {
                "color": "inherit",
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_BoxAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


# The types of the properties do not know it
_CLIP: Any = "clip"


def _get_band_in_body(theme: Theme) -> GlobalStyles:
    """The body has no space around it, unless it contains texts too."""
    if not theme.style_plain_elements:
        return {}
    space = f"var(--_ludic-space, {shared.get_side(theme.sizes.xxl)})"
    edge = f"(100vw - {theme.page_width}) / 2"
    return {
        f":where(body) > {shared.BAND}": {
            "padding-inline": f"max({space} + 50vw - 50%, {edge})",
        },
    }


class _BandAttrs[T: AttrText, N: Literal[None]](_BoxAttrs[T, N], total=False):
    kind: shared.ButtonKind | N


def _get_band_attrs(component: Band) -> dict[str, Any]:
    return shared.add_classes(
        component, _get_attrs(component), kind=shared.BUTTON_KINDS
    )


class Band(Component[AnyChildren, GlobalAttrs]):
    """A part of a page with a background from edge to edge.

    Example usage:

        main(
            Band(h1("The notebook for your hives"), p(...)),
            section(h2("What it does"), ...),
            Band(h2("Questions"), ..., invert=True),
        )

    Its content is as wide as the page. It has the colors of :class:`Box`, and with a
    ``kind`` also lines in this color. Anywhere else than directly in ``main`` or
    ``Body``, it is a ``Box``.
    """

    classes = ["box", "band"]
    styles = style.use(
        lambda theme: {
            f":where({shared.PAGE} > {shared.BAND})": _set(padding=theme.sizes.xxxl),
            # As wide as the window, with the content where the one of its parent is
            f"{shared.PAGE} > {shared.BAND}": {
                "border": "none",
                "border-radius": "0",
                "margin-inline": "calc(50% - 50vw)",
                "padding-inline": (
                    f"max({shared.get_side(theme.sizes.xxl)}, 50vw - 50%)"
                ),
            },
            **_get_band_in_body(theme),
            # The lines of a shadow do not move the content, as those of a card
            **{
                f".band.{kind}": {
                    "border-color": (color := getattr(theme.colors, kind)),
                    "box-shadow": (
                        f"inset 0 {theme.borders.normal} {color}, "
                        f"inset 0 calc(-1 * {theme.borders.normal}) {color}"
                    ),
                }
                for kind in shared.BUTTON_KINDS
            },
            # The width of the window contains the scrollbar at its side. Phones have
            # none, so nothing that is too wide is cut off there.
            "@media (pointer: fine)": {
                f":where(body:has(> {shared.BAND}, > main > {shared.BAND}))": {
                    "overflow-x": _CLIP,
                },
            },
            "@media print": {
                f"{shared.PAGE} > {shared.BAND}": {
                    "margin-inline": "0",
                    "padding-inline": "0",
                },
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_BandAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        # No ``section``, so that a rule of the application for its own ones does not
        # change the space around a band
        return div(*self.children, **_get_band_attrs(self))


def _get_center_padding(theme: Theme) -> str:
    # A page with plain elements around has its own space at the edges
    side = shared.get_side(theme.sizes.xxl)
    return f"var(--_ludic-center, {side})" if theme.style_plain_elements else side


class _CenterAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    max_width: str | N


class Center(_Layout):
    """A component which horizontally centers its children.

    Example usage:

        Center(
            h2("Lorem Ipsum"),
            p("Dolor sit amet..."),
        )

    It is as wide as a text, ``theme.measure``. For a page with more than texts, set the
    width: ``Center(..., max_width="75rem")``.
    """

    classes = ["center"]
    styles = style.use(
        lambda theme: {
            ":where(.center)": _set(max_width=theme.measure),
            ".center": {
                "box-sizing": "content-box",
                "margin-inline": "auto",
                "max-inline-size": _var("max_width"),
                "padding-inline-start": _get_center_padding(theme),
                "padding-inline-end": _get_center_padding(theme),
            },
            # Paper has its own margins, and a wide table needs the place
            "@media print": {
                ".center:where(:has(table))": {
                    "max-inline-size": "none",
                    "padding-inline": "0",
                },
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_CenterAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class _ClusterAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    gap: SizeName | str | N
    justify: Justify | N
    align: Align | N
    wrap: bool | N


_BUTTON: Final = ":is(button, .btn, form)"


class Cluster(_Layout):
    """A row, for example with something at both of its edges.

    Example usage:

        Cluster(h2("Orders"), button("New"), justify="space-between")
        Cluster(b("Paid"), "on Monday", gap="xs", align="baseline")

    It continues on the next line if there is no place, unless ``wrap=False``. It is a
    ``div``, so it can contain a heading or a ``nav``, but it cannot be in a ``p``.
    """

    classes = ["cluster"]
    styles = style.use(
        lambda theme: {
            **_get_sizes(theme, "gap"),
            ":where(.cluster)": _set(gap=theme.sizes.l),
            ".cluster": {
                "display": "flex",
                "flex-wrap": "wrap",
                "gap": _var("gap"),
                "justify-content": "flex-start",
                "align-items": "center",
            },
            **_get_row_in_cell(theme),
            **_get_row_of_fields(theme),
            ".cluster:where(.flex-nowrap)": {
                "flex-wrap": "nowrap",
            },
            # The only button keeps its size. More of them get narrower only if nothing
            # else can, so they do not stick out.
            f":where(.cluster.flex-nowrap > {_BUTTON}:not({_BUTTON} ~ *, "
            f":has(~ {_BUTTON})))": {
                "flex-shrink": 0,
            },
            f":where(.cluster.flex-nowrap > :not({_BUTTON}, .badge))": {
                "flex-shrink": 99999,
            },
            ".cluster.centered": {
                "justify-content": "center",
            },
            ".cluster.flex-end": {
                "justify-content": "flex-end",
            },
            ".cluster.small": {
                "gap": theme.sizes.xxs,
            },
            ".cluster.large": {
                "gap": theme.sizes.xxl,
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_ClusterAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class Sidebar(Block):
    """The sidebar part of a WithSidebar component."""

    classes = ["sidebar"]


class _WithSidebarAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    side_width: str | N
    content_min_width: str | N
    gap: SizeName | str | N
    align: Align | N
    wrap: bool | N


class WithSidebarAttrs(_WithSidebarAttrs[str, Never], total=False):
    pass


_SIDE_PLACE: Final = f"(100% - {_var('content_min_width')} - {_var('gap')} - 1px)"


def _get_side_limit(theme: Theme) -> str:
    """Get the largest width of a sidebar that has none, if it fits next to the content.

    Otherwise, it would be as wide as its longest text and never fit. Below the content,
    the second value is larger than any screen, so the sidebar is as wide as the page.
    """
    if theme.look == "1.6" or theme.layouts.sidebar.side_width:
        return "none"
    return f"max(22rem, (22rem - {_SIDE_PLACE}) * 999)"


class WithSidebar(ComponentStrict[AnyChildren, AnyChildren, WithSidebarAttrs]):
    """A component with a content and a sidebar.

    Example usage:

        WithSidebar(
            Sidebar(...),
            div(...),
        )

    Or you can put the sidebar on the right side:

        WithSidebar(
            div(...),
            Sidebar(...),
            side_width="20rem",
        )

    The sidebar is as wide as its content, but a long text has lines of at most 22rem.
    With ``side_width``, it has that width. If less than
    ``content_min_width`` is left for the content, it goes below. That is 60 %, or 50 %
    with ``side_width``. With ``wrap=False``, they always stay next to each other.
    """

    classes = ["with-sidebar"]
    styles = style.use(
        lambda theme: {
            **_get_sizes(theme, "gap"),
            ":where(.with-sidebar)": _set(
                gap=theme.sizes.xxl,
                side_width=theme.layouts.sidebar.side_width or "auto",
                content_min_width=theme.layouts.sidebar.content_min_width,
                side_max_width=_get_side_limit(theme),
            ),
            # Somebody who sets the width wants them next to each other
            f':where(.with-sidebar[style*="{_get_name("side_width")}:"])': _set(
                content_min_width=(
                    f"min(50%, {theme.layouts.sidebar.content_min_width})"
                ),
                side_max_width="none",
            ),
            ":where(.with-sidebar.flex-nowrap)": _set(content_min_width="0px"),
            ".with-sidebar": {
                "display": "flex",
                "flex-wrap": "wrap",
                "gap": _var("gap"),
            },
            ".with-sidebar:where(.flex-nowrap)": {
                "flex-wrap": "nowrap",
            },
            ".with-sidebar > .sidebar": {
                "flex-basis": _var("side_width"),
                "flex-grow": 1,
                # A long word or a table does not push the content away
                "min-inline-size": "0",
                "max-inline-size": _var("side_max_width"),
            },
            ".with-sidebar > :not(.sidebar)": {
                "flex-basis": 0,
                "flex-grow": 999,
                "min-inline-size": _var("content_min_width"),
            },
        }
    )

    def __init__(
        self,
        *children: *tuple[AnyChildren, AnyChildren],
        **attrs: Unpack[_WithSidebarAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        return div(
            *_separate(self, "side_width", "content_min_width", "wrap"),
            **_get_attrs(self),
        )


_PICTURE: Final = ":is(img, picture, video, svg, figure, .frame)"


class _HeroAttrs[T: AttrText, N: Literal[None]](_BandAttrs[T, N], total=False):
    side: AnyChildren | N


class Hero(Band):
    """The first part of a page, a :class:`Band` with something at its side.

    Example usage:

        Hero(
            h1("Bread from a wood oven, every morning except Monday"),
            p("We bake at night, so the bread is warm when we open."),
            Cluster(ButtonLink("Order a cake", to="/cakes", kind="primary")),
            side=Card(h3("Thursday"), "Open 6:30 to 17:00"),
        )

    The title says what people get here, because the name is in the bar. ``side`` is one
    component or a text: a few facts, a picture, or a form with two or three fields. It
    is below the rest if there is no place.
    """

    classes = ["box", "band", "hero"]
    styles = style.use(
        lambda theme: {
            # A picture has nearly a half, and the text is in the middle next to it
            f".hero > .with-sidebar:where(:has(> .sidebar > {_PICTURE}))": {
                "align-items": "center",
            },
            f".hero > .with-sidebar > .sidebar:where(:has(> {_PICTURE}))": {
                "flex-basis": f"max({_var('side_width')}, 50% - {_var('gap')})",
            },
            # Facts end with the buttons of the text, and a date stays in one line. Next
            # to the text they are never too wide for it, below it as wide as the page.
            f".hero > .with-sidebar > .sidebar:where(:not(:has(> {_PICTURE})))": {
                "align-self": "flex-end",
                "flex-basis": "max-content",
                "min-inline-size": f"min({_var('side_width')}, 100%)",
                "max-inline-size": (
                    f"max(min(26rem, {_SIDE_PLACE}), "
                    f"({_var('side_width')} - {_SIDE_PLACE}) * 999)"
                ),
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_HeroAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        attrs = _get_band_attrs(self)
        if (side := attrs.pop("side", None)) in (None, ""):
            return div(*self.children, **attrs)
        content = div(*self.children)
        return div(WithSidebar(content, Sidebar(side), side_width="20rem"), **attrs)


class _SwitcherAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    threshold: str | N
    gap: SizeName | str | N
    align: Align | N


class Switcher(_Layout):
    """A component switching between horizontal and vertical layouts.

    All the children are either composed horizontally or vertically
    depending on the width of the viewport.

    Example usage:

        Switcher(
            div(...),
            div(...),
            div(...),
            threshold="30rem",
        )

    They are below each other if the switcher is narrower than ``threshold``, by default
    40rem, or if there are more of them than ``theme.layouts.switcher.limit``.
    """

    classes = ["switcher"]
    styles = style.use(
        lambda theme: {
            **_get_sizes(theme, "gap"),
            ":where(.switcher)": _set(
                gap=theme.sizes.xl, threshold=theme.layouts.switcher.threshold
            ),
            ".switcher": {
                "display": "flex",
                "flex-wrap": "wrap",
                "gap": _var("gap"),
            },
            ".switcher > *": {
                "flex-grow": 1,
                "flex-basis": f"calc(({_var('threshold')} - 100%) * 999)",
                "min-inline-size": "0",
            },
            # A picture is not as high as the text next to it, but has its own ratio
            ":where(.switcher > :where(img, video))": {
                "block-size": "auto",
            },
            (
                ':where(.switcher:not([class^="align-"], [class*=" align-"]) '
                "> :where(img, video))"
            ): {
                "align-self": "flex-start",
            },
            (
                f".switcher>:nth-last-child(n+{theme.layouts.switcher.limit + 1})",
                f".switcher>:nth-last-child(n+{theme.layouts.switcher.limit + 1}) ~ *",
            ): {
                "flex-basis": "100%",
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_SwitcherAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        return div(*_separate(self, "threshold"), **_get_attrs(self))


class _CoverAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    min_height: str | N


def _get_middle(theme: Theme) -> GlobalStyles:
    """Get the rules for a cover where nothing says what is in the middle."""
    if theme.look == "1.6":
        return {}
    named = f"{theme.layouts.cover.element}, header, footer"
    return {
        f":where(.cover:not(:has(> :is({named}))))": _set(middle="auto"),
        ".cover > :is(form, .card):only-child": {
            "align-self": "center",
            "max-inline-size": "100%",
        },
        ".cover > :is(form, .card:has(form)):only-child": {
            "inline-size": "26rem",
        },
    }


class Cover(_Layout):
    """A component which covers the whole viewport, or at least ``min_height``.

    Example usage:

        Cover(Card(h1("Sign in"), form))
        Cover(header(...), h1("Bread"), footer(...))

    An ``h1`` is in the middle, or what ``theme.layouts.cover.element`` says, with the
    others above and below it. Without one, all children are in the middle together.
    One form or card is also in the middle between the sides.
    """

    classes = ["cover"]
    styles = style.use(
        lambda theme: {
            ":where(.cover)": _set(
                min_height=theme.layouts.cover.min_height, middle="0"
            ),
            **_get_middle(theme),
            ".cover": {
                "display": "flex",
                "flex-direction": "column",
                "min-block-size": _var("min_height"),
                "padding": theme.sizes.xl,
            },
            ".cover > *": {
                "margin-block": theme.sizes.xl,
            },
            f".cover > :first-child:not({theme.layouts.cover.element})": {
                "margin-block-start": _var("middle"),
            },
            f".cover > :last-child:not({theme.layouts.cover.element})": {
                "margin-block-end": _var("middle"),
            },
            f".cover > {theme.layouts.cover.element}": {
                "margin-block": "auto",
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_CoverAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class _GridAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    cell_size: str | N
    columns: int | N
    gap: SizeName | str | N


class Grid(_Layout):
    """A component which creates a grid layout.

    Example usage:

        Grid(*cards, columns=3)
        Grid(*numbers, columns=3, cell_size="5rem")

    It has as many columns as there is place for, but not more than ``columns``. None of
    them is narrower than ``cell_size``, by default ``theme.layouts.grid.cell_size``, so
    there are fewer on a phone. With ``columns``, two cards are as wide as three would
    be. Without it, they fill the row.
    """

    classes = ["grid"]
    styles = style.use(
        lambda theme: {
            **_get_sizes(theme, "gap"),
            ":where(.grid)": _set(
                gap=theme.sizes.xl,
                cell_size=theme.layouts.grid.cell_size,
                columns=99,
                empty="auto-fit",
            ),
            f':where(.grid[style*="{_get_name("columns")}:"])': _set(empty="auto-fill"),
            ".grid": {
                "display": "grid",
                "gap": _var("gap"),
                # A cell is at least as wide as with the largest number of columns
                "grid-template-columns": (
                    f"repeat({_var('empty')}, "
                    f"minmax(max(min({_var('cell_size')}, 100%), "
                    f"(100% - ({_var('columns')} - 1) * {_var('gap')}) / "
                    f"{_var('columns')}), 1fr))"
                ),
            },
            # On paper, a wide table does not scroll and would be over the next cell.
            # Here it takes a whole row, and narrow ones stay next to each other.
            "@media print": {
                ".grid:where(:has(table))": {
                    "display": "flex",
                    "flex-wrap": "wrap",
                },
                ":where(.grid > *)": {
                    "flex": f"1 1 {theme.layouts.grid.cell_size}",
                },
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GridAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)


class _ReelAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    item_width: str | N
    gap: SizeName | str | N


class Reel(_Layout):
    """A strip with items next to each other, which scrolls to the side.

    Example usage:

        Reel(*(Card(x) for x in names), item_width="18rem", aria_label="Bikes")

    Without ``item_width``, every item is as wide as its content. The arrows scroll it
    after the key Tab, and ``aria_label`` tells screen readers what is in it.
    """

    classes = ["reel"]
    styles = style.use(
        lambda theme: {
            **_get_sizes(theme, "gap"),
            ":where(.reel)": _set(gap=theme.sizes.l, item_width="auto"),
            ".reel": {
                "display": "flex",
                "gap": _var("gap"),
                "overflow-x": "auto",
                # Otherwise, the frame of an item with the focus would be cut off
                "padding-block": theme.sizes.xxxxs,
            },
            ".reel > *": {
                "flex": f"0 0 {_var('item_width')}",
                "margin": "0",
                "min-inline-size": "0",
                "max-inline-size": "100%",
            },
            # Paper cannot scroll
            "@media print": {
                ".reel": {
                    "flex-wrap": "wrap",
                },
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_ReelAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        attrs = _get_attrs(self)
        named = attrs.get("aria_label") or attrs.get("aria_labelledby")
        if attrs.get("role") is None:
            attrs["role"] = "region" if named else "group"
        if attrs.get("tabindex") is None:
            attrs["tabindex"] = 0
        return div(*_separate(self, "item_width"), **attrs)


class _FrameAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    ratio: str | N


class Frame(_Layout):
    """A component which crops a picture or a video to a ratio, by default 16/9.

    Example usage:

        Frame(img(src="ann.jpg", alt="Ann"), ratio="1/1")
    """

    classes = ["frame"]
    styles = style.use(
        lambda theme: {
            ":where(.frame)": _set(
                ratio=f"{theme.layouts.frame.numerator}/{theme.layouts.frame.denominator}"
            ),
            ".frame": {
                "aspect-ratio": _var("ratio"),
                # A picture can blend with the frame and not with the page
                "isolation": "isolate",
                "overflow": "hidden",
                "display": "flex",
                "justify-content": "center",
                "align-items": "center",
            },
            (".frame > img", ".frame > video"): {
                "inline-size": "100%",
                "block-size": "100%",
                "object-fit": "cover",
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_FrameAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)
