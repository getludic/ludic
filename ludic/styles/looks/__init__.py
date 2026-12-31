"""The designs for ``look`` of a theme, one module for each, imported only when used.

A module has two functions:

- ``get_values(theme)`` gets the theme as it is without the look, with the color of the
  customer, and returns the values that the look changes: ``{"fonts": Fonts(...),
  "colors": Colors(background=...)}``. The application wins over each of them.
- ``get_styles(theme)`` gets the theme with these values, and returns rules as in
  ``styles`` of a theme. What is a value of a theme does not belong there: with
  ``--ludic-colors-background`` on ``body``, the application could not change it.

A rule with ``td`` has no specificity, so that ``td {...}`` in a file of the application
wins. If the catalog has a rule with a class there, it needs that class too, as in
``td, .table td``.

The application can also give the background, often white or cream. ``get_page`` returns
it, and an area without a line gets a color that is seen there with ``find_visible``.

What the rules find on a page:

- ``NAME`` is the name of the customer, a link or a text at the start of the bar,
- ``OPENING`` is the first part, a ``Hero`` or a ``Band``, which are both a ``.band``,
- ``.entry`` is a row of a list, with ``.entry-name``, ``.entry-note``, ``.entry-side``,
- ``.compact`` is a page for work. A look has to be quiet there.

``"1.6"`` is no design but the look of an old version. Its module also has the rules of
plain elements, which ``HtmlPage`` takes instead of those in the catalog.

A new one needs its name in ``Look`` in ``ludic.styles.themes``. The tests in
``tests/styles/test_looks.py`` check it then, and ``python -m looks.render`` in the
repository takes pictures of it.
"""

from math import degrees, radians
from typing import Any

from ludic.styles.themes import Theme
from ludic.styles.utils import (
    _from_oklch,
    _to_oklch,
    get_contrast,
    is_dark,
    make_shade,
    mix,
)
from ludic.styles.variables import name_value

# The first thing in the bar, which can have a date or another text next to it
NAME = (
    ":is(.navbar-content > :is(a, b, strong, p, :is(div, span):not(:has(*)))"
    ":first-child, .navbar-content > :is(div, span):first-child > :is(a, b, strong))"
)
OPENING = ":is(.hero, main > .band:first-child, :is(.navbar, body > header) + .band)"
SIDE = ".hero .sidebar"
# Texts at the side, which can be a row. A form or a picture needs the place there
FACTS = f"{SIDE}:not(:has(form, table, img, video, svg))"
NOTICE = ".box.band.hero .message:not(.card *, form *)"
# A title and a text next to each other, but not with more than a text
IN_COLUMNS = f"{NOTICE}:has(> .title + *):not(:has(* > :is(div, ul, .btn, p + p)))"
# More of it, and the quieter text of a footer would be below 4.5:1
TINT = "color-mix(in srgb, currentcolor 11%, transparent)"
# Browsers print no backgrounds but those of badges, and light letters would be pale.
# So an area is black on white, with all that reads its colors. No element has the id,
# which makes these rules the last ones of a look.
_AREAS = ".navbar, .box, .card, .form, body > :is(header, footer)"
PRINTED = {
    "@media print": {
        f":is({_AREAS}, .btn):not(#_)": {
            "background": "none",
            "border-color": "#000",
            "color": "#000",
            "--look-in": "#fff",
            "--look-on": "#000",
            "--ludic-field-line": "#000",
        },
        "nav .btn:not(#_)": {"border-color": "transparent"},
    }
}
# A question with a frame of its own, but not where there is one already, and not
# between fields, where it would look like a large one
QUESTION = "details:not(:is(.card, .box:not(.band), .message, .entry, form) *)"
# The colors of texts such as the note of ``Stat``, see ``get_kind_text``
KIND_TEXTS = ("info", "success", "warning", "error")


def name_colors(theme: Theme, **colors: str) -> tuple[str, ...]:
    """Give names to colors that rules use, so that the rules are the same for all.

    An area needs them too: it cannot set a variable of the theme to itself.
    """
    return tuple(name_value(theme, f"look-{x}", color) for x, color in colors.items())


def get_page(theme: Theme, color: str) -> str:
    """Get the background that the application gave, or this one of the look."""
    return str(vars(theme).get("_page", color))


def find_visible(page: str, *colors: str, least: float = 1.1) -> str:
    """Get the first color of an area without a line that is seen on the page.

    Many applications give a white or a cream page, where white cards are lost.
    """
    return next((x for x in colors if get_contrast(x, page) >= least), colors[-1])


def ink(color: str, lightness: float, chroma: float) -> str:
    """Get paper or stone in the shade of the color, which is never louder than it is.

    Light shades of red are pink, so red and brown go to ochre. Those of green and blue
    look like mint and a baby, so they get less color than the warm ones.
    """
    _, own_chroma, angle = _to_oklch(color)
    hue = degrees(angle) % 360
    if not 70 < hue < 330:
        hue = max(60, hue % 330 + 20)
    elif hue > 150:
        chroma *= 0.75
    return _from_oklch(lightness, min(chroma, own_chroma * 0.65), radians(hue))


def get_yellow(warning: str, lightness: float) -> str:
    """Get the paper of a warning. Its orange alone would be a peach."""
    return ink(mix(warning, "#ffd64a"), lightness, 0.045)


def write_in(text: str) -> dict[str, Any]:
    """Get the variables for links, lines of fields and buttons in one color."""
    names = "colors-text-lighten-1 colors-primary-text colors-primary-darken-1"
    names += " field-line buttons-border-color"
    return {f"--ludic-{name}": text for name in names.split()}


def get_shade_on(color: str, text: str) -> str:
    """Get the background of a quiet button in an area of a strong color.

    A little of the text makes the area more like it, and many colors have just 4.5:1
    with white. So the button goes away from the text, where it can still be seen.
    """
    dark = is_dark(text)
    if get_contrast(text, color) < (7 if dark else 12):
        text = "#fff" if dark else "#000"
    return f"color-mix(in srgb, {text} 18%, transparent)"


def get_facts(theme: Theme, row: dict[str, Any] | None = None) -> dict[str, Any]:
    """Get the rules for facts and for a notice in an opening.

    Facts are one row below the buttons, as wide as what is in it. Each has its name
    above its value, and what has no name stands on the line of the values. ``row`` has
    more for the whole of it, such as a background.

    A notice has a line and no box. Its title and its text are next to each other if
    they are only texts and there is a place.
    """
    return {
        FACTS: {"flex-basis": "100%", "max-inline-size": "none", "order": 1}
        | (row or {}),
        f".box.band{FACTS} > .card": {
            "align-items": "last baseline",
            "background": "none",
            "border": 0,
            "flex-flow": "wrap",
            "gap": "0.75rem 2.5rem",
            "padding": 0,
        },
        f"{SIDE} :is(h2, h3, .stat-value, dd, .cluster > b)": {
            "display": "inline",
            "font-family": theme.fonts.secondary,
            "font-size": theme.headers.h3.size,
            "font-weight": theme.headers.weight,
            "line-height": 1.2,
        },
        f"{SIDE} .stat-value + *": {
            "display": "inline",
            "margin-inline-start": "0.5rem",
        },
        f"{SIDE} dt": {
            "font-family": theme.fonts.primary,
            "font-size": "0.9em",
            "font-weight": 400,
        },
        # In a row, a heading would keep all of it on the sheet of the next part
        f"{SIDE} *": {"break-after": "auto"},
        NOTICE: {
            "background": "none",
            "border": "solid",
            "border-width": "1px 0 0",
            "border-radius": 0,
            "padding-block-start": "0.75rem",
            "text-wrap": "balance",
        },
        f"{NOTICE} > *": {"padding": 0},
        # Not the 48em of the looks, whose dictionary would have the same key twice
        "@media (min-width: 47em)": {
            f"{SIDE} dl:not(:has(> :nth-child(7)))": {
                "gap": "0 2.5rem",
                "grid": "auto auto / auto-flow",
                "justify-content": "start",
            },
            IN_COLUMNS: {
                "display": "grid",
                "gap": theme.sizes.xl,
                "grid-template-columns": "1fr 1fr",
            },
        },
        # The number of a phone too, if the letters are very large
        f"{OPENING} .btn": {"white-space": "normal"},
        ".hero > .switcher": {"margin-block": "2rem"},
    }


def get_light_badges(theme: Theme) -> dict[str, Any]:
    """Get the variables for a problem in dark letters on a light ground.

    The filled ones of the catalog are too hard next to the fine letters of a book.
    """
    rules: dict[str, Any] = {}
    lightness = 0.4 if is_dark(theme.colors.background) else 0.88
    for kind, chroma in (("danger", 0.065), ("warning", 0.1)):
        color = getattr(theme.colors, kind)
        ground = make_shade(color, lightness, chroma, 1)
        inks = [mix(color, theme.colors.text, x) for x in (0.6, 0.4, 0.2, 0)]
        letters = find_visible(ground, *inks, least=5)
        names = name_colors(theme, **{kind: ground, f"on-{kind}": letters})
        name = f"--ludic-badges-{kind}"
        rules[name], rules[f"{name}-readable"] = names
    return rules


def get_scheme(theme: Theme, text: str, name: str = "look-scheme") -> str:
    """Get the ``color-scheme`` for what is written in this color.

    Browsers draw icons in fields and scrollbars in black or white, as it says.
    """
    return str(name_value(theme, name, "light" if is_dark(text) else "dark"))


def get_choices(theme: Theme) -> dict[str, Any]:
    """Get a rule for what browsers fill themselves, which stays white on an area."""
    scheme = get_scheme(theme, theme.colors.text, "look-page-scheme")
    choices = "input:is([type=checkbox], [type=radio], [type=file])"
    return {choices: {"color-scheme": scheme}}


def pour(theme: Theme, color: str, text: str, shade: str = "initial") -> dict[str, Any]:
    """Get the two colors of an area, for one that has ``get_area`` in another rule."""
    name = f"{getattr(color, '_name', 'look-area')}-scheme"
    return {
        "--look-in": color,
        "--look-on": text,
        "--look-shade": shade,
        "--ludic-color-scheme": get_scheme(theme, text, name),
    }


def get_area(**others: str) -> dict[str, Any]:
    """Get what stands on an area, in the colors from ``pour``."""
    color, text = "var(--look-in)", "var(--look-on)"
    variables = {
        "colors_background": color,
        "colors_surface": color,
        "colors_card": color,
        "colors_text": text,
        "colors_primary": text,
        "colors_primary_readable": color,
        "buttons_primary_line": others.get("colors_primary", text),
        "buttons_color": text,
        "buttons_background_color": "transparent",
        "placeholder_color": text,
        # Red and green are for the page, and not readable on a strong color, so
        # these are as the text around
        **dict.fromkeys((f"{x}_color" for x in KIND_TEXTS), "currentcolor"),
        **others,
    }
    return {
        "background-color": color,
        "color": text,
        "color-scheme": "var(--ludic-color-scheme)",
        "accent-color": "var(--ludic-colors-primary)",
        "border-color": "transparent",
        "box-shadow": "none",
        **write_in(text),
        **{f"--ludic-{x.replace('_', '-')}": y for x, y in variables.items()},
    }


def area(
    theme: Theme, color: str, text: str, shade: str = "initial", **others: str
) -> dict[str, Any]:
    """Get an area of one color. What stands on it reads its colors from here.

    A button is the area turned inside out, unless ``others`` have another color for
    it: ``colors_primary="#fff"``. One in a strong color needs its ``shade`` from
    ``get_shade_on`` for quiet buttons. A field is a line around the area itself.
    """
    return pour(theme, color, text, shade) | get_area(**others)
