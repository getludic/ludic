"""Poster: one ink from edge to edge, and letters that you read across the street.

A poster has one loud voice and one quiet one. The heavy letters are only for what is
large: headlines, large numbers and the name of the customer. In a small size they would
clot, so everything else has the calm ones.
"""

from typing import Any

from ludic.catalog.shared import KINDS, get_kind_text
from ludic.styles.themes import (
    Borders,
    Buttons,
    Colors,
    Fonts,
    Headers,
    Rounding,
    Sizes,
    Theme,
)
from ludic.styles.types import Color
from ludic.styles.utils import (
    get_contrast,
    is_dark,
    make_shade,
    pick_readable_color_for,
)

from . import (
    NAME,
    OPENING,
    PRINTED,
    QUESTION,
    SIDE,
    TINT,
    find_visible,
    get_area,
    get_choices,
    get_facts,
    get_page,
    get_yellow,
    ink,
    name_colors,
    pour,
    write_in,
)
from .pebble import get_stone_on

BLACK = (
    "HelveticaNeue-CondensedBlack, Impact, 'Roboto Condensed', "
    "'Nimbus Sans Narrow', sans-serif-condensed, sans-serif"
)
# Titles in what is small itself
SMALL = "h3, h4, h5, h6, legend, .card legend, :is(.card, .box:not(.band)) h2"
INVERTED = "body > footer, .box.invert"
STRONG = f".navbar, .navbar.box, body > header, .card.primary, {OPENING}"
CELLS = ":is(th, td, .table :is(th, td))"


def get_values(theme: Theme) -> dict[str, Any]:
    first, dark = theme.colors.primary, is_dark(theme.colors.background)
    black = make_shade(first, 0.95 if dark else 0.2, 0.06, gain=0.65)
    page = get_page(theme, ink(first, 0.2 if dark else 0.975, 0.01))
    paper = ink(first, 0.27, 0.025) if dark else "#ffffff"
    second = ink(first, 0.36 if dark else 0.91, 0.03)
    return {
        "colors": Colors(
            background=page,
            surface=find_visible(page, second, paper),
            card=find_visible(page, paper, second, least=1.06),
            secondary=make_shade(first, 0.75 if dark else 0.4, 0.05),
            line=ink(first, 0.55 if dark else 0.75, 0.05),
            text=black,
        ),
        "buttons": Buttons(color=black, background_color=Color("transparent")),
        "fonts": Fonts(
            primary="'Helvetica Neue', Inter, Roboto, 'Arial Nova', 'Nimbus Sans', "
            "Arial, sans-serif",
            secondary=BLACK,
            size="1.125rem",
        ),
        "headers": Headers(
            h1="clamp(2.5rem, 1.3rem + 5.2vw, 6.2rem)",
            h2="clamp(2.2rem, 1.6rem + 2.4vw, 3.6rem)",
            h3="1.3rem",
            h4="1.15rem",
            weight="900",
            line_height=0.95,
        ),
        "borders": Borders(thin="3px", normal="4px", thick="8px"),
        "rounding": Rounding(less="0", normal="0", more="0"),
        # Large letters need small margins on a phone
        "sizes": Sizes(xxl="clamp(1rem, 5vw, 2rem)"),
        "page_width": "76rem",
    }


def get_styles(theme: Theme) -> dict[str, Any]:
    colors, dark = theme.colors, is_dark(theme.colors.background)
    white = pick_readable_color_for(colors.primary)
    names = name_colors(
        theme,
        first=colors.primary,
        page=colors.background,
        second=colors.surface,
        paper=colors.card,
        black=colors.text,
        white=white,
        shade=get_stone_on(colors.primary, white),
        third=ink(colors.primary, 0.32 if dark else 0.86, 0.04),
        quiet=make_shade(colors.primary, 0.75 if dark else 0.5, 0.06),
        edge=make_shade(colors.primary, 0.65 if dark else 0.6, 0.05),
    )
    first, page, second, paper, black, white, shade, third, quiet, edge = names
    is_seen = get_contrast(first, second) > 2
    button, letters = name_colors(
        theme, button=first if is_seen else black, letters=white if is_seen else page
    )
    lightness = 0.35 if dark else 0.92
    shades = {x: make_shade(getattr(colors, x), lightness, 0.03) for x in KINDS}
    shades["warning"] = get_yellow(colors.warning, lightness)
    kinds = {
        f":is(.card, .message).{kind}": {"background-color": color}
        for kind, color in zip(KINDS, name_colors(theme, **shades), strict=True)
    }
    return {
        "body": {
            **write_in(black),
            "--ludic-colors-primary": button,
            "--ludic-colors-primary-readable": letters,
            "--ludic-buttons-primary-line": button,
            "--ludic-placeholder-color": quiet,
            "--ludic-checkbox": "1.3rem",
            "font-synthesis": "none",
        },
        # The areas. Their selectors are equally strong, so the last one wins.
        ":is(.card, .message, .box:not(.transparent))": {
            "background-color": second,
            "border-color": "transparent",
        },
        ".card": {"box-shadow": "none"},
        ".box.band": {"background-color": third},
        # Where people read and work, it is white
        ":where(.compact) :is(.card, .box:not(.transparent))": {
            "background-color": paper
        },
        f":is({INVERTED})": pour(theme, black, page),
        f":is({STRONG})": pour(theme, first, white, shade),
        f":is({INVERTED}, {STRONG})": get_area(),
        OPENING: {"padding-block": "2.5rem 3.5rem"},
        **kinds,
        f":is({OPENING}, .box.invert, .card.primary) "
        ":is(.card, .message, .box):not(.invert, .transparent)": {
            "background-color": f"var(--look-shade, {TINT})",
            "color": "inherit",
        },
        # The date and the place on a poster are large too
        **get_facts(
            theme,
            {
                "--ludic-headers-h3-size": "clamp(1.4rem, 1.2rem + 0.9vw, 1.9rem)",
                "border-block-start": "4px solid",
                "margin-block-start": "0.75rem",
                "padding-block-start": "1.25rem",
            },
        ),
        f"{SIDE} dl": {"align-items": "baseline"},
        ".message > *": {"background": "none"},
        ".message > .title:not(:last-child)": {"padding-block-end": 0},
        # The letters
        SMALL: {
            "font-family": theme.fonts.primary,
            "font-weight": 700,
            "line-height": 1.2,
        },
        "blockquote, .quote blockquote": {
            "font-family": theme.fonts.primary,
            "font-weight": 500,
        },
        ".btn, button": {"font-weight": 700},
        ".navbar nav .btn": {"font-weight": 500},
        **get_choices(theme),
        **PRINTED,
        # Only what somebody has to do something about has a ground
        ".badge:not(.warning, .danger)": {
            "background": "none",
            "border-inline": 0,
            "color": "inherit",
            "padding-inline": 0,
        },
        **{f".badge.{x}": get_kind_text(theme, x) for x in ("info", "success")},
        ".badge.warning": {
            "background": "var(--ludic-look-warning)",
            "border-color": "transparent",
            "color": black,
        },
        ".stat-value": {
            "font-family": theme.fonts.secondary,
            "font-weight": 900,
            "line-height": 1.1,
        },
        NAME: {
            "font-family": theme.fonts.secondary,
            "font-size": "var(--look-name, 1.8rem)",
            "font-weight": 900,
            "line-height": 1,
            "margin-inline-end": "0.6rem",
        },
        ".navbar-content": {"row-gap": "0.25rem"},
        ".navbar nav:has(.active)": {"margin-inline": 0},
        "h1 + p": {"font-size": "min(1rem + 0.6vw, 1.35rem)"},
        ":is(section, .band) > h2": {"margin-block-end": theme.sizes.xl},
        ":is(main, body > footer) a:not(.btn, .card, nav *, h2 *)": {
            "text-decoration": "underline 2px"
        },
        ":is(.card, .box:not(.band)) h2": {"font-size": theme.headers.h3.size},
        # Where people work, everything is smaller, and only the name of a row is bold
        "html:has(> .compact)": {"font-size": f"calc({theme.fonts.size} * 0.9)"},
        ".compact": {
            "--look-name": "1.5rem",
            "--ludic-borders-thin": "1px",
            "--ludic-page-width": "72rem",
            "--ludic-buttons-border-color": colors.line,
            "--ludic-field-line": edge,
        },
        ".compact :is(.btn, button, .entry b)": {"font-weight": 500},
        ".compact h1": {"font-size": "2.4rem"},
        ".compact h2": {"font-size": "1.7rem", "margin-block-end": theme.sizes.s},
        ".compact .stat-value": {"font-size": "1.5rem"},
        ".compact :is(input, select, textarea):focus": {
            "border-color": quiet,
            "outline-color": quiet,
            "transition": "none",  # From a thick black line
        },
        ".nav-item.active > .btn": {"background-color": white, "color": first},
        # Rows and questions are strips of paper, with the page between them
        f"{CELLS}, {QUESTION}": {
            "border-block-end": f"3px solid {theme.colors.background}",
            "padding": f"{theme.sizes.xs} {theme.sizes.s}",
        },
        # Not the cells, which would cover the shadow of a table that scrolls
        f"table:not(.table > *), .table:has(table), {QUESTION}": {
            "background-color": paper
        },
        # Not larger than its rows, next to a chart or on a phone
        ".table": {"block-size": "fit-content"},
        "@media (max-width: 40em)": {
            NAME: {"display": "block"},
            # Four short links fit in one row, and two rows are not far apart
            ".navbar nav.navigation .btn": {
                "font-size": "0.8rem",
                "min-block-size": "44px",
            },
        },
        "@media (max-width: 48em)": {
            "table:not(.table > *)": {
                "inline-size": "var(--_ludic-table, fit-content)",
                "max-inline-size": "100%",
            },
            # Three columns of heavy letters fit next to each other
            CELLS: {"padding-inline": f"var(--_ludic-cell, {theme.sizes.xxs})"},
        },
        "thead th": {"background-color": page},
        "tbody th, tfoot :is(th, td)": {"background-color": second},
    }
