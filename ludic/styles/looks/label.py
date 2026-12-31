"""Label: what is printed on a jar of honey, and the list of prices in the window.

A small shop paid for one ink, so everything is printed in it: solid for the label, thin
for the list. All stands on an axis in the middle, inside of a thick and a thin line.
The name is on the left, the price on the right, and dots lead from one to the other.
"""

from typing import Any

from ludic.catalog.shared import BUTTON_KINDS, LARGE_TEXTS
from ludic.styles.themes import Borders, Colors, Fonts, Headers, Rounding, Theme
from ludic.styles.utils import is_dark, mix

from . import (
    NAME,
    OPENING,
    PRINTED,
    area,
    find_visible,
    get_choices,
    get_light_badges,
    get_page,
    ink,
    name_colors,
    pour,
)

DIDOT = "Didot, 'Bodoni 72', 'Bodoni MT', 'Noto Serif Display', P052, Sylfaen, serif"
BOOK = "'Iowan Old Style', 'Palatino Linotype', 'URW Palladio L', P052, serif"

# Where people read, and not where they work
PAGE = ":not(.compact *)"
SIDE = ".hero .sidebar"
SLIP = ".hero .card:has(.form)"
# What only holds others together stands on the axis of the page. Every other box is
# one of its own, and a heading in it begins where its text does.
PLAIN = "section,div:is(.stack,:not([class]))"
IN_MAIN = f":where(main,:is(main,main>section)>:is({PLAIN}))"
IN_BOX = ":where(.card, .box:not(.band), .navigation) h2"

# With ``.band``, a rule for it and for plain elements would be written twice
BAND = '[class*="box band"]'
OWN = "[class*=justify]"

TEXT = {"text-align": "center", "text-wrap": "balance"}
START = {"text-align": "start"}
AXIS = "var(--look-axis, center)"
BLOCK = {"margin-inline": "auto"}
# The only ornament of a page, for its opening and for a card that has a kind
LINE = "clamp(3px, .4vw, 5px)"
FRAME = {"outline": "1px solid", "outline-offset": f"calc({LINE} * -2)"}
FRAME |= {"border-radius": "var(--look-corner, 0)", "corner-shape": "scoop"}
KIND = f".card:is(.{', .'.join(BUTTON_KINDS)})"
# From the frame to the end of its color, the same on all four sides
EDGE = "min(2.2vw, 2rem)"
DOT = "radial-gradient(circle, currentcolor 1px, #0000 1.4px)"
DOT += " right / 5px 3px repeat-x content-box"
# Browsers count a padding for the width of the name, but not all count a flex-basis
DOTS = {"content": "var(--look-dots, '')", "flex": 1, "height": "3px"}
DOTS |= {"padding-left": ".5rem", "background": DOT}
# As a variable, the children keep their space. They are a text, which has none
FLEX = "var(--look-row, flex)"
# A few dots look like a mistake, so there are none in less than this
ENOUGH = "inset(0 0 0 calc(30rem - 1000%))"


def get_values(theme: Theme) -> dict[str, Any]:
    colors, letters = theme.colors, theme.colors.primary.darken(1)
    dark = is_dark(colors.background)
    # White next to the solid color would be cold, so the paper has a hint of it
    page = ink(colors.primary, 0.24 if dark else 0.978, 0.02 if dark else 0.01)
    return {
        "colors": Colors(
            background=page,
            card=get_page(theme, page) if dark else str(colors.card),
            text=mix(letters, colors.black),
            line=mix(letters, colors.white, 0.45),
            surface=ink(colors.primary, 0.32 if dark else 0.93, 0.022),
        ),
        "fonts": Fonts(primary=BOOK, secondary=DIDOT, size="1.075rem"),
        "headers": Headers(
            h1="clamp(2rem, 1.3rem + 3.2vw, 4.2rem)",
            h2="clamp(1.9rem, 1.6rem + 1.2vw, 2.7rem)",
            h3="1.25rem",
            weight="400",
            line_height=1.1,
        ),
        "borders": Borders(thin="1px"),
        "rounding": Rounding() * 0,
    }


def get_styles(theme: Theme) -> Any:
    primary, letters = theme.colors.primary, theme.colors.primary.darken(1)
    # As soft as the line of a field can be on every ground
    lines = [mix(letters, theme.colors.background, x) for x in (0.6, 0.7, 0.8, 1)]
    solid, on, paper, text, field = name_colors(
        theme,
        solid=primary,
        on=primary.readable(),
        paper=theme.colors.background,
        text=theme.colors.text,
        field=find_visible(theme.colors.surface, *lines, least=3.2),
    )
    book, large = theme.fonts.primary, theme.fonts.secondary
    fact = f"400 min(1.2rem + 1vw, 1.8rem, 12vw)/1.2 {large}"
    printed = area(theme, solid, on, "transparent") | {"--look-edge": "currentcolor"}
    # Inside of the frame, for an opening in the page and for one as wide as the window
    inside = f"max({EDGE} + min(8vw, 2rem), 54vw - {theme.page_width} / 2)"
    return {
        ":root": {"--ludic-field-line": field} | get_light_badges(theme),
        "body": {"font-variant-numeric": "lining-nums tabular-nums"},
        ":is(h1, h2, h3, .entry)": {"overflow-wrap": "anywhere"},
        # All stands on an axis in the middle, and a list on both of its sides
        f":is(h1, {IN_MAIN} > h2, :not(article) > h1 + p, {BAND}, "
        f"[class*=switcher] > section, body > footer){PAGE}": TEXT,
        f"{IN_MAIN} > :is(.cluster:not({OWN}), .with-anchor:has(h2), .btn, .badge)"
        f"{PAGE}": BLOCK
        | {"display": "var(--look-row, block)", "width": "fit-content"}
        | {"justify-content": "center"},
        ":is(.cluster, .with-anchor)": {"--look-row": "flex"},
        f":is(.card, .quote){PAGE}": {"text-align": AXIS},
        f":is(.band, .card) :is(.cluster, .with-anchor):not({OWN}){PAGE}": {
            "justify-content": AXIS
        },
        # The name can also be the title of the page, with a menu below it
        f"header > h1 ~ :is(p, nav, nav ul){PAGE}": BLOCK
        | {"text-align": "center", "justify-content": "center"},
        # Text below a title is a column on the axis, as wide as a form, and so are the
        # lists, whose dots would be too long to follow. One text alone is as wide as it
        # needs, so a short line is in the middle, and several have the same left edge.
        # A chart is in the middle too.
        f"{IN_MAIN} > :is(p, dl, :is(ul, ol, article):not([class]), "
        f"h3:has(+ p, + dl, + ul)){PAGE}": {
            "margin-inline": "auto",
            "width": "var(--look-wide, min(100%, 39rem))",
        },
        ".band > p:not(h1 + p)": {"max-width": "39rem"},
        "p:not(p + p, :has(+ p))": {"--look-wide": "fit-content"},
        ":is(main, main > *) > svg": BLOCK,
        f":is(.band, .card) :is(h2, h3, p):not(.cluster > *, .sidebar .card *){PAGE}": {
            "margin-inline": "var(--look-side, auto)",
            "width": "100%",
        },
        ":is(.entry, .form, .card li:has(> :is(p, div)), table, dl, details)": START,
        # A text is easier to read from the left, and its heading begins there too. So
        # do the other cards in the same row.
        ":is(.card:has(> p, > [class*=justify]:first-child), .grid:has(> .card > p))"
        ":not(.hero *)": {"--look-axis": "start", "--look-side": 0},
        # One without a price is as wide as its longest line
        f":where({BAND}, footer) :is(ul, ol):not(.card *, nav *)": BLOCK
        | {"text-align": "start", "width": "fit-content"},
        f".form{PAGE}": {"margin-inline": "var(--look-side, auto)"}
        | {"max-width": "39rem", "width": "100%"},
        # The thin lines of Didot are only for large letters
        "h3": {"font-family": book, "font-weight": "bold"},
        IN_BOX: {"font-family": book, "font-weight": "bold"}
        | {"font-size": theme.headers.h3.size},
        ":is(small, .badge, .stat > :not(.stat-value), .entry-note, "
        "th, .table th, .toc-title, body > footer)": {"font-size": "1rem"},
        ":is(blockquote, .quote blockquote)": {
            "margin-inline": "var(--look-side, auto)"
        }
        | {"font-family": book},
        ".stat > .stat-value": {"font-family": large},
        # Others only have the line of a table above them
        f".card{PAGE}": {"background": "none", "border-width": "5px 0 0"}
        | {"border-style": "double", "--ludic-colors-line": letters}
        | {"padding": "1.4rem 0 0"},
        # What is printed solid
        f":is(.navbar, {OPENING}, .box.invert, body > footer, .card.primary, {SLIP})": (
            printed
        ),
        ".btn.secondary:not(:hover, :focus)": {
            "border-color": "var(--look-edge, transparent)"
        },
        **get_choices(theme),
        **PRINTED,
        "a:not(.btn, .card)": {"color": "inherit"},
        ":is(main, footer) a:not([class], nav *)": {"text-decoration": "underline 1px"},
        ".navbar .active .btn": {"text-decoration": "underline 2px"},
        ".navbar-content b": {"font": "inherit"},
        # Above an opening, it is as small as the line of the maker on a label
        NAME: {"font": f"var(--look-name, 400 min(2.5rem, 9vw)/1) {large}"}
        | {"letter-spacing": "var(--look-air, 0)", "text-transform": "var(--look-case)"}
        | {"margin-right": "var(--look-gap, 0)"},
        ".navbar:not(.box):has(+ .band, + main > .band:first-child)": {
            "--look-name": "400 min(1.1rem + .9vw, 1.75rem, 9vw)/1.2",
            "--look-air": ".16em",
            "--look-case": "uppercase",
        },
        ".navbar:not(.box)": {"position": "static"},
        ".navbar:not(.box) > div": {"flex-direction": "column", "gap": ".4rem"}
        | {"padding-top": "1.4rem", "text-align": "center"},
        OPENING: {"position": "relative"}
        | {"padding": f"4rem {inside} clamp(3.75rem, 2.2vw + 3rem, 5rem)"},
        f"{OPENING}::before": FRAME
        | {"content": "''", "border": f"{LINE} solid"}
        | {"position": "absolute", "pointer-events": "none"}
        | {"inset": f"0 max({EDGE}, 50% - {theme.page_width} / 2) {EDGE}"},
        ".band .with-sidebar": {"align-items": "center"},
        # What is at the side stands at the foot, in one row, unless it is a picture
        f"{SIDE}:not(:has(> :is(img, svg, picture, figure, .frame)))": {
            "flex-basis": "100%",
            "max-inline-size": "none",
            "border-top": "1px solid",
            "padding-top": "1.6rem",
        },
        ":is(.hero, .hero .with-sidebar > *) > :is(img, svg)": BLOCK
        | {"max-width": "min(100%, 40rem)"},
        f":is({SIDE}:has(.form), .hero .card)": {"border": 0, "padding": 0},
        ".hero .card :is(h3, .stat-value, .cluster > b)": {"font": fact},
        f"{SIDE} > .card": {"flex-flow": "wrap", "gap": "1rem 3.5rem"}
        | {"justify-content": "center", "align-items": "last baseline"},
        f"{SIDE} :is(dl, ul)": {"min-width": "min(100%, 15rem)"},
        f"{SIDE} dt": {"font-weight": 400, "justify-content": "center"},
        # What is given ends with a comma, before the other font
        f"{SIDE} dd": {"font": f"var(--look-fact, 1em) {book}"}
        | {"justify-content": "center"},
        # Up to three pairs are as a ``Stat``, the name above the value
        "@media (min-width: 20em)": {
            f"{SIDE} dl:not(:has(> :nth-child(7)))": {
                "grid": "auto auto / auto-flow",
                "gap": "0 min(3.5rem, 6vw)",
                "--look-dots": "none",
                "--look-fact": f"{fact},",
            }
        },
        # A form is a slip of paper on the label
        SLIP: pour(theme, paper, text)
        | {"padding": "1.4rem 1.6rem 1.6rem", "--ludic-colors-primary": solid}
        | {"--ludic-colors-primary-readable": on}
        | {"--ludic-buttons-primary-line": solid},
        f"{SLIP} > *": {"flex-basis": "100%"},
        f"{SLIP} .form": {"flex-flow": "wrap", "gap": "1rem", "max-width": "none"}
        | {"align-items": "end", "--look-axis": "end"},
        f"{SLIP} .form > *": {"flex": "1 8rem", "margin": 0},
        f"{SLIP} .switcher": {"flex": "2 17rem", "gap": "1rem"},
        ".hero .switcher": {"margin-top": "2rem"},
        # Not a frame inside of the frame
        ".band :is(.message, .message > *)": {"background": "none"}
        | {"border-color": "currentcolor", "border-width": "1px 0 0"}
        | {"padding-inline": 0},
        # A notice has one ground. With two, the lower one is muddy on colored paper.
        f".message{PAGE}": {"--ludic-colors-background": theme.colors.card},
        f".message > .title{PAGE}": {"background": "none", "padding-bottom": 0},
        f".message > .title + .content{PAGE}": {"padding-top": ".2rem"},
        # Without a color, because one that is printed solid has no thick line
        KIND: FRAME
        | {"border-width": LINE, "border-style": "solid", "padding": "1.55rem"},
        f":is(.card, .card > .stack) > :is(.btn, button, .badge){PAGE}": {
            "align-self": AXIS
        },
        ".card ul": {"list-style": "none", "padding": 0},
        # Only what somebody has to do something about has a ground
        ".badge:not(.warning, .danger)": {"background": "none"} | {"padding-inline": 0},
        ".compact :is(.entry, .cluster, td, li) .message": {"font-size": "1rem"}
        | {"border-color": "transparent"},
        # A name, dots, and what belongs to it at the end of the line. A long value
        # needs all of its column, so it has no dots and starts on the left.
        ":is(dl, dl > div, dl > .cluster)": {
            "grid-template-columns": "fit-content(100%) minmax(0, auto)"
        }
        | {"gap": ".4rem 0", "align-content": "start"},
        "dl > :is(div, .cluster)": {"display": "grid"},
        ":is(dt, dd:not(:has(:nth-child(2))))": {"display": FLEX, "max-width": "none"}
        | {"align-items": "baseline", "white-space": "pre-wrap"},
        ":where(dt, dd:not(:has(:nth-child(2))), .entry-row:has(> .entry-side) "
        ".entry-name)::after": DOTS,
        ".entry-name::after": {"clip-path": ENOUGH},
        # Before the value, in a mirror, so that the free end is next to it
        "dd::after": {"order": -1, "scale": "-1 1"},
        "dd:has(:nth-child(2))": {"padding-inline-start": ".5rem"},
        f".entry{PAGE}": {"border": 0, "padding-top": 0},
        f".entry-row{PAGE}": {"gap": ".5rem"},
        f".entry-name{PAGE}": {"display": FLEX, "align-items": "baseline"},
        "table": {"border-block": f"5px double {letters}"},
        "thead th": {"font-style": "italic", "font-weight": 400},
        ":is(th, .table th)[colspan]": {"font-size": "1.3rem", "padding-top": "1.5rem"},
        # Calm, where people work
        ".compact :is(h1, h2, .stat-value)": {"font": f"bold 1.6rem/1.2 {book}"},
        # Its comma is before the other font of the name
        ".compact": {
            "--look-name": f"bold min(1.5rem, 9vw) {book},",
            "--look-gap": ".7rem",
        },
        ".compact .card h2": {"font-size": "1.4rem"},
        ".compact .entry-name": {"font-size": "1.2rem"},
        "@media (max-width: 40em)": {
            ".navbar nav .btn": {"font-size": ".875rem", "min-block-size": "2.2rem"},
        },
        # The width of a phone with large letters is for the words
        LARGE_TEXTS: {
            ":is(dl, dl > div)": {"grid-template-columns": "1fr"},
        },
        "@supports (corner-shape: scoop)": {":root": {"--look-corner": "1.4rem"}},
    }
