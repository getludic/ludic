"""Board: the enamel sign of a station or a shop, and lists where people work.

1. The name of the customer, the links and the headline are one sign in the color of the
   customer, as wide as the window and without a line in it.
2. A state is a narrow mark and a word, never an area. What is no state has no mark.
3. A row has a line and no box. The main tool of a page for work is in the head.
"""

from typing import Any

from ludic.catalog.shared import BUTTON_KINDS, KINDS, get_accent
from ludic.styles.themes import Colors, Fonts, Header, Headers, Rounding, Theme
from ludic.styles.types import Color
from ludic.styles.utils import get_contrast, is_dark, pick_readable_color_for

from . import (
    FACTS,
    NAME,
    OPENING,
    PRINTED,
    find_visible,
    get_facts,
    get_page,
    get_scheme,
    get_shade_on,
    ink,
    name_colors,
)

SIGNS = (
    "Seravek, 'Gill Sans Nova', Ubuntu, Calibri, 'DejaVu Sans', source-sans-pro, "
    "sans-serif"
)


def get_values(theme: Theme) -> dict[str, Any]:
    colors, first = theme.colors, theme.colors.primary
    page, surface = ink(first, 0.975, 0.006), str(colors.surface)
    card, text = str(colors.card), str(colors.text)
    if is_dark(colors.background):
        page, surface = ink(first, 0.2, 0.01), ink(first, 0.32, 0.02)
        card, text = ink(first, 0.26, 0.015), ink(first, 0.94, 0.01)
    return {
        "colors": Colors(
            background=get_page(theme, page),
            surface=surface,
            card=card,
            text=text,
            line=Color(f"color-mix(in srgb, {text} 28%, transparent)"),
        ),
        "fonts": Fonts(primary=SIGNS, secondary=SIGNS, size="1.0625em"),
        "headers": Headers(
            h1=Header("clamp(2.1rem, 1.3rem + 3.4vw, 4.25rem)"),
            h2=Header("clamp(1.5rem, 1.35rem + 0.6vw, 1.9rem)"),
            h3=Header("1.35rem"),
            weight=700,
            line_height=1.1,
        ),
        "rounding": Rounding(less="3px", normal="5px", more="5px"),
        "page_width": "76rem",
    }


SIGN = f":is({OPENING}, .band.invert)"
KIND = f":is(.{', .'.join(KINDS)})"
# A message there is as high as a badge
IN_ROW = ".message:is(.cluster > *, .entry *, td *, li > *)"
# What stands on the color of the sign itself
ON_SIGN = ":not(.card *, .box:not(.band) *, table *)"
# The head of a page for work, and of the form at its side
HEAD = ".compact main > .form:first-child"
ASIDE = ".compact .sidebar .card:has(form) > :is(h2, h3):first-child"


def get_styles(theme: Theme) -> dict[str, Any]:
    text, card, colors = theme.colors.text, theme.colors.card, theme.colors
    color = colors.primary  # What is on it has the color of a slip, not of the page
    inks = (card, text, pick_readable_color_for(color))
    readable = next(x for x in inks if get_contrast(x, color) >= 4.5)
    # On a light ground, white slips need a line
    is_seen = get_contrast(card, colors.background) > 1.2
    shades = (0.3, 0.35) if is_dark(card) else (0.96, 0.92)
    on_color, shade, edge, group = name_colors(
        theme,
        on_color=readable,
        shade=get_shade_on(color, readable),
        edge="transparent" if is_seen else colors.line,
        group=find_visible(card, *(ink(color, x, 0.015) for x in shades)),
    )
    slip: Any = {"background": card, "border": f"1px solid {edge}"}
    plate: Any = {
        "background": color,
        "color": on_color,
        "--look-shade": shade,
        "color-scheme": get_scheme(theme, readable),
        "accent-color": on_color,
    }
    turned: Any = {"background": on_color, "color": color}
    quiet: Any = {"background": "none", "color": "inherit"}
    marks = {x: getattr(colors, x) for x in KINDS} | {"warning": "#e69a00"}
    return {
        "body": {
            "--ludic-field-line": text,
            "--ludic-colors-primary-readable": on_color,
        },
        "p a, .message a, body > footer, .quote footer, .tab-label, "
        ".table-of-contents a, .entry-name a": {"color": "inherit"},
        ":is(main .cluster, .hero .card) > a:not(.btn)": {
            "color": "inherit",
            "text-decoration": "underline",
        },
        ".btn, button": {"border-width": "2px", "font-weight": 700},
        **PRINTED,
        f":is(.navbar, {SIGN}, {HEAD}, {ASIDE})": plate,
        ".navbar": {"border": 0},
        ".navbar-content b": {"font": "inherit"},
        NAME: {
            "font-size": "1.5rem",
            "line-height": 1.1,
            "font-weight": 700,
            "margin-inline-end": "0.6rem",
        },
        ".navbar nav .btn": {"border-width": 0, "color": "inherit"},
        ".navbar .active .btn": turned,
        ".navbar .navigation:has(.active)": {"margin-inline": 0},
        # Only directly on the page. Everywhere else, a ``Band`` is a box
        ".band": slip,
        ":is(main, body) > .band": {
            "background": "none",
            "border": 0,
            "padding-block": 0,
        },
        # A kind is a line above and below
        f"main > .band:is(.{', .'.join(BUTTON_KINDS)})": {"padding-block": "1.5rem"},
        ".band + .band": {"margin-block-start": "3rem"},
        "body > footer": {"margin-block-start": "3rem"},
        SIGN: {"padding-block": "clamp(2rem, 4vw, 3.5rem)"},
        ".hero .switcher .stat-value": {
            "font-size": "min(1.2rem + 3vw, 12vw, 3.6rem)",
            "line-height": 1.2,
        },
        "@media (min-width: 48em)": {
            ".navbar:not(.compact *) > .navbar-content": {"padding-block": "0.8rem"},
        },
        f":where({SIGN}) :is(.card, .box, table)": {
            "color": text,
            "color-scheme": theme.color_scheme,
            "accent-color": get_accent(theme),
            "--look-shade": "initial",
        },
        f"{SIGN} .stat > p:not(.card *)": {"color": "inherit"},
        **get_facts(theme),
        f"body {FACTS} :is(.card, .message, a, p, .badge, .btn):not(.primary)": {
            "background": "none",
            "border-color": "inherit",
            "color": "inherit",
        },
        f"{SIGN} .btn:not(.card *)": {**quiet, "border": "2px solid"},
        f":is({SIGN} .btn:not(.card *), {FACTS} .btn).primary": {
            **turned,
            "border-color": on_color,
        },
        "h1 + p": {"font-size": "min(1.1rem + 0.3vw, 1.35rem)"},
        # Fields are white everywhere, also in the head
        "input, select, textarea": {"color": text, "color-scheme": theme.color_scheme},
        # The slips
        ".card, .box:not(.band, .navbar, .invert, .transparent)": slip,
        # A line outside of a table is cut off. It is for what scrolls on a phone, and
        # a table in it would cover its shadow
        "table:not(.table > *), .table:has(table)": slip,
        # Not larger than its rows, next to a chart or on a phone
        ".table": {"block-size": "fit-content"},
        ".compact h2": {"font-size": "1.6rem"},
        ".card h2, .box:not(.band) h2": {"font-size": theme.headers.h3.size},
        ".box:not(.band) > h2 + *": {"margin-block-start": theme.sizes.xs},
        ".entry:not(:first-child, .card *)": {
            "margin-block-start": "0.75rem",
            "padding-block-start": "0.75rem",
        },
        ".entry-name": {"font-size": "1.15rem"},
        "tbody th[colspan]": {"background": group},
        # A state is a mark and a word
        ".badge, .message": {"border-width": 0, "border-radius": 0},
        f":is(.badge, .message){KIND}": {"border-inline-start": "0.3em solid"},
        **{
            f":is(.badge, .message).{kind}": {"border-color": mark}
            for kind, mark in marks.items()
        },
        ".badge": {**quiet, "padding": 0, "line-height": 1.2},
        f".badge{KIND}": {"font-weight": 700, "padding-inline-start": "0.45em"},
        ".badge:not(:last-child)": {"margin-inline-end": "0.5em"},
        ".badge.success": {"color": "var(--ludic-success-color)"},
        ".badge.danger": {"color": "var(--ludic-error-color)"},
        f"{SIGN} :is(.badge, .message){ON_SIGN}": {
            **quiet,
            "border-color": "currentcolor",
        },
        ".message > *": {"background": "none"},
        ".message > * + *": {"padding-block-start": 0},
        IN_ROW: {"background": "none"},
        # A page for work: the main tool is in the head
        ".compact main:has(> .form:first-child)": {"padding-block-start": 0},
        HEAD: {
            "font-size": "1.25rem",
            "padding-block": "0.4rem 1.1rem",
            "border-image": f"conic-gradient({color} 0 0) fill 0 // 0 100vw",
        },
        # The line of the field is enough. A second one is wider than the page
        f"{HEAD} input:focus-visible": {"box-shadow": "none"},
        ASIDE: {
            "margin": f"calc(-1 * {theme.sizes.l}) calc(-1 * {theme.sizes.l}) 0",
            "padding": f"0.6rem {theme.sizes.l}",
            "border-radius": "4px 4px 0 0",
        },
        # The notes begin at the same place in all rows
        "@container ludic-rows (min-width: 56rem)": {
            ".compact .entry-row > :first-child, .compact .entry-note": {"flex": "1"},
            ".compact .entry-note > .stack:has(> .message)": {
                "display": "grid",
                "grid-template-columns": "1fr 19.5rem",
            },
        },
        # The mark of a row is as high as the row, so together they are one line
        "@container ludic-rows (min-width: 30rem)": {
            ".compact .entry-side:has(> .badge:only-child)": {"align-self": "stretch"},
            f".compact .entry-side > .badge{KIND}:only-child": {
                "align-content": "center",
                "block-size": "100%",
                "border-inline-width": "0 0.3em",
                "font-size": "1.05rem",
                "padding-inline": "0 0.6em",
            },
        },
        "@media (max-width: 48em)": {
            "table:not(.table > *)": {
                "inline-size": "fit-content",
                "max-inline-size": "100%",
            },
        },
        "@media (max-width: 40em)": {NAME: {"display": "block"}},
    }
