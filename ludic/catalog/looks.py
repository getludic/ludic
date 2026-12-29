"""The look that components of the catalog share with plain elements.

A plain ``table`` in a :class:`ludic.catalog.pages.HtmlPage` looks like
:class:`ludic.catalog.tables.Table`, and so on. Both take their values from here, so a
change of one changes the other too.

This module has no components, because every imported component adds its styles to all
pages.
"""

from typing import Any

from ludic.styles.own_layouts import OWN_LAYOUTS
from ludic.styles.themes import Theme
from ludic.styles.types import CSSProperties, GlobalStyles


def get_line(theme: Theme) -> str:
    """Get the border of tables, boxes and other areas."""
    return f"{theme.borders.thin} solid {theme.colors.light.darken(1)}"


def get_button(theme: Theme) -> CSSProperties:
    return {
        "display": "inline-block",
        "text-decoration": "none",
        "background-color": theme.buttons.background_color or theme.colors.light,
        "color": theme.buttons.color or theme.colors.black,
        "padding": f"{theme.sizes.xxxxs * 0.8} {theme.sizes.xs}",
        "border": "none",
        "border-radius": theme.rounding.normal,
        "font-size": theme.fonts.size,
        "transition": "0.1s filter linear, 0.1s -webkit-filter linear",
    }


def get_button_background(theme: Theme) -> CSSProperties:
    """Get the background of a button that is not a link."""
    return {
        "background-color": (
            theme.buttons.background_color or theme.colors.light.darken(2)
        ),
    }


def get_active_button() -> CSSProperties:
    return {
        # Darken only the background, a filter would also dim the text
        "background-image": "linear-gradient(rgb(0 0 0 / 10%), rgb(0 0 0 / 10%))",
        "text-decoration": "none",
    }


def get_disabled_button() -> CSSProperties:
    return {"filter": "opacity(50%)"}


def get_label(theme: Theme) -> CSSProperties:
    return {
        "display": "block",
        "font-weight": "bold",
        "margin-block-end": theme.sizes.xxs,
    }


def get_field(theme: Theme) -> CSSProperties:
    return {
        "inline-size": "100%",
        "max-inline-size": "none",
        "padding": f"{theme.sizes.xxxxs} {theme.sizes.xs}",
        "border": f"{theme.borders.thin} solid {theme.colors.light.darken(2)}",
        "border-radius": theme.rounding.normal,
        "box-sizing": "border-box",
        "font-size": theme.fonts.size * 0.9,
        "transition": "all 0.3s ease-in-out",
        "resize": "vertical",
        "background-color": theme.colors.white,
    }


def get_one_line_field(theme: Theme) -> CSSProperties:
    return {"height": theme.sizes.xxxxl}


def get_checkbox(theme: Theme) -> CSSProperties:
    return {"height": theme.sizes.m, "width": theme.sizes.m}


def get_placeholder(theme: Theme) -> CSSProperties:
    return {
        "color": (f"color-mix(in srgb, {theme.colors.dark} 80%, {theme.colors.white})"),
        "opacity": "1",
    }


def get_invalid_field(theme: Theme) -> CSSProperties:
    return {"border-color": theme.colors.danger}


def get_error(theme: Theme) -> CSSProperties:
    # The own color of danger is not readable on every background
    return {
        "color": (
            f"color-mix(in srgb, {theme.colors.danger} 60%, {theme.colors.black})"
        ),
    }


def get_focused_field(theme: Theme) -> CSSProperties:
    return {
        "outline": f"{theme.borders.thin} solid {theme.colors.dark}",
        "border-color": theme.colors.dark,
    }


def get_table() -> CSSProperties:
    return {"inline-size": "100%", "border-collapse": "collapse"}


def get_table_head(theme: Theme) -> CSSProperties:
    return {"background-color": theme.colors.light}


def get_table_cell(theme: Theme) -> CSSProperties:
    return {
        "border": get_line(theme),
        "padding": f"{theme.sizes.xxs} {theme.sizes.xxxs}",
    }


def get_quote(theme: Theme) -> CSSProperties:
    return {
        "background-color": theme.colors.light,
        "border-left": f"{theme.borders.thick} solid {theme.colors.light.darken(1)}",
        "margin-bottom": theme.sizes.xxs,
        "padding": f"{theme.sizes.l} {theme.sizes.m}",
    }


def get_code(theme: Theme) -> CSSProperties:
    return {
        "background-color": theme.colors.light,
        "color": theme.colors.primary.darken(1),
        "padding": f"{theme.sizes.xxxxs * 0.3} {theme.sizes.xxxxs}",
        "border-radius": theme.rounding.less,
        "font-size": theme.fonts.size * 0.9,
    }


def get_code_block(theme: Theme) -> CSSProperties:
    return {
        "color": theme.code.color,
        "border": (
            f"{theme.borders.thin} solid {theme.code.background_color.darken(1)}"
        ),
        "border-radius": theme.rounding.normal,
        "background-color": theme.code.background_color,
        "padding-block": theme.sizes.m,
        "padding-inline": theme.sizes.l,
        "font-size": theme.code.font_size,
        # The page limits text to the theme's measure, given in ch. A ch of the smaller
        # monospace font is narrower, so a code block limited by it would be narrower
        # than the paragraphs around it.
        "max-inline-size": "none",
    }


# What a page is made of. A container with a class is a component that takes care of the
# space in it, so only those without one are here. The layouts of the catalog leave the
# space inside of their children to them.
#
# A page can have thousands of elements in one list, and htmx changes it all the time.
# So no selector says ``X:has(...) > *``: for every child of X, browsers would read all
# children of X again. ``:has`` belongs to the element that gets the style. If a child
# has to know what is in its parent, the parent sets a variable, which is inherited.
_LAYOUTS = (
    ".stack, .box, .center, .cover, .cluster, .grid, .switcher, .with-sidebar, "
    ".sidebar, .card, .message, .message > .content, .tabs, .tab-panel"
)
_NOT_IN_COMPONENT = f":where(:not([class]:not(html, body, main, {_LAYOUTS}) *))"
_PLAIN = (
    ":where(:where(header, footer, nav, section, article, aside, div):not([class]))"
)
_GROUP = ":where(div, section, article, aside):where(:not([class]))"
_CONTAINER = f":where(main, .stack, {_PLAIN})"
_CONTENT = (
    ":not(main, header, footer, nav, section, article, aside, div, dialog, script, "
    "style, template, noscript, link, tbody, tr, td, th, li, dt, dd, option)"
)
# There is something else than containers in it, at most three levels deep, or there is
# only a text. A page of layouts from the catalog has its own space around.
_IS_AREA = (
    f":where(:has(> {_CONTENT}, > {_CONTAINER} > {_CONTENT}, "
    f"> {_CONTAINER} > {_CONTAINER} > {_CONTENT}), :not(:has([class]), :empty))"
)
_BODY = f":where(body:where(:has(> {_CONTENT}), :not(:has(*), :empty)))"
# An element around the whole page, such as div(header(...), main(...))
_WRAPPER = (
    f":where(body > div:not([class]):has(> main, > header, > footer)"
    f":not(:has(> {_CONTENT})))"
)
# The parents of elements with a space between them
_PARENT = (
    ":where(body, main, :where(header, footer, section, article, aside, div)"
    f":not([class])){_NOT_IN_COMPONENT}"
)
# The only parent with ``:has``, for elements that are seldom there
_MIXED_PARENT = f":where({_PARENT}:where(:has(> {_CONTENT})), :where(main){_IS_AREA})"

_BUTTON_TYPES = "[type=submit], [type=reset], [type=button]"
_BUTTONS = (
    f":where(button, input:where({_BUTTON_TYPES}))"
    ":where(:not(.btn, .copy-button, .color-scheme-toggle))"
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
# Values that the types of the properties do not know
_INHERIT: Any = "inherit"
_BELOW_BASELINE: Any = "-0.25em"
_NAV = ":where(nav:not([class]))"
# A form with nothing but a button, such as to delete something
_ACTIONS = (
    ":where(form:not(.form, :has(> :not(button, input[type=hidden]))))"
    ":where(:has(> button))"
)


def _with_variables(rule: dict[str, str]) -> Any:
    """Get a rule with CSS variables, which the types of the properties do not know."""
    return rule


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
        return "thead, input, select, textarea"
    return (
        f"thead, input:not({_BUTTON_TYPES}), select, textarea, blockquote, "
        "pre:not(.code-block > *)"
    )


def get_texts(theme: Theme) -> CSSProperties:
    """Get the font and the color of a text."""
    return {
        "font-family": theme.fonts.primary,
        "font-size": theme.fonts.size,
        "color": theme.colors.dark,
    }


def get_narrow_elements(theme: Theme) -> GlobalStyles:
    """Get the rules of plain elements for phones, see ``HtmlPage``."""
    if not theme.style_plain_elements:
        return {}
    return {
        # A wide table scrolls and not the whole page
        ":where(table:not(.table > *))": {
            "display": "block",
            "overflow-x": "auto",
        },
    }


def get_printed_elements() -> GlobalStyles:
    """Get the rules of plain elements for paper, see ``HtmlPage``.

    Paper has its own margins, and a wide table needs the place.
    """
    return {
        (
            ":where(body)",
            f":where(body, body > div:not([class])) > {_CONTAINER}",
        ): {
            "padding-inline": "0",
        },
        ":where(body, main, .stack, :not([class])) > :where(.navbar)": {
            "margin-inline": "0",
        },
    }


def get_plain_elements(theme: Theme) -> GlobalStyles:
    """Get the rules that make plain elements look like components of the catalog.

    They have no specificity, so everything else is stronger, whatever the order is.
    Only pseudo-elements add their own, because ``:where`` cannot contain them.
    """
    gap = theme.sizes.xl
    small_gap = theme.sizes.xxs
    space = f"{theme.sizes.l} {theme.sizes.xxl}"
    in_space = {
        "--ludic-center": "0px",
        "--ludic-navbar": (
            f"calc(-1 * {theme.sizes.l}) calc(-1 * {theme.sizes.xxl}) 0"
        ),
    }
    row: CSSProperties = {
        "display": "flex",
        "flex-wrap": "wrap",
        "align-items": "center",
        "gap": f"{small_gap} {theme.sizes.m}",
    }
    return {
        # Browsers have another font for these, everything else inherits it.
        ":where(button, input, select, textarea, optgroup)": {
            "font-family": "inherit",
            "font-size": "inherit",
            "line-height": _INHERIT,
            "color": theme.colors.dark,
        },
        # Space around the page. Either the body has it, or what is directly in it, or
        # in an element around the whole page. Variables are inherited, so the children
        # know what the parent did. Only one rule has :has for many elements.
        _BODY: _with_variables(
            {
                "padding": space,
                "--ludic-space": "0",
                "--ludic-body-gap": str(gap),
                **in_space,
            }
        ),
        f":where(body) > {_CONTAINER}": _with_variables(
            {"--ludic-own-space": f"var(--ludic-space, {space})"}
        ),
        f":where(body > div:not([class])) > {_CONTAINER}": _with_variables(
            {"--ludic-own-space": "var(--ludic-inner-space, 0)"}
        ),
        _PARENT: _with_variables({"--ludic-gap": "0"}),
        f":where(body, body > div:not([class])) > {_CONTAINER}{_IS_AREA}": (
            _with_variables(
                {
                    "padding": "var(--ludic-own-space)",
                    "--ludic-gap": str(gap),
                    **in_space,
                }
            )
        ),
        # After the rule above, because browsers are very slow with :has in :not
        _WRAPPER: _with_variables(
            {
                "padding": "0",
                "--ludic-inner-space": f"var(--ludic-space, {space})",
                "--ludic-gap": "0",
                "--ludic-center": "initial",
                "--ludic-navbar": "initial",
            }
        ),
        # Paragraphs in any component, except for layouts with columns
        (
            ":where(p + p)"
            ":where(:not(:where(li, .cluster, .grid, .switcher, .with-sidebar) > *))"
        ): {
            "margin-block-start": theme.sizes.m,
        },
        # Space between elements, the same as in Stack. It depends on the neighbours if
        # there can be many of them.
        (
            (
                f"{_PARENT} > :where(* + {_CONTENT}, {_CONTENT} + :where(main, "
                "header, footer, nav, section, article, aside, div))"
            ),
            f"{_PARENT}:where(:not(body)) > {_GROUP} + {_GROUP}",
            ":where(fieldset) > :where(*) + :where(*)",
            (
                f":where(blockquote:not([class])){_NOT_IN_COMPONENT} > :where(*) + "
                ":where(*)"
            ),
            (
                f":where(details:not([class])){_NOT_IN_COMPONENT} > :where(*) + "
                ":where(*)"
            ),
        ): {
            "margin-block-start": gap,
        },
        # The same in a form, unless it is a row
        ":where(form:not(nav *)) > :where(*) + :where(*)": {
            "margin-block-start": f"var(--ludic-form-gap, {gap})",
        },
        # An element with a class can be a component next to other components, which has
        # the space only if there is something else in the parent too. The parent says
        # that with a property.
        f"{_PARENT}:where(:has(> {_CONTENT}))": _with_variables(
            {"--ludic-gap": str(gap)}
        ),
        f":where(body) > {_GROUP} + {_GROUP}": {
            "margin-block-start": "var(--ludic-body-gap, 0)",
        },
        f"{_PARENT} > :where(*) + :where([class])": {
            "margin-block-start": "var(--ludic-gap)",
        },
        # An element without a class can be such a parent itself, so its property is not
        # the one of its parent. It is seldom next to a component.
        f"{_MIXED_PARENT} > :where([class]) + {_PLAIN}": {
            "margin-block-start": gap,
        },
        # An inline element cannot have the space, so the one before it has it
        (
            f"{_PARENT} > :where(h1, h2, h3, p, ul, ol, dl, table, form)"
            ":where(:has(+ :where(a, span)))"
        ): {
            "margin-block-end": gap,
        },
        (
            f":where(label) + {_FIELDS}",
            f"{_CHOICES} + :where(label)",
            ":where(fieldset) > :where(legend) + :where(*)",
            ":where(form) > :where(input[type=hidden]) + :where(*)",
        ): {
            "margin-block-start": "0",
        },
        (
            f":where(label) > {_FIELDS}",
            f":where(label, br) + {_CHOICES}",
            f":where({_FIELDS}, label:has(> {_FIELDS})) + :where(p, small, span)",
            ":where(figure:not([class])) > :where(figcaption)",
            ":where(details:not([class])) > :where(summary) + :where(*)",
            (
                ":where(form, fieldset, :where(form, fieldset) > div) > "
                f"{_CHOICE} + {_CHOICE}"
            ),
        ): {
            "margin-block-start": small_gap,
        },
        # Forms
        _ROW_FORM: _with_variables(
            {"display": "flex", "gap": str(small_gap), "--ludic-form-gap": "0"}
        ),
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
        # A line for every choice, otherwise a box could be next to the label of another
        (
            f":where({_CHOICES} + label:not(.form-field *, .tab-label, :has(+ br)))"
            "::after"
        ): {
            "content": r"'\a'",
            "white-space": "pre",
        },
        _FIELDS: get_field(theme),
        f":where({_FIELDS}:not(textarea))": get_one_line_field(theme),
        f":where(nav {_FIELDS}, td > select)": {
            "inline-size": "auto",
        },
        **(
            {f"{_FIELDS}::placeholder": get_placeholder(theme)}
            if theme.color_scheme == "dark"
            else {}
        ),
        f":where({_FIELDS}[aria-invalid=true])": get_invalid_field(theme),
        (
            ":where(:where([aria-invalid=true], label:has(> [aria-invalid=true]))"
            " + :where(p, small, span))"
        ): {
            "display": "block",
            **get_error(theme),
        },
        f":where({_FIELDS}:focus-visible)": get_focused_field(theme),
        ":where(fieldset)": {
            "padding": theme.sizes.m,
            "border": get_line(theme),
            "border-radius": theme.rounding.more,
        },
        ":where(legend)": {
            "padding-inline": theme.sizes.xxxxs,
            "font-weight": "bold",
        },
        _BUTTONS: {
            **get_button(theme),
            **get_button_background(theme),
            "cursor": "pointer",
        },
        f"{_BUTTONS}:where(:hover, :focus)": get_active_button(),
        f"{_BUTTONS}:where(:disabled)": {
            **get_disabled_button(),
            "cursor": "default",
        },
        _ACTIONS: {
            "display": "inline-block",
            "margin-inline-end": small_gap,
        },
        f":where(a, span, button) + :where({_BUTTONS}, {_ACTIONS})": {
            "margin-inline-start": small_gap,
        },
        f":where(form > button + {_BUTTONS})": {
            "margin-inline-start": f"var(--ludic-form-gap, {small_gap})",
        },
        # In a narrow cell, the second one can be below the first one, so the space is
        # after the first one
        f":where(td > button:has(+ :where({_BUTTONS}, form)))": {
            "margin-inline-end": small_gap,
        },
        f":where(td > button + :where({_BUTTONS}, form))": {
            "margin-inline-start": "0",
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
        # Tables
        # As wide as it needs, but not narrower than a text. Only Chromium knows
        # ``calc-size``. The others skip it and take the first rule for a table with
        # eight columns or more, because the content of a smaller one can be narrower.
        # With ``td`` in it, WebKit would read the whole table again for every new row.
        ":where(table:has(> thead > tr > th:nth-child(8)))": {
            "max-inline-size": "max-content",
        },
        ":where(table)": {
            **get_table(),
            "max-inline-size": f"calc-size(max-content, max(size, {theme.measure}))",
        },
        ":where(thead)": get_table_head(theme),
        ":where(th, td)": get_table_cell(theme),
        # Texts
        ":where(blockquote:not([class]))": get_quote(theme),
        ":where(code, kbd, samp):where(:not(pre *))": get_code(theme),
        ":where(pre:not(.code-block > *))": get_code_block(theme),
        ":where(mark)": {
            "background-color": theme.colors.warning.lighten(1),
            "color": theme.colors.warning.lighten(1).readable(),
        },
        ":where(hr)": {
            "border": "none",
            "border-block-start": get_line(theme),
        },
        ":where(summary)": {
            "cursor": "pointer",
            "font-weight": "bold",
        },
        # Menus
        f":where({_NAV}, {_NAV} > :where(ul, ol), {_NAV} form)": row,
        f"{_NAV} > :where(ul, ol)": {
            "padding": "0",
            "list-style": "none",
        },
        f"{_NAV} > * > :where(li + li)": {
            "margin-block-start": "0",
        },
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
        # It goes over the whole width also next to plain elements
        ":where(body, main, .stack, :not([class])) > :where(.navbar)": {
            "margin": "var(--ludic-navbar, 0)",
        },
        ":where([class]:not(html, body, main, .stack)) :where(.center)": (
            _with_variables({"--ludic-center": "initial"})
        ),
        # A display from above would show what the page hides
        ":where([hidden]:not([hidden=until-found]))": {
            "display": "none",
        },
    }
