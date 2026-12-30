"""Newspaper: the front page, printed in black on coloured paper.

Some papers have a color of their own, so people find theirs on the table. The size of
a headline says how important something is, and not a box. Everything stands in columns
with a thin line between them, and a thick one begins the next part.
"""

from typing import Any

from ludic.catalog.shared import LARGE_TEXTS
from ludic.styles.themes import Borders, Colors, Fonts, Headers, Rounding, Theme
from ludic.styles.utils import is_dark, mix

from . import (
    NAME,
    OPENING,
    PRINTED,
    find_visible,
    get_light_badges,
    ink,
    name_colors,
)

CHARTER = "Charter, 'Bitstream Charter', 'Sitka Text', Cambria, serif"
PART = "section:not(.compact *)"
TOP = ":is(main, main > article) > h2:not(.compact *)"
PAGE = ":not(.compact *)"
COLUMNS = f":is(.grid, .switcher, .with-sidebar){PAGE}"
MENU = f"body > .with-sidebar{PAGE}"
IN_BOX = ":is(.card, .box:not(.band), .navigation, nav) h2"
# With ``invert``, an opening keeps its dark area, and a card there its paper
LIGHT = f"{OPENING}:not(.invert)"
# An opening with a text and perhaps a few facts, and without a form or a picture
OPEN = ".hero:not(.invert, :has(.form, .sidebar :is(img, svg)))"
FACTS = f"{OPEN} .sidebar"
# A message in a row is one of the badges there
ROW = ":is(.entry, .cluster, td, li) .message"
NOTICE = f".message:not({ROW}){PAGE}"


def get_values(theme: Theme) -> dict[str, Any]:
    colors, primary = theme.colors, theme.colors.primary
    dark = is_dark(colors.background)
    return {
        "colors": Colors(
            background=ink(primary, 0.3 if dark else 0.945, 0.018),
            surface=ink(primary, 0.35 if dark else 0.9, 0.028),
            card=str(colors.card),
            line=mix(colors.black, colors.white, 0.4),
            text=str(colors.black),
        ),
        "fonts": Fonts(primary=CHARTER, secondary=CHARTER, size="1.075rem"),
        "headers": Headers(
            h1="clamp(2.2rem, 1.2rem + 3.9vw, 4.6rem)",
            h2="clamp(1.8rem, 1.5rem + 1.1vw, 2.5rem)",
            h3="1.4rem",
            weight="700",
            line_height=1.04,
            letter_spacing="-0.022em",
        ),
        "borders": Borders(thin="1px"),
        "rounding": Rounding() * 0,
        "page_width": "70rem",
    }


def get_styles(theme: Theme) -> Any:
    colors, primary = theme.colors, theme.colors.primary
    text, line = colors.text, f"1px solid {colors.line}"
    # What is dark has the color of the customer, as much of it as is readable. With
    # 5.5, a quiet button on it still has 4.5.
    shades = [mix(primary, text, x) for x in (0.5, 0.4, 0.3, 0.2, 0)]
    # As soft as the line of a field can be on every ground
    lines = [mix(text, colors.background, x) for x in (0.5, 0.6, 0.7, 1)]
    [work, field, solid] = name_colors(
        theme,
        work=mix(colors.background, colors.card, 0.3),
        field=find_visible(colors.surface, *lines, least=3.2),
        solid=find_visible(colors.surface, *shades, least=5.5),
    )
    kinds = {x: mix(getattr(colors, x), text, 0.6) for x in ("info", "success")}
    name = {"font-weight": 900, "letter-spacing": "-0.025em", "line-height": 1}
    # One headline is the heaviest, unless the application says how heavy they are
    headline = {"h1": {"font-weight": 900}} if theme.headers.weight == "700" else {}
    return {
        ":root": {"--ludic-field-line": field} | get_light_badges(theme),
        **headline,
        "small, .badge, .entry-note, .stat > *, th, .table th, .toc-title, "
        "body > footer": {"font-size": "1rem"},
        ".btn, button": {"font-weight": 700},
        "a:not(.btn, .card)": {"color": "inherit"},
        ":is(main, footer) a:not([class], nav *)": {"text-decoration": "underline 1px"},
        # Not next to a badge, where it would get as narrow as one letter
        "b:not(.flex-nowrap > *)": {"overflow-wrap": "anywhere"},
        # The name is the title of the paper, above a double line
        ".navbar:not(.box)": {"border-bottom": f"6px double {text}"},
        ".navbar:not(.box) > .navbar-content": {"align-items": "baseline"}
        | {"padding-block": "1.3rem 0.8rem"},
        NAME: name | {"font-size": "clamp(2rem, 1.6rem + 1.6vw, 2.6rem)"},
        # Two lines are enough for a part, as those of a table
        ".box:not([class*=' '])": {"background": "none", "border-width": "1px 0"}
        | {"padding-inline": 0},
        ".box.invert": {"background-color": solid, "border-color": solid},
        ".navbar .btn": {"background": "none", "color": "inherit"},
        ".navbar .active .btn": {"text-decoration": "underline 3px"},
        "body > footer": {"border-top": f"0.6rem solid {text}"},
        # An address breaks before it, and not in the middle
        "body > footer a": {"display": "inline-block", "overflow-wrap": "anywhere"},
        # A thin line over the whole width, and a thick one where the reading begins
        f"{PART}:has(> h2), {TOP}": {"border-top": f"1px solid {text}"},
        f":is({PART} > h2, {TOP})::before": {"content": "''"}
        | {"display": "block", "width": "4.5rem", "height": "0.6rem"}
        | {"margin-bottom": "1.1rem", "background": primary},
        LIGHT: {"background": "none", "padding-block": "2rem 1rem"},
        f"{OPENING} p:not(.stat *, .sidebar *, .message *), h1 + p{PAGE}": {
            "font-size": "1.3rem",
            "line-height": 1.4,
        },
        # Columns with lines between them, which are a pixel longer, so that they meet.
        # They begin inside of a frame. Those at the edges are cut off, and with them
        # the ring of the focus, unless something has it.
        f":where({COLUMNS})": {"--_ludic-gap": "2.75rem"},
        COLUMNS: {"clip-path": "inset(-0.4rem 0)"}
        | {"--column": "calc(var(--_ludic-gap) / -2)"},
        f"{COLUMNS}:focus-within": {"clip-path": "inset(-0.4rem)"},
        # A menu next to the page has the space of the page around it
        f"{MENU}, {MENU}:focus-within": {"clip-path": "inset(-0.4rem) content-box"},
        f"{COLUMNS} > *": {"position": "relative", "--frame": "0px"},
        f"{COLUMNS} > :is(.card[class*=' '], .box:not(.transparent))": {
            "--frame": "1px"
        },
        f"{COLUMNS} > *::before": {"content": "''", "position": "absolute"}
        | {"inset": "calc(var(--column) - var(--frame))"}
        | {"margin": "0 -1px -1px 0"}
        | {"border": f"solid {colors.line}", "border-width": "1px 0 0 1px"}
        | {"pointer-events": "none"},
        IN_BOX: {"font-size": theme.headers.h3.size},
        # A card is a column, unless it has a kind or a class of its own
        f".grid .card:not([class*=' ']){PAGE}": {"background": "none"}
        | {"border": 0, "padding": 0},
        f"h2 + {COLUMNS}": {"margin-top": "1.8rem"},
        f"{OPENING} .switcher": {"margin-top": "2rem"},
        # What is at the side of the opening is a column too
        f"{LIGHT} .card": {"background": "none", "border": 0}
        | {"border-top": f"5px solid {text}", "padding": "0.9rem 0 0"},
        # Only one line above what has its own
        f"{OPENING} .with-sidebar > *::before, {COLUMNS} > section:has(> h2)::before": {
            "border-top-width": 0
        },
        # Facts are the line with the date and the weather below the name of the paper
        f"{OPEN} .with-sidebar": {"--_ludic-gap": "2.25rem"},
        FACTS: {"flex-basis": "100%", "max-inline-size": "none"}
        | {"border": f"solid {colors.line}", "border-width": "1px 0 0"}
        | {"padding-top": "1rem"},
        "@media (min-width: 48em)": {
            f"main > {OPEN}:has(.sidebar)": {"padding-top": 0},
            FACTS: {"order": -1, "border-width": "0 0 1px", "padding": "0.9rem 0"},
            f"{FACTS} dl": {"display": "flex", "flex-wrap": "wrap"},
            f"{FACTS} dd:not(:last-child)": {"padding-inline-end": "2.5rem"},
        },
        f"{FACTS}::before": {"content": "none"},
        # All in one size, with the same space between them, and only the values bold
        f"{FACTS} > .card": {"border": 0, "padding": 0, "flex-flow": "wrap"}
        | {"align-items": "baseline", "gap": "0.3rem 2.5rem"},
        f"{FACTS} :is(h2, h3, .stat-value, dd)": {"font-size": "1rem", "margin": 0}
        | {"font-weight": 700, "letter-spacing": 0},
        f"{FACTS} .stat": {"display": "flex", "gap": "0.5rem"}
        | {"align-items": "baseline"},
        f"{FACTS} dl": {"row-gap": "0.3rem"},
        f"{FACTS} :is(dt, dd)": {"border": 0, "padding": 0, "font-size": "1rem"},
        f"{FACTS} dt": {"font-weight": 400, "padding-inline-end": "0.5rem"},
        ".stat > .stat-value": {"margin-block": "0.2rem"}
        | {"font-size": "clamp(1.9rem, 1.6rem + 1.3vw, 2.6rem)"},
        # A notice is between two lines, with its texts side by side if there is place
        NOTICE: {"background": "none", "border-width": "1px 0", "display": "flex"}
        | {"flex-wrap": "wrap", "gap": "0.2rem 2.5rem", "padding-block": "0.9rem"},
        f"{NOTICE} > *": {"background": "none", "padding": 0},
        f"{NOTICE} > .content": {"flex": "1 1 24rem", "text-wrap": "balance"}
        | {"max-width": f"calc({theme.measure} * 1.25)"},
        **{
            f".message.{x}:not(.band *, .compact *)": {
                "border-color": getattr(colors, x)
            }
            for x in ("warning", "danger")
        },
        ROW: {"border-color": "transparent", "font-size": "1rem"},
        "dl": {"gap": 0, "align-content": "start"},
        "dt, dd": {"border-top": line, "padding": "0.45rem 1rem 0.45rem 0"}
        | {"max-width": "none"},
        "thead": {"border-top": f"4px solid {text}"},
        ":is(th, .table th)[colspan]": {
            "font-size": "1.25rem",
            "padding-top": "1.6rem",
        },
        ":is(tr, .table tr) > :first-child": {"padding-inline-start": 0},
        ":is(tr, .table tr) > :last-child": {"padding-inline-end": 0},
        # Only what somebody has to do something about has a ground
        ".badge:not(.warning, .danger)": {"background": "none"}
        | {"padding-inline": 0, "color": "inherit"},
        **{
            f".badge.{x}:not(.box.invert *)": {"font-weight": 700} | {"color": color}
            for x, color in zip(kinds, name_colors(theme, **kinds), strict=True)
        },
        # A long text has columns too, and what is not a text goes over both of them
        "@media (min-width: 62em)": {
            "main > article": {"columns": "2", "column-gap": "2.5rem"}
            | {"column-rule": line, "orphans": 3, "widows": 3},
            "main > article > *": {"margin-block": "0 1.1rem"},
            "main > article > :not(p, h3, h4, ul, ol), article > h1 + p": {
                "column-span": "all",
                "margin-bottom": "1.4rem",
            },
            "main > article > * + :not(p, h3, h4, ul, ol)": {"margin-top": "2rem"},
        },
        # Calm, where people work
        ".compact": {"--ludic-colors-background": work},
        ".compact :is(h1, h2)": {"font-size": "1.6rem"},
        ".compact .card h2": {"font-size": "1.35rem"},
        ".compact .entry-name": {"font-size": "1.2rem"},
        ".compact .entry-row": {"padding-block": "0.3rem"},
        f".compact :is(.stat-value, {NAME})": {"font-size": "1.5rem"},
        f".compact {NAME}": {"margin-right": "0.7rem"},
        "@media (max-width: 40em)": {
            NAME: {"display": "block"},
            ".navbar nav .btn": {"font-size": "0.875rem", "min-block-size": "2.2rem"},
        },
        # The width of a phone with large letters is for the words
        LARGE_TEXTS: {
            COLUMNS: {"--_ludic-gap": "9.5vw"},
            NAME: {"font-size": "11vw"},
        },
        **PRINTED,
    }
