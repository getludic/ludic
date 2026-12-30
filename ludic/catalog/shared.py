"""The look that components of the catalog share with plain elements.

A plain ``table`` in a :class:`ludic.catalog.pages.HtmlPage` looks like
:class:`ludic.catalog.tables.Table`, and so on. Both take their values from here, so a
change of one changes the other too.

This module has no components, because every imported component adds its styles to all
pages.
"""

from collections.abc import Mapping
from dataclasses import fields
from functools import cache
from typing import Any, Literal, cast, get_args

from ludic.base import BaseElement
from ludic.components import _get_list
from ludic.styles.own_layouts import FIXED_TABLES, OWN_LAYOUTS, let_tables_fit
from ludic.styles.themes import Theme
from ludic.styles.types import BaseSize, Color, CSSProperties, GlobalStyles
from ludic.styles.utils import find_shade, get_contrast, is_dark
from ludic.styles.variables import PREFIX, name_value

_FORM_WIDTH = "--_ludic-form-width"
_PRESS = "--_ludic-press"  # The least height of what people press in a compact page
SELECT = 'select:not([multiple], [size]:not([size="1"]))'  # Not a list

type Kind = Literal["info", "success", "warning", "danger"]
type ButtonKind = Literal[
    "primary", "secondary", "info", "success", "warning", "danger"
]
type ButtonSize = Literal["small", "large"]

KINDS: tuple[Kind, ...] = get_args(Kind.__value__)
BUTTON_KINDS: tuple[str, ...] = get_args(ButtonKind.__value__)
BUTTON_SIZES: tuple[str, ...] = get_args(ButtonSize.__value__)


# A message in a row is as high as a badge next to it
BADGE_PADDING = "0.1em 0.6em"


@cache
def _get_fixed(component: type, names: tuple[str, ...]) -> tuple[str, str] | None:
    """Get the value that a class such as ``ButtonPrimary`` always has.

    The second item is the name of the class that can have others.
    """
    for cls in component.__mro__:
        if cls.__module__.startswith("ludic.catalog."):
            for value in vars(cls).get("classes", ()):
                if value in names:
                    return value, cls.__bases__[0].__name__
    return None


def add_classes(
    component: BaseElement, attrs: Mapping[str, Any], **choices: tuple[str, ...]
) -> dict[str, Any]:
    """Get the attributes with classes for values such as ``kind="danger"``."""
    result = {key: value for key, value in attrs.items() if key not in choices}
    for key, names in choices.items():
        value = component.attrs.get(key)
        if value is None:
            continue
        if value not in names:
            raise ValueError(
                f"{type(component).__name__} got {key}={value!r}. "
                f"It can be {', '.join(map(repr, names))} or nothing."
            )
        if (fixed := _get_fixed(type(component), names)) and fixed[0] != value:
            raise ValueError(
                f"{type(component).__name__} got {key}={value!r}, but it is always "
                f"{fixed[0]!r}. Write {fixed[1]}(..., {key}={value!r})."
            )
        result["classes"] = [*_get_list(result.get("classes")), value]
    return result


def get_line(theme: Theme) -> str:
    """Get the border of tables, boxes and other areas."""
    return f"{theme.borders.thin} solid {theme.colors.line}"


def get_heading(theme: Theme, size: BaseSize) -> CSSProperties:
    heading: CSSProperties = {
        "font-size": size,
        "font-family": theme.fonts.secondary,
        "line-height": get_heading_line_height(theme),
        "text-wrap": "balance",
    }
    # Without a value, a reset of the application still decides
    if (weight := theme.headers.weight) is not None:
        heading["font-weight"] = cast(Any, weight)
    if (spacing := theme.headers.letter_spacing) is not None:
        heading["letter-spacing"] = spacing
    return heading


def get_heading_line_height(theme: Theme) -> float | str:
    return theme.headers.line_height or f"calc({theme.line_height} * 0.8)"


def get_quiet_text(theme: Theme, percent: int) -> str:
    """Get the color of the text mixed with the one of the page."""
    text, background = theme.colors.text, theme.colors.background
    return f"color-mix(in srgb, {text} {percent}%, {background})"


# A phone whose letters are twice as large. No window with letters of the usual size
# is so narrow, and an application that changes the size of ``html`` changes nothing.
LARGE_TEXTS = "@media (max-width: 17rem)"
PAIRS = ":where(dl:not(.cluster, :has(> div)))"


def get_side(size: str) -> str:
    """Get the space at the sides, which leaves room for very large letters."""
    return f"min({size}, var(--_ludic-most-side, 100vw))"


def get_edge(theme: Theme) -> str:
    """Get the space at the edges, so that a background goes over the whole window."""
    return f"max({get_side(theme.sizes.xxl)}, (100% - {theme.page_width}) / 2)"


def get_control_size(theme: Theme) -> str:
    """Get the height of fields and buttons, which a finger can hit."""
    return f"max({theme.sizes.xxxxl}, 2.75rem)"


def is_visible(color: str, background: str) -> bool:
    """Check that an area can be told from the page without a border."""
    try:
        return get_contrast(color, background) >= 3
    except ValueError:  # Not a hex code
        return False


def get_accent(theme: Theme, kind: Kind | Literal["primary"] = "primary") -> str:
    """Get the color of checkboxes, radio buttons and bars.

    It is the given one, or its shade for texts if it could not be seen on the page.
    """
    color: Color = getattr(theme.colors, kind)
    areas = (theme.colors.background, theme.colors.card, theme.colors.surface)
    if not all(is_visible(color, area) for area in areas):
        color = color.text
    return cast(str, name_value(theme, f"accent-{kind}", color))


def get_button(theme: Theme) -> CSSProperties:
    background = name_value(
        theme,
        "buttons-background-color",
        theme.buttons.background_color or theme.colors.card,
    )
    color = name_value(
        theme, "buttons-color", theme.buttons.color or theme.colors.black
    )
    border: str = f"color-mix(in srgb, {color} 40%, {background})"
    if is_visible(background, theme.colors.background):
        border = background
    border = name_value(theme, "buttons-border-color", border)
    return {
        "display": "inline-block",
        "text-decoration": "none",
        "background-color": background,
        "color": color,
        # As high as a field. The height is not set, so a long text can have more lines.
        "padding": (
            f"calc(({get_control_size(theme)} - {theme.line_height} * 1em) / 2 "
            f"- {theme.borders.thin} + var(--_ludic-button, 0px)) {theme.sizes.s}"
        ),
        "border": f"{theme.borders.thin} solid {border}",
        "border-radius": theme.rounding.normal,
        "font-size": "1em",
        "font-weight": "500",
        "transition": "0.1s filter linear, 0.1s -webkit-filter linear",
    }


def get_kind_area(theme: Theme, kind: Kind) -> Any:
    """Get the light background of a kind, for a text in the color of the page."""
    color = getattr(theme.colors, kind)
    area = color.lighten(1)
    if theme.color_scheme == "dark":  # Its light colors are the brightest ones
        area = f"color-mix(in srgb, {color} 18%, {theme.colors.background})"
    return name_value(theme, f"messages-title-{kind}", area)


def get_filled_button(color: Color) -> CSSProperties:
    return {
        "color": color.readable(),
        "background-color": color,
        "border-color": color,
    }


def get_primary_button(theme: Theme) -> CSSProperties:
    """Get the colors of a button whose edge is seen also if they are very light."""
    primary = theme.colors.primary
    line = get_edge_of(theme, "buttons-primary-line", primary)
    return {**get_filled_button(primary), "border-color": line}


def get_edge_of(theme: Theme, name: str, color: Color) -> Any:
    """Get the nearest shade of the color for a line that is seen on a page."""
    areas = (theme.colors.background, theme.colors.card, theme.colors.surface)
    try:
        color = Color(find_shade(color, areas, is_dark(areas[0]), contrast=3))
    except ValueError:  # Not a hex code
        pass
    return name_value(theme, name, color)


def get_active_button() -> CSSProperties:
    return {
        # Darken only the background, a filter would also dim the text
        "background-image": "linear-gradient(rgb(0 0 0 / 10%), rgb(0 0 0 / 10%))",
        "text-decoration": "none",
    }


def get_disabled_button() -> CSSProperties:
    # Some browsers have an opacity of their own for fields, which would be added
    return {"filter": "opacity(50%)", "opacity": "1"}


def get_printed_button() -> CSSProperties:
    """Get a button for paper, which has no backgrounds, so light letters are pale."""
    return {"color": "#000", "background": "none", "border-color": "#000"}


def get_label(theme: Theme) -> CSSProperties:
    return {
        "display": "block",
        "font-weight": "bold",
        "margin-block-end": theme.sizes.xxs,
    }


def get_field(theme: Theme) -> CSSProperties:
    colors, line = theme.colors, theme.colors.line
    border = colors.surface.darken(2) if line.is_computed else line
    # Only the border shows where the field is
    border = get_edge_of(theme, "field-line", border)
    return {
        "inline-size": "100%",
        "padding": f"{theme.sizes.xxxxs} {theme.sizes.xs}",
        "border": f"{theme.borders.thin} solid {border}",
        "border-radius": theme.rounding.normal,
        "box-sizing": "border-box",
        "font-size": "1em",
        "transition": "all 0.3s ease-in-out",
        "background-color": theme.colors.card,
    }


def get_form_width(theme: Theme) -> str:
    if theme.style_plain_elements:
        return f"var({_FORM_WIDTH}, {theme.measure})"
    return theme.measure


def get_checkbox(theme: Theme) -> CSSProperties:
    size = name_value(theme, "checkbox", theme.sizes.m)  # Also in a compact page
    return {"height": size, "width": size}


def get_checkbox_margin(theme: Theme) -> str:
    return f"calc((1lh - {get_checkbox(theme)['height']}) / 2)"


def get_placeholder(theme: Theme) -> CSSProperties:
    # The gray of Chrome. Safari has a pale one, and Firefox an opacity for any color.
    paper = theme.colors.card
    is_gray = theme.color_scheme == "light"
    if paper.palette is not None:  # A text, which is always a hex code
        is_gray = get_contrast("#757575", paper) >= 4.5
    color = "#757575" if is_gray else get_quiet_text(theme, 80)
    return {"color": name_value(theme, "placeholder-color", color), "opacity": "1"}


def get_fields(theme: Theme, parent: str = "") -> GlobalStyles:
    """Get the rules of fields, for plain ones or for those in a component.

    Only the look of the component is as strong as its class. Any rule of the
    application wins over the others.
    """
    fields, one_line = f"{parent}{_FIELDS}", f"{parent}:where({SELECT})"
    half = "linear-gradient({}45deg, transparent 50%, currentcolor 50%)"
    height = get_control_size(theme)
    # Safari draws an arrow of its own, in a field with other corners
    arrow: Any = {  # The types of the properties do not know the size
        "height": height,
        "appearance": "none",
        "padding-inline-end": "2.2em",
        "background-image": f"{half.format('')}, {half.format('-')}",
        "background-position": "right 1.15em center, right 0.8em center",
        "background-size": "0.36em 0.36em",
        "background-repeat": "no-repeat",
    }
    color: Any = {f"{parent}:where([type=color])": {"min-inline-size": "5em"}}
    return {
        fields: get_field(theme),
        **({} if theme.look == "1.6" else color),
        f":where({parent}textarea)": {"resize": "vertical"},
        f"{parent}:where(input){_FIELDS}": {"height": height},
        one_line: arrow,
        f"{one_line}:where(:dir(rtl))": {"background-position": "0.8em, 1.15em"},
        # Without gradients, so without the arrow
        "@media (forced-colors: active)": {one_line: {"appearance": "auto"}},
        f":where({fields})::placeholder": get_placeholder(theme),
        # Not only another color, because the one of the application can be red too
        f"{fields}:where([aria-invalid=true])": {
            "border-color": theme.colors.danger,
            "box-shadow": f"inset 0 0 0 2px {theme.colors.danger}",
            "background-color": (
                f"color-mix(in srgb, {theme.colors.danger} 8%, {theme.colors.card})"
            ),
        },
        f"{fields}:where([aria-invalid=true])::placeholder": {
            "color": get_quiet_text(theme, 90),
        },
        f":where({fields}:disabled)": get_disabled_button(),
        # Safari does not count a date as ``:focus-visible``
        f"{fields}:where(:focus-visible, input:focus)": {
            "outline": f"{theme.borders.thin} solid {theme.colors.text}",
            "outline-offset": "0",
            "border-color": theme.colors.text,
        },
    }


def get_kind_text(theme: Theme, kind: str) -> CSSProperties:
    """Get the color of a text such as the error of a field, readable on every area."""
    own: Color = getattr(theme.colors, kind)
    # The own color of danger is not readable on every background
    color = f"color-mix(in srgb, {own} 60%, {theme.colors.black})"
    if own.palette is not None:  # Its shade for texts is
        color = own.text
    name = "error-color" if kind == "danger" else f"{kind}-color"
    return {"color": name_value(theme, name, color)}


def get_error(theme: Theme) -> CSSProperties:
    return get_kind_text(theme, "danger")


def get_focus(theme: Theme) -> CSSProperties:
    # Not the color of the text, which is white in a button on a white page. On a dark
    # area, nobody would see it without a light one around.
    ring = f"calc(2 * {theme.borders.thin} + {theme.borders.normal})"
    return {
        "outline": f"{theme.borders.normal} solid {theme.colors.text}",
        "outline-offset": theme.borders.thin,
        "box-shadow": f"0 0 0 {ring} {theme.colors.background}",
    }


def get_tables(theme: Theme, parent: str = "") -> GlobalStyles:
    """Get the rules of tables, for plain ones or for those in a component."""
    is_old = theme.look == "1.6"
    cells = f"{parent}:where(td, th)"
    return {
        f"{parent}:where(table)": {
            "inline-size": "100%",
            "border-collapse": "collapse",
            "font-variant-numeric": "tabular-nums",
            "text-wrap": "wrap",  # Faster in Safari with thousands of rows
        },
        f"{parent}:where(th, td)": {
            "border-block-end": get_line(theme),
            "padding": f"{theme.sizes.xxs} {theme.sizes.xxxs}",
            "vertical-align": "top" if is_old else "baseline",
        },
        f"{parent}:where(thead) > * > :where(th, td)": {
            "border-block-end-color": theme.colors.text,
            "font-size": "0.9em",
        },
        # A heading for the rows below it, and not a cell next to them
        f"{parent}:where(th[scope=rowgroup]:not([rowspan]))": {
            "border-block-end-color": theme.colors.text,
            "padding-block-start": theme.sizes.l,
        },
        # Any other rule about the side is stronger
        f":where({parent}:is(th, td))": {"text-align": "start"},
        # The texts of a row stand on one line, also with the one of a button. The line
        # goes through the middle of a picture, and not below it, and is the first one
        # of a large field.
        **(
            {}
            if is_old
            else {
                f":where({cells} img)": {"vertical-align": "middle"},
                f":where({cells} textarea)": {"vertical-align": "top"},
            }
        ),
    }


# Where a quote is as large as the text around it. Headings of compact pages are small
SMALL_QUOTE = ":where(.card, li, td, .compact)"


def get_quote(theme: Theme) -> CSSProperties:
    return {
        "font-family": theme.fonts.secondary,
        "max-inline-size": f"min({theme.measure}, 54ch)",
        "font-size": "1.15em",
        "line-height": f"calc({theme.line_height} * 0.93)",
        "text-wrap": "pretty",
    }


def get_code(theme: Theme) -> CSSProperties:
    return {
        "background-color": theme.colors.surface,
        "color": theme.colors.primary.darken(1),
        "padding": f"{theme.sizes.xxxxs * 0.3} {theme.sizes.xxxxs}",
        "border-radius": theme.rounding.normal,
        "font-size": "0.9em",
    }


def get_code_block(theme: Theme) -> CSSProperties:
    return {
        "color": theme.code.color,
        "border": (
            f"{theme.borders.thin} solid {theme.code.background_color.darken(1)}"
        ),
        "border-radius": theme.rounding.more,
        "background-color": theme.code.background_color,
        "padding-block": theme.sizes.m,
        "padding-inline": theme.sizes.l,
        "font-size": theme.code.font_size,
    }


# The elements of a text and the components with the same space. The other components,
# such as cards, can be in a row whose styles are in a file of the application, where
# nobody finds them.
_HEADINGS = "h1, h2, h3, h4, h5, h6"
_TEXTS = (
    f"{_HEADINGS}, p, ul, ol, dl, table, blockquote, figure, pre, form, fieldset, "
    "details, hr, address"
)
_WIDE_COMPONENTS = (
    ".table, .message, .tabs, .cluster, .grid, .reel, .switcher, .stack, .with-sidebar"
)
# The layouts of the catalog leave the space inside of their children to them
_LAYOUTS = (
    ".stack, .box, .center, .cover, .cluster, .grid, .reel, .switcher, .with-sidebar, "
    ".sidebar, .card, .message, .message > *, .tabs, .tab-panel"
)
# Both classes, because applications often have their own ``.band``
BAND = ".box.band"
PAGE = ":where(body, body > main)"
_SECTION = "section:not([class])"
# What a page is made of. One with a class can be a component of the application.
_CONTAINER = (
    f":where(main, {BAND}, "
    ":where(header, footer, section, article, aside, div):not([class]))"
)
# Often a place for htmx. One with a class or a style can be a picture, such as a line.
EMPTY = ":where(:where(p, output, div:not([class], [style])):empty)"


def _get_page_space(theme: Theme) -> Any:
    """Get the space around the page.

    Either the body has it, or what is directly in it, which knows it from the variables
    of the body. A page of layouts from the catalog has its own space around, and a
    component of the application takes care of what is in it.
    """
    side = get_side(theme.sizes.xxl)
    in_space = {
        "--_ludic-center": "0px",
        "--_ludic-navbar": "var(--_ludic-to-edge)",
    }
    of_body = {
        "padding": "var(--_ludic-main-space)",
        "max-inline-size": "var(--_ludic-limit)",
        "--_ludic-space": "0px",
        "--_ludic-body-gap": theme.sizes.xl,
        **in_space,
    }
    of_part = {
        "padding": "var(--_ludic-space, var(--_ludic-around))",
        "--_ludic-part-limit": "var(--_ludic-limit)",
        **in_space,
    }
    rows = (
        ".cluster, .grid, .reel, .switcher, .card, .message, .tabs, .table, "
        ".form-field, .quote, .stat"
    )
    containers = "main, header, footer, nav, section, article, aside, div, script"
    # An element with another class takes care of what is in it
    in_component = "body [class]:not(main, header, footer, .stack, .box.band) *"
    return {
        ":where(body)": {
            "margin-inline": "auto",
            "--_ludic-around": f"{theme.sizes.m} {get_edge(theme)}",
            "--_ludic-main-space": f"{theme.sizes.xxl} {side} {theme.sizes.xxxxl}",
            "--_ludic-limit": f"calc({theme.page_width} + 2 * {side})",
            "--_ludic-to-edge": f"calc(-1 * {theme.sizes.l}) calc(-1 * {side}) 0",
        },
        # The largest width and not a space, so that the application can set another one
        # without a second space at the edges
        ":where(body > main, body > .with-sidebar)": {
            "margin-inline": "auto",
            "--_ludic-around": "var(--_ludic-main-space)",
            "max-inline-size": "var(--_ludic-part-limit, none)",
        },
        # A text and these rows have no space of their own at the edges of a page.
        # The parent comes first: browsers look at one thing after another, and with
        # a list of 3,000 rows, they would answer ``:has`` for every element in it.
        f":where(body:has(> :where({rows})), body:not(:has(*), :empty))": of_body,
        # One rule for both: every question with ``:has`` makes long lists slower
        (
            ":where(body > :not(ul, ol, dialog)):where(:has(:not("
            f":where({containers}):not({rows}, .with-sidebar), {in_component})))"
        ): of_part,
        # A menu next to the page, so a bar above both goes over the whole width
        ":where(body > .with-sidebar):where(:not(:has(> :is(.center, .cover))))": (
            of_part
        ),
        # The frame of an administration whose content has a space of its own, without
        # a text next to the frame
        (
            ":where(body, body > *):where(:has(.with-sidebar > "
            ":where(.center, .cover))):where(:not(:has(> :where(h1, h2, p))))"
        ): {
            "padding": "0",
            "max-inline-size": "none",
            "--_ludic-part-limit": "initial",
            "--_ludic-space": "initial",
            "--_ludic-center": "initial",
            "--_ludic-navbar": "initial",
        },
        # A text directly in the body. The elements are named, because one of another
        # library, such as for messages, is no text of the page.
        (
            f":where(body:has(> :where({_TEXTS}, a, b, button, code, em, i, img, "
            "input, label, meter, progress, select, small, span, strong, svg, "
            "textarea)))"
        ): of_body,
        (
            ":where(body > *):where(main, header, footer, :where(section, div)"
            ":not([class])):where(:not(:has([class]), :empty))"
        ): of_part,
        ":where([class]:not(html, body, main, .stack)) :where(.center)": {
            "--_ludic-center": "initial"
        },
        # Center has its own space at the sides, and above and below as ``main``
        (
            ":where(body > .center, main > .center:first-child:last-child)"
            ":where(:not(:has(> .cover)))"
        ): {
            "padding-block": f"var(--_ludic-space, {theme.sizes.xxl})",
        },
    }


def _get_spaces(theme: Theme) -> GlobalStyles:
    """Get the space between elements, the same as in ``Stack``.

    The later rule wins, so the general ones are first and the exceptions after them.
    """
    gap, small_gap = theme.sizes.xl, theme.sizes.xxs
    part_gap = theme.sizes.xxxl * 1.25
    no_gap: Any = {"--_ludic-plain-gap": "0px", "--_ludic-part-gap": "0px"}
    below: Any = {"--_ludic-below": theme.sizes.m}
    plain = ":where(section, div):not([class])"
    foreign = f"[class]:not({_LAYOUTS}, .btn, .table)"
    return {
        # What is in a plain container has a space above it, but not the value of a name
        f"{_CONTAINER} > :where(* + :not(dt, dd))": {
            "margin-block-start": f"var(--_ludic-plain-gap, {gap})",
        },
        ":where(body > * + *)": {"margin-block-start": "var(--_ludic-body-gap, 0)"},
        # In the first line, the space of the next buttons would move all of them down.
        # Something is left for a second line.
        (
            f"{_CONTAINER} > :where(button, .btn) + "
            ":where(button, .btn):where(:not(:not(button, .btn) ~ *))"
        ): {
            "margin-block-start": (
                f"min({small_gap}, var(--_ludic-plain-gap, {small_gap}))"
            ),
        },
        # These layouts have a space only between larger parts
        (
            ":where(.box, .center, .sidebar, .tab-panel, .message > .content) > "
            f":where(* + :where(div, article, aside, nav, {_SECTION}, meter, "
            "progress), div + *)"
        ): {
            "margin-block-start": gap,
        },
        # The same in a form, unless it is a row
        (
            ":where(fieldset) > :where(*) + :where(*)",
            ":where(form:not(nav *)) > :where(*) + :where(*)",
        ): {
            "margin-block-start": f"var(--_ludic-form-gap, {gap})",
        },
        # A text has it in every parent, also in one with a class
        f":where(* + :where({_TEXTS}, {_WIDE_COMPONENTS}))": {
            "margin-block-start": gap,
        },
        (
            f":where({_TEXTS}, {_WIDE_COMPONENTS}) + "
            ":where(:not(a:not(.btn), span, small))"
        ): {
            "margin-block-start": gap,
        },
        ":where(* + :where(p, ul, ol, dl))": {"margin-block-start": theme.sizes.m},
        # Much more before a heading than after it, so it belongs to its text
        ":where(* + h2)": {"margin-block-start": part_gap},
        ":where(* + h3)": {"margin-block-start": theme.sizes.xxl},
        # A section is a part of the page, whatever is before and after it
        f"{_CONTAINER} > :where({_SECTION} + *, * + {_SECTION})": {
            "margin-block-start": f"max({gap}, var(--_ludic-part-gap, {part_gap}))",
        },
        f"{_CONTAINER} > :where({_SECTION} + {plain}, {plain} + {_SECTION})": {
            "margin-block-start": f"var(--_ludic-part-gap, {part_gap})",
        },
        # But one with a class of the application can be a dialog over the page or have
        # a background, so its place is not changed
        (
            f":where(header, nav, meter, progress, {foreign}) + "
            f":where(:not(body) > {_SECTION})",
            f":where(:not(body) > {_SECTION}) + :where({foreign})",
        ): {
            "margin-block-start": f"var(--_ludic-plain-gap, {gap})",
        },
        # The parts of a page touch each other, and so does a section with a class,
        # because it can have a background from edge to edge
        (
            ":where(main, header, footer, nav, section, article, aside, dialog, "
            "script, style, template, body > div:not([class])) + "
            ":where(main, header, footer, section[class])"
        ): {
            "margin-block-start": "0",
        },
        # A component of the application takes care of the space in it
        f":where([class]:not(html, body, main, {_LAYOUTS}) > *)": no_gap,
        f":where({_HEADINGS}) + :where(*)": {"margin-block-start": theme.sizes.xs},
        ":where(h1, h2) + :where(*)": {"margin-block-start": theme.sizes.m},
        # The same space again, for an area whose margin the application changes
        (
            f":where({_HEADINGS}):where(:has(+ :where(section, article, div, table, "
            "form, fieldset, figure, pre, details, ul, ol, dl)))"
        ): {
            "margin-block-end": f"var(--_ludic-below, {theme.sizes.xs})",
        },
        ":where(h1, h2)": below,
        # An inline element cannot have the space, so the one before it has it
        (
            f":where({_TEXTS}):where(:has(+ a:not(.btn), + span, + small))",
            f":where({_WIDE_COMPONENTS}, .form-field, .card, .stat, .quote, .box)"
            ":where(:has(+ a:not(.btn), + span, + small))",
        ): {
            "margin-block-end": theme.sizes.m,
        },
        # Not here: these have a smaller space, none, or a layout of their own
        (
            ":where(li, dt, dd, td, th, label, nav, .cover, .form-field, .quote, "
            ".code-block, .with-anchor, .table-of-contents, .switcher, .with-sidebar, "
            ".navbar-content, .frame) > :where(*)"
        ): {
            "margin-block": "0",
        },
        ":where(dialog)": {"margin-block": "0"},
        ":where(li) > :where(* + *)": {"margin-block-start": small_gap},
        # A band has the same space on both sides, but none at the edges of the page
        f"{PAGE} > :where(* + {BAND}, {BAND} + *)": {
            "margin-block-start": part_gap,
        },
        f"{PAGE} > :where({BAND} + {BAND}, header + {BAND}, {BAND} + footer)": {
            "margin-block-start": "0",
        },
        f"{PAGE}:where(:has(> {BAND}:first-child))": {
            "padding-block-start": "0",
        },
        f"{PAGE}:where(:has(> {BAND}:nth-last-child(1 of :not(script))))": {
            "padding-block-end": "0",
        },
        # Below each other, they are a list of questions. In a row, there is no line.
        # It is where most people write their own one, which then replaces it.
        f"{_DETAILS}:where(:has(+ details:not([class])))": {
            "padding-block-end": theme.sizes.xxxs,
            "border-block-end": get_line(theme),
        },
        f"{_DETAILS}:where(details:not([class]) + *)": {
            "margin-block-start": theme.sizes.xxxs,
        },
        (
            ":where(figure:not([class])) > :where(figcaption)",
            _QUOTE_SOURCE,
            ":where(details:not([class])) > :where(summary) + :where(*)",
        ): {
            "margin-block-start": small_gap,
        },
        f"{_PAGE_FOOTER} :where(p + p)": {
            "margin-block-start": theme.sizes.xxxxs,
        },
    }


# The last paragraph of a plain quote. ``Quote`` has an attribute for its source
_QUOTE_SOURCE = (
    ":where(blockquote) > "
    ":where(footer, cite, :where(:not(.quote) > *) > * + p:last-child)"
)
_DETAILS = ":where(:not(.cluster, .grid, .reel, .switcher) > details:not([class]))"
_BUTTON_TYPES = "[type=submit], [type=reset], [type=button]"
_BUTTONS = (
    f":where(button, input:where({_BUTTON_TYPES}))"
    ":where(:not(.btn, .copy-button, .color-scheme-toggle))"
)
# A form whose answers have a name needs one for the Enter key, which nobody sees
_NOBODY_SEES = '[hidden], [aria-hidden=true], [tabindex="-1"]'
_UNSEEN = f":where([type=hidden], [hidden], button:where({_NOBODY_SEES}))"
# Nothing above them is seen, so there is no space after them
UNSEEN_START = f"{_UNSEEN}:where(:not(:not({_UNSEEN}) ~ *))"
# The first button that sends a form, which is the one thing to do there. It is after
# something else, in any layout, so a button alone, such as to delete something, is
# quiet, and so is each in a form with ``ButtonPrimary``. One with a name is an answer,
# often one of several. If more parts of a form have one, only the last part does, or
# the form itself. A form in a list, a table or a menu is not what the page is for.
# It has no last parenthesis, so that each use can add to the list. The list is in every
# page many times, so it leaves out what already follows from the button itself.
_SENDS = f":is([type=submit], button:not([type])):not({_NOBODY_SEES}"
_IN_ROW = "[name], td *, th *, li *"
_BEFORE = "form:not(nav *) :not(button, [type=hidden])"
SUBMIT = (
    f":where({_SENDS})):where({_BEFORE} ~ *, {_BEFORE} ~ * *)"
    f":where(:not({_IN_ROW}, {_SENDS}) ~ *, form {_SENDS}, [name]) ~ * *, "
    f"form:has(.btn.primary) *, "
    f"form :has(~ {_SENDS}, [name]), ~ * {_SENDS}, {_IN_ROW})) *))"
)
_CHOICES = ":where(input:where([type=checkbox], [type=radio]))"
# A line with one of them
_CHOICE = f":where(p, div, label):where(:has(> {_CHOICES}, > label > {_CHOICES}))"
_FIELDS = (
    ":where(input:not([type=checkbox], [type=radio], [type=range], [type=image], "
    f"{_BUTTON_TYPES}), select, textarea)"
)
# A form with one field without a label and a button after it, such as to search. In a
# cell of a table, the field would be too narrow.
_FIELD = ":not(button, [type=hidden], [type=submit])"
_ROW_FORM = (
    ":where(form:not(.form, nav *, td *, :has(> :not(input, select, button), "
    f"> [type=checkbox], > [type=radio], > {_FIELD} ~ {_FIELD}))"
    f":has(> {_FIELD} ~ :where(button, [type=submit])))"
)
# A form with nothing but a button, such as to delete something
_ACTIONS = (
    ":where(form:not(.form, :has(> :not(button, input[type=hidden]))))"
    ":where(:has(> button))"
)
# Something to click, also with the form that a button needs to change something
_BUTTON_FORM = "form:not(:has(> :not(button, .btn, [type=hidden])))"
BUTTONS = f"button, .btn, {_BUTTON_FORM}"
_TO_PRESS = (
    "button, .btn, summary, .tab-label, .form-field .choice-field > label, "
    ":is(.cluster, .stack, .navbar-content) > a"
)
# Values that the types of the properties do not know
_INHERIT: Any = "inherit"
_BELOW_BASELINE: Any = "-0.25em"


def get_field_row(row: str, field: str) -> Any:
    """Get the rules of a row with fields: all is on the line of their texts.

    A field has its label above it and its error below it. Its last line is the one with
    the input, because the error has none with ``contain``. As a block, a date or a
    number would have the line of its icon.
    """
    return {
        row: {"align-items": "last baseline"},
        f"{field} > .form-error": {"contain": "layout"},
        f":is({field}, {row} > label) > {_FIELDS}:not([hidden])": {
            "display": "inline-block",
        },
        f"{field} > label + :is({_FIELDS}, [type=range])": {"margin-block-start": 0},
        # These have no text on a line of their own
        f"{field} > :is(textarea, [type=range], [type=color], [type=file])": {
            "vertical-align": "middle",
        },
    }


def _get_forms(theme: Theme) -> Any:
    """Get the rules of fields, their labels and the forms around them."""
    small_gap = theme.sizes.xxs
    return {
        # Browsers have another font for these, everything else inherits it.
        ":where(button, input, select, textarea, optgroup)": {
            "font-family": "inherit",
            "font-size": "inherit",
            "line-height": _INHERIT,
            "color": theme.colors.text,
        },
        # In a form that is a row
        _ROW_FORM: {"display": "flex", "gap": small_gap, "--_ludic-form-gap": "0"},
        # A letter is wider in bold and smaller in a field, so the form computes one
        # width for everything in it. ``--ludic-measure: 100%`` changes it for one form.
        f"@property {_FORM_WIDTH}": {
            "syntax": "'<length-percentage>'",
            "inherits": "true",
            "initial-value": "100%",
        },
        ":where(form, .form-field:not(form *))": {
            _FORM_WIDTH: theme.measure,
        },
        (
            f":where(label) + {_FIELDS}",
            f"{_CHOICES} + :where(label)",
            ":where(fieldset) > :where(legend) + :where(*)",
            ":where(form) > :where(input[type=hidden]) + :where(*)",
            f":where(form) > {UNSEEN_START} + :where(*)",
        ): {
            "margin-block-start": "0",
        },
        (
            f":where(label) > {_FIELDS}",
            f":where(label, br) + {_CHOICES}",
            f":where({_FIELDS}, label:has(> {_FIELDS})) + :where(p, small, span)",
            (
                ":where(form, fieldset, :where(form, fieldset) > div) > "
                f"{_CHOICE} + {_CHOICE}"
            ),
        ): {
            "margin-block-start": small_gap,
        },
        ":where(form) :where(fieldset, label, button, .btn)": {
            "max-inline-size": f"var({_FORM_WIDTH})",
        },
        # A row of fields ends where a single one does, but not one that searches
        (
            ":where(form:not([method=get]) :is(.grid, .switcher))"
            ":where(:has(> .form-field, > label))"
        ): {
            "max-inline-size": f"var({_FORM_WIDTH})",
            "--_ludic-threshold": f"min({theme.layouts.switcher.threshold}, 30rem)",
        },
        # The button next to a field keeps its size, also in a row of the application
        f":where(form) > {_FIELDS}": {
            "flex-shrink": 9999,
        },
        f":where(label:not([class], :has(> {_CHOICES}), {_CHOICES} + label, nav *))": (
            get_label(theme)
        ),
        # The space is between the text and the field, and nothing is after the field
        f":where(label:not([class]):has(> {_FIELDS}))": {
            "margin-block-end": "0",
        },
        f":where(label:has(> {_CHOICES}):not(.form-field *))": {
            "display": "inline-block",
            "margin-inline-end": theme.sizes.m,
        },
        ":where(:focus-visible)": get_focus(theme),
        **get_fields(theme),
        # A block, so that nothing is next to it, such as a choice
        f":where(form {_FIELDS})": {
            "display": "block",
            "max-inline-size": f"var({_FORM_WIDTH})",
        },
        f":where(nav {_FIELDS}, td > select)": {
            "display": "inline-block",
            "inline-size": "auto",
        },
        (
            ":where(:where([aria-invalid=true], label:has(> [aria-invalid=true]))"
            " + :where(p, small, span))"
        ): {
            "display": "block",
            **get_error(theme),
        },
        ":where(fieldset)": {
            "padding": f"{theme.sizes.m} {get_side(theme.sizes.m)}",
            "border": get_line(theme),
            "border-radius": theme.rounding.more,
        },
        ":where(legend)": {
            "padding-inline": theme.sizes.xxxxs,
            "font-weight": "bold",
        },
        ":where(.card fieldset)": {"padding": "0", "border": "none"},
        ":where(.card legend)": {
            **get_heading(theme, theme.headers.h4.size * 1.15),
            "padding": "0",
            "margin-block-end": theme.sizes.xs,
        },
    }


# The names of the states of ``meter`` in Chrome and Safari, and in Firefox
_STATES: Any = (
    ("primary", "optimum", "optimum"),
    ("warning", "suboptimum", "sub-optimum"),
    ("danger", "even-less-good", "sub-sub-optimum"),
)


def _get_bars(theme: Theme) -> Any:
    """Get the rules of ``meter`` and ``progress``."""
    line = "color-mix(in srgb, currentcolor {}%, transparent)"
    rules: Any = {
        ":where(meter, progress[value])": {
            "display": "block",
            "appearance": "none",
            "inline-size": "100%",
            "min-inline-size": "5em",
            "block-size": "0.75em",
            "border": f"{theme.borders.thin} solid {line.format(60)}",
            "border-radius": theme.rounding.normal,
            "background": line.format(10),
            "overflow": "hidden",
            "print-color-adjust": "exact",
        },
        # Next to a text
        ":where(p, label, span, .cluster) > :where(meter, progress)": {
            "display": "inline-block",
            "inline-size": "8em",
            "vertical-align": "baseline",
        },
        # Chrome has a space above and below the bar of ``meter``
        "::-webkit-meter-bar": {"all": "unset", "grid-row": "1 / -1"},
        "::-webkit-progress-bar": {"background": "none"},
        # Most of the color is the one of the text there
        ":where(.box.invert)": {"--_ludic-bar": "30%"},
    }
    # Every name has its own rule, because browsers skip one with an unknown name
    for kind, chrome, firefox in _STATES:
        color = f"{get_accent(theme, kind)} var(--_ludic-bar, 100%)"
        rule = {"background": f"color-mix(in srgb, {color}, currentcolor)"}
        rules[f"::-webkit-meter-{chrome}-value"] = rule
        rules[f":where(:-moz-meter-{firefox})::-moz-meter-bar"] = rule
        if kind == "primary":
            rules["::-webkit-progress-value"] = rules["::-moz-progress-bar"] = rule
    return rules


def _get_buttons(theme: Theme) -> GlobalStyles:
    """Get the rules of buttons and the space next to them."""
    small_gap = theme.sizes.xxs
    return {
        _BUTTONS: {**get_button(theme), "cursor": "pointer"},
        f"{_BUTTONS}{SUBMIT}": get_primary_button(theme),
        f"{_BUTTONS}:where(:hover, :focus)": get_active_button(),
        f"{_BUTTONS}:where(:disabled)": {
            **get_disabled_button(),
            "cursor": "default",
        },
        _ACTIONS: {
            "display": "inline-block",
        },
        f"{_ACTIONS}:where(:has(+ *))": {
            "margin-inline-end": small_gap,
        },
        # After the first one, because the next one can be on another line
        (
            f":where(a, span, button):has(+ :where({_BUTTONS}, .btn))",
            ":where(button):has(+ :where(a, form))",
        ): {
            "margin-inline-end": f"var(--_ludic-form-gap, {small_gap})",
        },
    }


def _get_text_elements(theme: Theme) -> GlobalStyles:
    """Get the rules of quotes, code, definitions and other parts of a text."""
    return {
        ":where(h1 + p)": {"font-size": "1.2em"},
        ':where(a[href^="tel:"])': {"white-space": "nowrap"},
        ":where(blockquote:not([class]))": get_quote(theme),
        f"{SMALL_QUOTE} :where(blockquote:not([class]))": {"font-size": "1em"},
        _QUOTE_SOURCE: {
            "color": theme.colors.text.lighten(1),
            "font-family": theme.fonts.primary,
            "font-size": "0.85em",
        },
        ":where(code, kbd, samp):where(:not(pre *))": get_code(theme),
        ":where(pre:not(.code-block > *))": get_code_block(theme),
        ":where(mark)": {
            "background-color": theme.colors.mark,
            "color": theme.colors.mark.readable(),
            "padding-inline": "0.2em",
        },
        # A name and its value are next to each other. Both get the same part of the
        # free place until one has enough, so a long name leaves half of it to a long
        # value. A share of the list, such as 50%, would be too little if the list is
        # only as wide as its content. What is left goes to the value, because only
        # ``auto`` grows. The least width is 0, otherwise a bar or a field there takes
        # its own part first.
        PAIRS: {
            "display": "grid",
            "grid-template-columns": "fit-content(100%) minmax(0, auto)",
            "gap": f"{theme.sizes.xxxs} {theme.sizes.l}",
        },
        # A long word does not make them wider than a phone. Not in every heading: next
        # to a long text in a row, it would be cut although there is place for it.
        f":where(dt, dd, .card > :where({_HEADINGS})):where(:not(td *, th *))": {
            "overflow-wrap": "anywhere",
        },
        ":where(dd + dd)": {
            "grid-column": "2",
        },
        ":where(hr)": {
            "border": "none",
            "border-block-start": get_line(theme),
        },
        ":where(address)": {
            "font-style": "normal",
        },
        ":where(summary)": {
            "cursor": "pointer",
            "font-weight": "bold",
        },
    }


# A menu with a class of the application elsewhere can be a list at the side
_NAV = (
    ":where(nav:where(:not([class]), header *, body > *)"
    ":not(.navigation, .table-of-contents))"
)
_HEADER = ":where(header, header > div):where(:has(> :first-child + nav:last-child))"
_PAGE_FOOTER = ":where(body > footer, body > div:not([class]) > footer)"


def _get_menus(theme: Theme) -> GlobalStyles:
    """Get the rules of menus, and of the header and the footer of a page."""
    row: CSSProperties = {
        "display": "flex",
        "flex-wrap": "wrap",
        "align-items": "center",
        "gap": f"{theme.sizes.xxs} {theme.sizes.m}",
    }
    return {
        f":where({_NAV}, {_NAV} > :where(ul, ol), {_NAV} form)": row,
        # The links have their own space, which a finger needs
        f":where({_NAV}, {_NAV} > :where(ul, ol))": {
            "row-gap": "0",
        },
        f"{_NAV} > :where(ul, ol)": {
            "flex-grow": 1,
            "padding": "0",
            "list-style": "none",
        },
        f"{_NAV} > * > :where(li:not(:first-child))": {
            "margin-block-start": "0",
        },
        # Links there have the color of the text, their place says what they are
        f"{_NAV} :where(a:not([class]))": {
            "color": _INHERIT,
            "padding-block": theme.sizes.xxxxs,
            "text-decoration": "none",
        },
        ":where(nav:not([class]) a:not([class])):where(:hover, [aria-current])": {
            "text-decoration": "underline",
            "text-decoration-thickness": "2px",
            "text-underline-offset": "0.4em",
        },
        f"{_NAV} :where(a[aria-current]:not([class]))": {
            "font-weight": "bold",
            "text-decoration-color": theme.colors.primary,
        },
        # The name at one edge and the menu at the other, below it if there is no place
        _HEADER: {**row, "justify-content": "space-between"},
        ":where(header, header > div) > :where(nav)": {
            "margin-block": "0",
        },
        ":where(header, header > div) > :where(a:not([class]):has(~ nav))": {
            "color": _INHERIT,
            "font-family": theme.fonts.secondary,
            "font-size": "1.2em",
            "font-weight": "bold",
            "text-decoration": "none",
        },
        # Quieter than the page
        _PAGE_FOOTER: {
            "border-block-start": get_line(theme),
            "color": get_quiet_text(theme, 75),
            "font-size": "0.9em",
        },
        # On a short page, it is at the end of the window. It moves only as far as the
        # body goes, so nothing else moves, but what is after it would be under it.
        "@media screen": {
            ":where(body:has(> footer))": {"min-block-size": "100dvh"},
            ":where(body > footer:nth-last-child(1 of :not(script, :empty)))": {
                "position": "sticky",
                "inset-block-start": "100dvh",
            },
        },
        # Without a limit, a text in the middle is in the middle of the page
        f"{_PAGE_FOOTER} :where(p)": {
            "max-inline-size": "none",
        },
    }


def get_large_texts(theme: Theme) -> GlobalStyles:
    """Get the rules that leave the width for the words, so that none is cut."""
    side: Any = {"--_ludic-most-side": "5vw"}
    if not theme.style_plain_elements:
        return {LARGE_TEXTS: {"body": side}}
    sizes = {"h1": 12, "h2": 10, "h3": 9, "h4": 8.5}
    headings: Any = {
        f"{PREFIX}headers-{name}-size": name_value(
            theme,
            f"large-{name}",
            f"min({getattr(theme.headers, name).size}, {size}vw)",
        )
        for name, size in sizes.items()
    }
    # A value would get a few letters next to its name, so it is below it
    return {
        LARGE_TEXTS: {
            "body": side | headings,
            PAIRS: {"grid-template-columns": "1fr", "row-gap": "0"},
            ":where(dd + dd)": {"grid-column": "1"},
            ":where(dd + dt)": {"margin-block-start": theme.sizes.xs},
        },
    }


def get_compact(theme: Theme) -> GlobalStyles:
    """Get the rules of a compact page. What uses these variables follows."""
    names = [size.name for size in fields(theme.sizes)]
    values: Any = {f"sizes-{x}": getattr(theme.sizes, x) * 0.6 for x in names}
    for name, size in {"h1": 1.5, "h2": 1.25, "h3": 1.1, "h4": 1}.items():
        own = getattr(theme.headers, name).size
        values[f"headers-{name}-size"] = f"min({own}, {size}rem)"
    # Browsers draw a line of 1.6px thinner, and a button has to be 44px high
    variables: Any = {"--_ludic-button": "0.6px", _PRESS: "32px"} | {
        f"{PREFIX}{name}": name_value(theme, f"compact-{name}", value)
        for name, value in values.items()
    }
    buttons: CSSProperties = {"display": "grid", "gap": theme.sizes.xs, "margin": "0"}
    return {
        ".compact": variables,
        "@media (pointer: coarse)": {".compact": cast(Any, {_PRESS: "44px"})},
        # A small button is small only in its width
        f".compact :is({_TO_PRESS})": {
            "min-block-size": f"var({_PRESS})",
            "align-content": "center",
        },
        # A link in a text gets a higher place to press, and its line stays as it is
        ".compact :is(.entry, td) a:not(.btn, .cluster > *, .stack > *)": {
            "padding-block": f"calc((var({_PRESS}) - 1em) / 2)",
        },
        ".compact .choice-field": {"display": "flex", "align-items": "center"},
        # The title of a card is not the one of the first field
        f".compact .card > :where({_HEADINGS}) + form": {
            "margin-block-start": theme.sizes.xl
        },
        # They are below each other, and on a phone below the text
        f".compact .sidebar > {_BUTTON_FORM}": buttons,
        # What it finds is as wide as the page
        ".compact .form-field:has(> [type=search])": cast(
            Any, {_FORM_WIDTH: "100%", "flex-grow": 1}
        ),
        # The main tool of a page is its first form, or the first one below the heading
        ".compact main > :is(form:first-child, h1 ~ form):has([type=search])": cast(
            Any, {_FORM_WIDTH: "100%", "font-size": "1.15em"}
        ),
        # Its first row would touch the buttons above, such as those of a filter
        f":where(.compact :not(:where({_HEADINGS})) + :is(ul, ol):has(> .entry))": {
            "margin-block-start": theme.sizes.xxl,
        },
        **_get_compact_rows(theme),
    }


def _get_compact_rows(theme: Theme) -> GlobalStyles:
    """Get the rules of an ``Item``, which is one line if the list has the space."""
    return {
        # Where it would be as wide as its content, it has no width of its own then
        ".compact :is(ul, ol):has(> .entry):not(.cluster > *)": {
            "container": "ludic-rows / inline-size",
            "contain-intrinsic-inline-size": "12rem",
        },
        ".compact .entry-note > .stack": {
            "flex-flow": "row wrap",
            "align-items": "center",
            "gap": f"{theme.sizes.xxs} {theme.sizes.l}",
        },
        ".compact .entry-note > .stack > *": {"inline-size": "auto", "margin": "0"},
        # Otherwise, it is next to a short address and below a long one
        (
            ".compact .entry-note > .stack "
            "> :is(.cluster, :has(> .cluster)):has(button, .btn)"
        ): {"inline-size": "100%"},
        "@container ludic-rows (min-width: 56rem)": {
            ".compact .entry-row > :first-child": {
                "display": "flex",
                "align-items": "baseline",
                "gap": theme.sizes.l,
            },
            # The same width in all rows, whatever is at their side
            ".compact .entry-name:not(:last-child)": {"flex": "0 0 14rem"},
            ".compact .entry-note": {"min-inline-size": "0", "margin": "0"},
        },
        # Badges are not as wide as each other, but the notes next to them are. They end
        # at the edge of the list, as a price does. A phone has no place for this.
        "@container ludic-rows (min-width: 30rem)": {
            ".compact .entry-side:has(> .badge:only-child)": {
                "min-inline-size": "6.5rem",
            },
        },
    }


def keep_own_colors(theme: Theme) -> str:
    """Get the end of a list of selectors, with plain elements that keep their color.

    They have their own background, so they are not in the color of the box around.
    """
    if not theme.style_plain_elements:
        return ""
    names = f"button, input:where({_BUTTON_TYPES}), code, kbd, samp, mark"
    return f", :where({names}):where(:not([class], pre *))"


def keep_dark(theme: Theme) -> str:
    """Get the selectors of plain elements that are light also in an inverted box."""
    if not theme.style_plain_elements:
        return "input, select, textarea"
    return f"input:not({_BUTTON_TYPES}), select, textarea, pre:not(.code-block > *)"


def get_texts(theme: Theme) -> CSSProperties:
    """Get the font and the color of a text."""
    return {
        "font-family": theme.fonts.primary,
        "font-size": theme.fonts.size,
        "color": theme.colors.text,
    }


def get_unstyled_elements(theme: Theme) -> GlobalStyles:
    """Get the rules of plain elements with ``style_plain_elements=False``."""
    return {("img", "svg"): {"width": "100%"}}


def get_narrow_elements(theme: Theme) -> Any:
    """Get the rules of plain elements for phones, see ``HtmlPage``."""
    if not theme.style_plain_elements:
        return {}
    shadow = get_quiet_text(theme, 60)
    return {
        # A wide table scrolls and not the whole page
        ":where(table:not(.table > *))": {
            "display": "block",
            "overflow-x": "auto",
        },
        # One with many columns scrolls anyway, so there is place for its texts. A table
        # is never narrower than its caption, and this one is empty. ``Table`` becomes a
        # list if it has texts.
        ":where(table:not(.table > *):has(thead th:nth-child(6)))::before": {
            "content": "''",
            "display": "table-caption",
            "inline-size": "40rem",
        },
        ":where(table:not(.table > *):has(thead th:nth-child(9)))::before": {
            "inline-size": "72rem",
        },
        # Its middle can be outside of the window
        ":where(caption)": {
            "text-align": "start",
        },
        # A text with a note below it would get the width of its longest word
        ":where(td:has(> small))": {"min-inline-size": "10.5rem"},
        # One that should fit into its place is what its CSS says
        **let_tables_fit(FIXED_TABLES),
        # A shadow until its end. Without anything to scroll, there is no animation.
        "@keyframes ludic-more": {
            "from, 95%": {"box-shadow": f"inset -1rem 0 1rem -1rem {shadow}"}
        },
        ":where(table, .table)": {
            "animation": "ludic-more linear",
            "animation-timeline": "scroll(self inline)",
        },
        # High enough for a thumb
        f"{_NAV} :where(a:not([class]))": {
            "display": "inline-block",
            "padding-block": "calc((2.75rem - 1lh) / 2)",
        },
    }


def get_narrow_rows(theme: Theme) -> GlobalStyles:
    """Get the space between sections in a row, which are below each other on phones.

    It is the one that they have outside of a row. A ``gap`` of the application wins.
    """
    if not theme.style_plain_elements:
        return {}
    return {
        (
            ":is(.switcher, .grid):where(:not([class*=gap-], [style*=-gap]))"
            ":where(:has(> section:not([class]), "
            "> :where(div:not([class]), .stack) > h2:first-child))"
        ): {
            "row-gap": theme.sizes.xxxl * 1.25,
        },
    }


def get_printed_elements() -> Any:
    """Get the rules of plain elements for paper, see ``HtmlPage``.

    Paper has its own margins, and a wide table needs the place.
    """
    return {
        ":where(body > :not(ul, ol))": {
            "padding-inline": "0",
        },
        # A half of the line around a table is outside of it, where nothing is printed.
        # And the page of a wide table must not be in the middle, see below.
        ":where(body)": {
            "padding-inline": "1px",
            "--_ludic-limit": "none",
        },
        # Browsers make the page smaller until a wide table fits. For its cells, that is
        # a wider page with more space at their sides, so its end would be cut off. This
        # asks for a bit more: for its line, and for a part of what is too wide. It is 0
        # if the table fits.
        ":where(table)": {
            "position": "relative",
        },
        ":where(table)::after": {
            "content": "''",
            "position": "absolute",
            "inset-inline-end": "min(0px, max(-2px, 100vw - 100%) + 5vw - 5%)",
            "inline-size": "1px",
            "block-size": "1px",
        },
        ":where(body, main, .stack, :not([class])) > :where(.navbar)": {
            "margin-inline": "0",
        },
        f":where({_HEADINGS})": {
            "break-after": "avoid",
        },
        _BUTTONS: get_printed_button(),
    }


def get_plain_elements(theme: Theme) -> GlobalStyles:
    """Get the rules that make plain elements look like components of the catalog.

    They have no specificity, so everything else is stronger, whatever the order is.
    Only pseudo-elements add their own, because ``:where`` cannot contain them.
    """
    return {
        **_get_page_space(theme),
        **_get_spaces(theme),
        **_get_forms(theme),
        **_get_bars(theme),
        **_get_buttons(theme),
        # No space until something is in it, but screen readers have to know it before
        (EMPTY, f"{EMPTY}:where(:first-child) + :where(*)"): {
            "margin-block-start": "0",
        },
        # No space between the children of an element that the application lays out, see
        # ``ludic.styles.own_layouts``. The rules after this one are not such a space.
        OWN_LAYOUTS: {
            "margin": "0",
        },
        f":where({_CHOICES}:not(.form-field *, .tab-input))": {
            **get_checkbox(theme),
            "margin-inline-end": theme.sizes.xxxxs,
            # From the baseline, so the space above does not move it away from the text
            "vertical-align": _BELOW_BASELINE,
        },
        **get_tables(theme),
        ":where(tr[aria-current])": {
            "font-weight": "bold",
            "background-color": theme.colors.surface,
        },
        ":where(tr[aria-current]) > :where(:first-child)": {
            "box-shadow": f"inset 0.2rem 0 {get_accent(theme)}",
        },
        **_get_text_elements(theme),
        **_get_menus(theme),
        # The width set in the element is respected, which 100% would not do. A link
        # with a class can be as wide as its picture, such as a logo, and the picture
        # would be squeezed there.
        ":where(img:not(a[class] > *), video, canvas, iframe)": {
            "max-inline-size": "100%",
        },
        ":where(img, video)": {
            "height": "auto",
        },
        ":where(svg:not([width]))": {
            "width": "100%",
        },
        # Nothing is below a drawing, which stands on a line of text otherwise. It is no
        # block, because an icon with a width from the application is next to its text
        (
            ":where(main, section, article, aside, div, figure) > "
            ":where(svg:not([width]))"
        ): {
            "vertical-align": "bottom",
        },
        # It goes over the whole width also next to plain elements
        ":where(body, main, .stack, :not([class])) > :where(.navbar)": {
            "margin": "var(--_ludic-navbar, 0)",
        },
        # A display from above would show what the page hides
        ":where([hidden]:not([hidden=until-found]))": {
            "display": "none",
        },
    }
