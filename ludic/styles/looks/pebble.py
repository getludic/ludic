"""Pebble: smooth, round and quiet, for people who are not good with computers.

The page is nearly white. One large stone in the color of the customer lies at its top,
and everything else is a small one in a soft shade of it.
"""

from typing import Any

from ludic.catalog.shared import KINDS
from ludic.styles.themes import (
    Buttons,
    Colors,
    Fonts,
    Headers,
    Layouts,
    Rounding,
    Sizes,
    Switcher,
    Theme,
)
from ludic.styles.types import Color
from ludic.styles.utils import (
    get_contrast,
    is_dark,
    make_shade,
    pick_readable_color_for,
)
from ludic.styles.variables import name_value

from . import (
    FACTS,
    NAME,
    OPENING,
    PRINTED,
    QUESTION,
    SIDE,
    area,
    find_visible,
    get_facts,
    get_page,
    get_scheme,
    get_shade_on,
    get_yellow,
    ink,
    name_colors,
)

ROUND = (
    "Superclarendon, 'Bookman Old Style', 'URW Bookman', 'URW Bookman L', "
    "'Georgia Pro', Georgia, serif"
)
# It is wider than the page, so that its text begins where all others do
SPACE = "min(3rem, 50vw - 50% - 0.75rem)"
FOOT = (
    ".box.band.hero :is(.sidebar, .hero > .message:last-child)"
    ":not(:has(form, table, img, video, svg))"
)
MANY = "> :nth-child(3), > dl > :nth-child(5), > dl:not(:only-child) > :nth-child(3)"
HIGH = "clamp(1.75rem, 4vw, 3rem)"
STRONG = f":is({OPENING}, .box.invert, .card.primary)"
FIELDS = ":is(input, select, textarea)"


def get_shade(theme: Theme) -> str:
    """Get the background of quiet buttons and badges, which is right on every stone."""
    dark = is_dark(theme.colors.background)
    color = make_shade(theme.colors.primary, 0.8 if dark else 0.5, 0.06)
    return f"color-mix(in srgb, {color} 18%, transparent)"


def get_stone_on(color: str, text: str) -> str:
    """Get the background of a stone on the large one, lighter below dark letters."""
    if is_dark(text) and get_contrast(color, "#fff") > 1.5:
        return "color-mix(in srgb, #fff 40%, transparent)"
    return get_shade_on(color, text)


def get_values(theme: Theme) -> dict[str, Any]:
    first, dark = theme.colors.primary, is_dark(theme.colors.background)
    text = make_shade(first, 0.95 if dark else 0.25, 0.05)
    page = get_page(theme, ink(first, 0.2 if dark else 0.99, 0.008))
    soft = ink(first, 0.28 if dark else 0.95, 0.016)
    deeper = ink(first, 0.33 if dark else 0.92, 0.025)
    soft = find_visible(page, soft, deeper)
    return {
        "colors": Colors(
            background=page,
            surface=soft,
            card=soft,
            line=ink(first, 0.45 if dark else 0.84, 0.03),
            secondary=make_shade(first, 0.75 if dark else 0.4, 0.05),
            text=text,
        ),
        "buttons": Buttons(color=text, background_color=Color(get_shade(theme))),
        "fonts": Fonts(
            primary="Seravek, 'Gill Sans Nova', Ubuntu, Calibri, 'DejaVu Sans', "
            "source-sans-pro, sans-serif",
            secondary=ROUND,
            size="1.25rem",
        ),
        "headers": Headers(
            h1="clamp(1.7rem, 1rem + 3.2vw, 3rem)",
            h2="clamp(1.5rem, 1.15rem + 1.5vw, 2.2rem)",
            h3="1.25rem",
            h4="1.15rem",
            weight="700",
            line_height=1.15,
        ),
        "rounding": Rounding(less="0.35rem", normal="0.5rem", more="0.75rem"),
        "layouts": Layouts(switcher=Switcher(threshold="30rem")),
        # The letters are large, so a phone needs small margins
        "sizes": Sizes(xxl="clamp(1.2rem, 5vw, 2rem)"),
        "page_width": "56rem",
    }


def get_styles(theme: Theme) -> dict[str, Any]:
    colors, dark = theme.colors, is_dark(theme.colors.background)
    white = pick_readable_color_for(colors.primary)
    first, page, soft, text, white, line, quiet, shade, tint, badge = name_colors(
        theme,
        first=colors.primary,
        page=colors.background,
        soft=colors.card,
        text=colors.text,
        white=white,
        edge=make_shade(colors.primary, 0.7 if dark else 0.58, 0.08),
        quiet=make_shade(colors.primary, 0.75 if dark else 0.5, 0.06),
        shade=get_stone_on(colors.primary, white),
        tint=get_shade(theme),
        badge=f"color-mix(in srgb, {colors.success} 25%, transparent)",
    )
    is_seen = get_contrast(colors.primary, colors.card) > 1.5
    button, letters = name_colors(
        theme, button=first if is_seen else text, letters=white if is_seen else page
    )
    strong = area(theme, first, white, shade, placeholder_color=quiet)
    # As wide as others, although a rem is smaller there
    wide = name_value(theme, "look-page-width", f"calc({theme.page_width} / 0.9)")
    shades = {
        x: make_shade(getattr(colors, x), 0.35 if dark else 0.93, 0.025) for x in KINDS
    }
    shades["warning"] = get_yellow(colors.warning, 0.35 if dark else 0.93)
    return {
        "body": {
            "--look-shade": tint,
            "--look-badge": badge,
            "--ludic-colors-primary": button,
            "--ludic-colors-primary-readable": letters,
            "--ludic-buttons-primary-line": button,
            "--ludic-buttons-border-color": "transparent",
            "--ludic-field-line": line,
            "--ludic-placeholder-color": quiet,
            "--ludic-checkbox": "1.3rem",
        },
        # The stones
        f".card, .message, .box, {QUESTION}": {
            "background-color": soft,
            "border-color": "transparent",
        },
        ".card": {"box-shadow": "none"},
        **{
            f":is(.card, .message).{kind}": {"background-color": color}
            for kind, color in zip(KINDS, name_colors(theme, **shades), strict=True)
        },
        "main > .band": {
            "margin-inline": f"calc(-1 * {SPACE})",
            "padding": f"{HIGH} {SPACE}",
            "border-radius": theme.rounding.more,
        },
        STRONG: strong | {"--look-badge": shade},
        f"{STRONG} :is(.card, .message, .box:not(.transparent))": {
            "background-color": "var(--look-shade)",
        },
        # Facts are the foot of the large stone, from one edge to the other, and so is
        # a notice at the end
        ".hero": {"overflow": "clip"},
        **get_facts(theme),
        f"{SIDE} dl": {"align-items": "baseline"},
        FOOT: {
            "border-color": "transparent",
            "margin-block": f"2.25rem calc(1.4rem - {HIGH})",
            "padding-block": 0,
        },
        # Three facts or more take the whole width. Those of a list are in the same
        # grid as the others, so that the gaps are the same.
        "@media (min-width: 60em)": {
            f".box.band{FACTS} > .card": {
                "display": "grid",
                "grid": "auto auto / auto-flow",
                "justify-content": "start",
                "row-gap": 0,
            },
            f"{SIDE} > .card > *": {"grid-row": "span 2"},
            f"{FACTS} > .card > dl:not(:has(> :nth-child(7)))": {"display": "contents"},
            f".box.band{FACTS} > .card:has({MANY})": {
                "column-gap": "1.5rem",
                "justify-content": "space-between",
            },
            f"{SIDE} dd": {"overflow-wrap": "break-word"},
        },
        "@media screen": {
            FOOT: {
                "border-image": "conic-gradient(var(--look-shade) 0 0) fill 0 // "
                "1.25rem 100vw 100vw",
            },
        },
        f"{STRONG} a:not(.btn, .navbar *)": {"text-decoration": "underline"},
        # The free end of a bar
        ".bar-chart-rows i": {"border-radius": "0 3px 3px 0"},
        ".bar-chart-cols i": {"border-radius": "3px 3px 0 0"},
        ".message > *": {"background": "none"},
        ".message > .title:not(:last-child)": {"padding-block-end": 0},
        QUESTION: {"border": 0, "border-radius": theme.rounding.normal}
        | {"padding": f"{theme.sizes.s} {theme.sizes.l}"},
        # The letters
        ".stat-value": {"font-family": theme.fonts.secondary},
        # They are only for what is large
        "h3, h4, h5, h6, legend, .card legend": {"font-family": theme.fonts.primary},
        ":is(h1, h2):not(.compact *, .card *)": {"word-spacing": "-0.08em"},
        NAME: {
            "font-family": theme.fonts.secondary,
            "font-size": "var(--look-name, 1.35rem)",
            "line-height": 1.2,
            "margin-inline-end": theme.sizes.xs,
        },
        # These letters are wide, and an application often makes its numbers large
        f".stat-value:not(.compact *, {SIDE} *)": {"font-size-adjust": "0.43"},
        # A name of two words fits next to a badge
        ":is(.card, .box:not(.band)) :is(h2, h3)": {
            "font-family": theme.fonts.primary,
            "font-size": theme.headers.h4.size,
        },
        ".card > .justify-space-between": {"column-gap": theme.sizes.s},
        ".navbar, body > footer": {"border": 0},
        ".navbar .active > .btn": {
            "background-color": "var(--look-shade)",
            "color": "inherit",
        },
        ".message a:not(.btn)": {"color": "inherit"},
        **PRINTED,
        ".btn, button, .entry-side": {"font-weight": "700"},
        f"{FIELDS}, :is(.form-field, .box) {FIELDS}": {
            "background-color": page,
            "border-radius": theme.rounding.less,
            "color": text,
            "color-scheme": get_scheme(theme, colors.text, "look-page-scheme"),
        },
        # The first letter of a table is below the one of its heading
        ":is(tr, .table tr) > :first-child": {"padding-inline-start": 0},
        ":is(tr, .table tr) > :last-child": {"padding-inline-end": 0},
        # Below a price is place for some more letters, but only the gap is always free
        ".entry-row:has(> .entry-side) .entry-note .badge": {
            "inline-size": "max-content",
            "max-inline-size": f"calc(100% + {theme.sizes.m})",
        },
        ".badge:not(.warning, .danger)": {
            "background": "var(--look-shade)",
            "color": "inherit",
        },
        ".badge.success": {"background": "var(--look-badge)"},
        ".compact .badge.warning": {"background": "var(--ludic-look-warning)"}
        | {"border-color": "transparent", "color": text},
        # Everything is smaller there, also what is measured in rem
        "html:has(> .compact)": {"font-size": f"calc({theme.fonts.size} * 0.9)"},
        ".compact .entry-note": {"margin-block-start": theme.sizes.xxs},
        ".compact": {
            "--look-name": "1.15rem",
            "--ludic-fonts-secondary": theme.fonts.primary,
            "--ludic-page-width": wide,
            "--ludic-rounding-more": theme.rounding.normal,
            "--ludic-rounding-normal": theme.rounding.less,
        },
        ".compact h2": {"font-size": "1.4rem"},
        ".compact .entry :is(b, .btn, .entry-name)": {"font-weight": 500},
        "@media (max-width: 40em)": {
            NAME: {"display": "block"},
            # Four short links fit in one row, and two rows are not far apart
            ".navbar nav.navigation .btn": {
                "font-size": "0.75rem",
                "min-block-size": "44px",
            },
            # From edge to edge, because the letters need the space
            "main > .band": {
                "margin-inline": "calc(50% - 50vw)",
                "padding-inline": "calc(50vw - 50%)",
                "border-radius": 0,
            },
        },
    }
