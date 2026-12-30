"""Blueprint: the drawing of an engineer, one sheet where everything has its place.

1. Things have a thin gray line. The thick one stands only above what people work with.
2. The color of the customer is the sheet, and not an accent. The facts on it are one
   row below a thin line.
3. A heading has a line that measures its part. Steps are numbers in circles, and values
   stand in columns.
"""

from typing import Any

from ludic.catalog.shared import KINDS, get_accent
from ludic.styles.themes import (
    Borders,
    Colors,
    Fonts,
    Header,
    Headers,
    Rounding,
    Theme,
)
from ludic.styles.utils import is_dark, mix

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
    get_yellow,
    name_colors,
)
from . import ink as make_paper

TEXT = "Inter, Roboto, 'Helvetica Neue', 'Arial Nova', 'Nimbus Sans', Arial, sans-serif"
DIN = (
    "Bahnschrift, 'DIN Alternate', 'Franklin Gothic Medium', 'Nimbus Sans Narrow', "
    "sans-serif-condensed, sans-serif"
)
TICKS = "repeating-linear-gradient(90deg, currentcolor 0 1px, #0000 1px"
RULER = (
    f"{TICKS} 0.75rem) 50% 0 / 75rem 0.4rem repeat-x, "
    f"{TICKS} 3.75rem) 50% 0 / 75rem 0.8rem repeat-x"
)
# A protractor, which is whole and stands free: a line for every third degree at its
# edge, and every fifth of them to the inner circle
DRAWING: dict[str, Any] = {
    "content": "''",
    "position": "absolute",
    "z-index": -1,
    "block-size": "min(100% - 5rem, 27rem)",
    "aspect-ratio": 1,
    "inset": "50% max(2rem, 50% - 36rem) auto auto",
    "translate": "0 -50%",
    "border": "2px solid",
    "border-radius": "50%",
    "opacity": 0.5,
    "background": "radial-gradient(closest-side, #0000 44%, currentcolor 0 45%, "
    "#0000 0), repeating-conic-gradient(from 7.35deg, currentcolor 0 0.3deg, "
    "#0000 0 3deg)",
    "mask": "radial-gradient(closest-side, #0000 93%, #000 0), "
    "radial-gradient(closest-side, #0000 44%, #000 0 45%, #0000 0), "
    "repeating-conic-gradient(from 7.35deg, #000 0 0.3deg, #0000 0 15deg), "
    "radial-gradient(closest-side, #0000 45%, #000 0)",
    "mask-composite": "add, add, intersect",
}
# The line at a heading that shows how wide the part is, with a stop at both ends
MEASURE: dict[str, Any] = {
    "content": "''",
    "flex": "1 1 0",
    "block-size": "0.7rem",
    "background": "linear-gradient(currentcolor) 50% / 100% 1px no-repeat, "
    "linear-gradient(currentcolor) 0 / 1px 100% no-repeat, "
    "linear-gradient(currentcolor) 100% / 1px 100% no-repeat",
    "opacity": 0.5,
}
# The number of a step in a circle, as at the parts of a machine
STEP: dict[str, Any] = {
    "content": "counter(list-item)",
    "position": "absolute",
    "inset": "0 auto auto 0",
    "inline-size": "1.7rem",
    "line-height": "1.7rem",
    "text-align": "center",
    "border": "2px solid",
    "border-radius": "50%",
}
PART = (
    "h2:is(section > *, .band > *)"
    ":not(.compact *, .sidebar *, .card *, .box:not(.band) *)"
)
SIGN = f":is({OPENING}, .band.invert)"
KIND = f":is(.{', .'.join(KINDS)})"
# A message there is as high as a badge
IN_ROW = ".message:is(.cluster > *, .entry *, td *, li > *)"
# What stands on the color of the sign itself
ON_SIGN = ":not(.card *, .box:not(.band) *, td *)"
# Nothing in them is wide, so there is a place for the protractor
SHORT = f"{OPENING}:has(> h1 + p):not(:has(> :not(h1, p, .btn, .cluster)))"


def get_values(theme: Theme) -> dict[str, Any]:
    first, colors = theme.colors.primary, theme.colors
    page = get_page(theme, make_paper(first, 0.98, 0.008))
    chosen = Colors(background=page, line=mix(colors.text, page, 0.32))
    if is_dark(colors.background):
        page = get_page(theme, make_paper(first, 0.2, 0.01))
        text = make_paper(first, 0.94, 0.01)
        chosen = Colors(
            background=page,
            surface=make_paper(first, 0.3, 0.02),
            card=page,
            text=text,
            line=mix(text, page, 0.32),
        )
    return {
        "colors": chosen,
        "fonts": Fonts(primary=TEXT, secondary=DIN),
        "headers": Headers(
            h1=Header("clamp(2.3rem, 1.5rem + 3.2vw, 4.25rem)"),
            h2=Header("clamp(1.6rem, 1.4rem + 0.9vw, 2.2rem)"),
            h3=Header("1.3rem"),
            weight=700,
            line_height=1.05,
        ),
        "borders": Borders(thin="1px", normal="2px", thick="4px"),
        "rounding": Rounding() * 0,
        "page_width": "72rem",
    }


def get_styles(theme: Theme) -> dict[str, Any]:
    ink, paper = theme.colors.text, theme.colors.background
    sheet, on_sheet = theme.colors.primary, theme.colors.primary.readable()
    thin, thick = f"1px solid {theme.colors.line}", f"2px solid {ink}"
    hatch = f"repeating-linear-gradient(135deg, {theme.colors.line} 0 1px, #0000 0 9px)"
    dark = is_dark(paper)
    shades = (0.3, 0.35) if dark else (0.96, 0.92)
    shade, tint, yellow = name_colors(
        theme,
        shade=get_shade_on(sheet, on_sheet),
        tint=find_visible(paper, *(make_paper(sheet, x, 0.015) for x in shades)),
        warning=get_yellow(theme.colors.warning, 0.33 if dark else 0.94),
    )
    scheme = get_scheme(theme, on_sheet)
    marks = {x: {"--look-mark": getattr(theme.colors, x)} for x in KINDS}
    # The color of a warning is brown, only its badge is amber
    amber = "var(--ludic-badges-warning)"
    marks["warning"] = {"--look-mark": amber, "background": yellow}
    marks["danger"] = {"--look-mark": "var(--ludic-badges-danger)"}
    din: Any = {"font-family": theme.fonts.secondary, "font-weight": 700}
    return {
        "body": {"--look-ruler": RULER},
        # Only for what is large. Next to a text of the same size, it is too similar
        ".stat-value, .navigation .btn": din,
        ".btn, form button, .badge, .entry-side": {"font-weight": 700},
        # The header is the small table at the edge of a drawing
        ".navbar": {"border-bottom": thin},
        f":is(.navbar.invert, {SIGN})": {
            "background": sheet,
            "color": on_sheet,
            "color-scheme": scheme,
            "accent-color": on_sheet,
            "--look-shade": shade,
        },
        ".navbar.invert": {"--ludic-field-line": on_sheet},
        **PRINTED,
        ".navbar-content": {"padding-block": 0, "gap": 0},
        ".navbar-content > :first-child": {"padding-block": "1.05rem"},
        NAME: {
            **din,
            "font-size": "1.4rem",
            "line-height": 1.1,
            "margin-inline-end": "0.4rem",
        },
        ".navbar .navigation ~ *": {
            "align-self": "center",
            "margin-inline-start": "1rem",
        },
        ".navigation .btn": {"border": 0, "align-content": "center"},
        # The sheet, and other parts on tinted paper with a ruler at the edge
        ".band": {"background": tint},
        ":is(main, body) > .band": {"background": f"var(--look-ruler), {tint}"},
        "header + main:has(> h1:first-child):not(.compact *)": {
            "background": "var(--look-ruler)"
        },
        SIGN: {
            "background": f"var(--look-ruler), {sheet}",
            "position": "relative",
            "isolation": "isolate",
            "padding-block": "clamp(2.5rem, 5vw, 4rem)",
        },
        "@media (min-width: 75em)": {
            f"{SHORT}::after": DRAWING,
            f"{SHORT} > h1": {
                "font-size": theme.headers.h1.size,
                "max-inline-size": "40rem",
            },
        },
        f"{SIGN} .btn:not(.card *)": {
            "color": "inherit",
            "background": "none",
            "border-color": "currentcolor",
        },
        f":is({SIGN} .btn:not(.card *), {FACTS} .btn).primary": {
            "color": sheet,
            "background": on_sheet,
        },
        # What is white in it, as on the page
        f"{SIGN} :is(.card, .box, input, select, textarea)": {
            "color-scheme": theme.color_scheme,
            "accent-color": get_accent(theme),
        },
        f"{SIGN} :is(a, .stat > p):not(.btn, .card *)": {"color": "inherit"},
        "h1 + p": {"font-size": "1.25rem", "max-inline-size": "40rem"},
        ".hero .with-sidebar": {
            "--_ludic-gap": "5rem",
            "row-gap": theme.sizes.xxl,
            "align-items": "center",
        },
        ".hero .switcher .stat": {
            "font-size": "1.15rem",
            "margin-block-start": "1rem",
            "border-top": "1px solid",
            "padding-block-start": "1rem",
        },
        ".hero .switcher .stat-value": {
            "font-size": "min(2rem + 1.6vw, 12vw, 3.4rem)",
        },
        ".card h2, .box:not(.band) h2": {"font-size": theme.headers.h3.size},
        PART: {
            "display": "flex",
            "align-items": "center",
            "gap": "1rem",
            "max-inline-size": "none",
        },
        f"{PART}::after": MEASURE,
        "ol:not([class]) > li:not(.entry)": {
            "position": "relative",
            "list-style": "none",
            "margin-inline-start": "calc(-1 * var(--ludic-sizes-xl))",
            "padding": "0.2rem 0 0.2rem 2.6rem",
        },
        "ol:not([class]) > li:not(.entry)::before": {**din, **STEP},
        # Things are cells that share their lines, and a place without one is hatched
        ".card, .grid:has(> .card)": {"border": thin},
        "table, ul:has(> .entry):not(.card *)": {"border-top": thick},
        "ul:has(> .entry):not(.card *)": {"padding-block-start": "0.7rem"},
        ".message": {"border": 0},
        # It must not be missed, but a note in a row is only as a badge
        f".message{KIND}": {
            "border-inline-start": "4px solid var(--look-mark)",
            "background": f"color-mix(in srgb, var(--look-mark) 14%, {paper})",
        },
        **{f".message.{kind}": rule for kind, rule in marks.items()},
        IN_ROW: {"border": 0},
        f"{SIGN} .message{ON_SIGN}": {
            "background": "none",
            "border-color": "currentcolor",
        },
        ".message a:not(.btn)": {"color": "inherit"},
        ".message > *": {"background": "none"},
        ".message > * + *": {"padding-block-start": 0},
        ".grid:has(> .card)": {"gap": "1px", "background": hatch},
        ".grid > .card": {"border-width": 0, "outline": thin},
        ".grid > .card:not([class='card'])": {
            "border-width": "2px",
            "margin": "-2px",
            "z-index": 1,
        },
        "td, th, .table :is(td, th)": {"border": thin, "padding": "0.55rem 0.8rem"},
        "tbody th[colspan]": {"background": tint},
        ".entry-name": {"font-size": "1.15rem"},
        # A heading is larger than the titles below it also in a page for work
        ".compact": {
            "--ludic-headers-h2-size": "1.6rem",
            "--ludic-headers-h3-size": "1.35rem",
        },
        "dl:not(.hero .sidebar *)": {"gap": 0},
        "dl:not(.hero .sidebar *) > :is(dt, dd)": {
            "border-bottom": thin,
            "padding": "0.35rem 1.5rem 0.35rem 0",
        },
        **get_facts(theme, {"border-top": "1px solid", "padding-block-start": "1rem"}),
        f"body {FACTS} :is(.card, .message, a, p, .badge, .btn):not(.primary)": {
            "background": "none",
            "border-color": "inherit",
            "color": "inherit",
        },
        ".hero .sidebar a:not(.btn)": {"text-decoration": "underline"},
        # On a phone, the links are only a row of words
        "@media (min-width: 48em)": {
            f"{OPENING} > h1": {"font-size": "min(1rem + 5vw, 5.6rem)"},
            ".navbar-content": {"align-items": "stretch"},
            ".navbar > div > nav.navigation": {"margin-inline": 0, "display": "grid"},
            ".navbar nav.navigation ul": {"display": "flex", "flex-flow": "wrap"},
            ".navbar nav.navigation li": {"display": "grid", "border-left": thin},
            ".navbar .nav-item:last-child": {"border-right": thin},
            ".navbar nav.navigation .btn": {"padding": "0.7rem 1.1rem"},
        },
        "@media (max-width: 40em)": {NAME: {"display": "block"}},
    }
