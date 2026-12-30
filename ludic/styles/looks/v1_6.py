"""1.6: how pages looked before Ludic 1.7, for applications that are finished.

It goes away in Ludic 2.0, so do not make anything new for it.

It is not a design for a new page. The values and the rules for components work as in
the other looks. The rules for plain elements are here instead of those of the catalog,
and not on top of them.

What is new in 1.7, such as ``Badge``, has the look of 1.7 in these colors.
"""

from typing import Any

from ludic.catalog import shared
from ludic.catalog.shared import (
    _ACTIONS,
    _BELOW_BASELINE,
    _BUTTONS,
    _CHOICE,
    _CHOICES,
    _FIELDS,
    _ROW_FORM,
    BUTTON_KINDS,
    KINDS,
)
from ludic.styles.own_layouts import OWN_LAYOUTS
from ludic.styles.themes import Colors, Fonts, Header, Headers, Theme
from ludic.styles.types import Color, ColorRange, SizeClamp
from ludic.styles.variables import name_value

_LAYOUTS = (
    ".stack, .box, .center, .cover, .cluster, .grid, .reel, .switcher, .with-sidebar, "
    ".sidebar, .card, .message, .message > .content, .tabs, .tab-panel"
)
_PLAIN = (
    ":where(:where(header, footer, nav, section, article, aside, div):not([class]))"
)
_GROUP = ":where(div, section, article, aside):where(:not([class]))"
_CONTAINER = f":where(main, .stack, {_PLAIN})"
_CONTENT = (
    ":not(main, header, footer, nav, section, article, aside, div, dialog, script, "
    "style, template, noscript, link, tbody, tr, td, th, li, dt, dd, option)"
)
_IS_AREA = (
    f":where(:has(> {_CONTENT}, > {_CONTAINER} > {_CONTENT}, "
    f"> {_CONTAINER} > {_CONTAINER} > {_CONTENT}), :not(:has([class]), :empty))"
)
_BODY = f":where(body:where(:has(> {_CONTENT}), :not(:has(*), :empty)))"
_WRAPPER = (
    f":where(body > div:not([class]):has(> main, > header, > footer)"
    f":not(:has(> {_CONTENT})))"
)
_NOT_IN_COMPONENT = f":where(:not([class]:not(html, body, main, {_LAYOUTS}) *))"
_PARENT = (
    ":where(body, main, :where(header, footer, section, article, aside, div)"
    f":not([class])){_NOT_IN_COMPONENT}"
)
_MIXED_PARENT = f":where({_PARENT}:where(:has(> {_CONTENT})), :where(main){_IS_AREA})"
_NAV = ":where(nav:not([class]))"

# Their light colors are too pale for a text such as the note of ``Stat``
_PALE_KINDS = ("info", "success", "warning")
_KINDS = ", ".join(f".{kind}" for kind in BUTTON_KINDS)


def get_values(theme: Theme) -> dict[str, Any]:
    values: dict[str, Any] = {
        "headers": Headers(
            h1=Header(size=SizeClamp(2, 1.5, 3.3)),
            h2=Header(size=SizeClamp(1.5, 1.3, 2.8)),
            h3=Header(size=SizeClamp(1.2, 0.8, 2.2)),
            h4=Header(size=SizeClamp(1, 0.6, 1.8)),
            h5=Header(size=SizeClamp(0.7, 0.5, 1.3)),
            h6=Header(size=SizeClamp(0.5, 0.4, 1.1)),
            line_height=round(theme.line_height * 0.9, 2),
        ),
        "fonts": Fonts(
            primary="Helvetica Neue, Helvetica, Arial, sans-serif",
            secondary="Georgia, serif",
            monospace="Space Mono, Roboto Mono, monospace",
        ),
        "page_width": "100%",
    }
    page = Color(theme.colors.background)
    if theme.color_scheme == "dark":  # The other colors are the same
        values["colors"] = Colors(card=page)
    else:
        values["colors"] = Colors(
            card=page,
            primary=ColorRange(["#276662", "#4ecdc4", "#dbf5f3"], text="#237a74"),
            success=ColorRange(["#637a32", "#c7f464", "#eefbd0"]),
            info=ColorRange(["#978801", "#fce303", "#fef9cc"]),
            warning=ColorRange(["#7e4801", "#fc9003", "#fee8cc"]),
            danger=ColorRange(["#711414", "#e32929", "#f9d4d4"]),
            light=Color("#f2f2f2"),
            dark=Color("#414549"),
        )
    return values


def _get_button_background(theme: Theme) -> Any:
    """Get the background of a button. The one of a link is lighter."""
    return theme.buttons.background_color or theme.colors.light.darken(2)


def _get_padding(theme: Theme) -> str:
    return f"{theme.sizes.xxxxs * 0.8} {theme.sizes.xs}"


def _get_line(theme: Theme) -> str:
    return f"{theme.borders.thin} solid {theme.colors.line}"


def _get_field(theme: Theme) -> dict[str, Any]:
    return {"font-size": theme.fonts.size * 0.9, "height": theme.sizes.xxxxl}


def _get_select(theme: Theme) -> dict[str, Any]:
    return {
        "appearance": "auto",
        "background-image": "none",
        "padding-inline-end": theme.sizes.xs,
    }


def _get_quote(theme: Theme) -> dict[str, Any]:
    return {
        "background-color": theme.colors.surface,
        "border-left": f"{theme.borders.thick} solid {theme.colors.line}",
        "margin-bottom": theme.sizes.xxs,
        "padding": f"{theme.sizes.l} {theme.sizes.m}",
    }


def _get_kind_text(theme: Theme, kind: str) -> Any:
    own = getattr(theme.colors, kind)
    color = own.text
    if own.palette is None:  # As in ``get_kind_text`` for a dark page
        shade = own if theme.color_scheme == "dark" else own.darken()
        color = f"color-mix(in srgb, {shade} 60%, {theme.colors.black})"
    return name_value(theme, f"old-{kind}-text", color)


def get_styles(theme: Theme) -> dict[str, Any]:
    colors, sizes = theme.colors, theme.sizes
    background = _get_button_background(theme)
    link = theme.buttons.background_color or colors.light
    line = _get_line(theme)
    titles = {kind: getattr(colors, kind).lighten(1) for kind in KINDS}
    checkbox = ".form-field:has(> label + input[type=checkbox])"
    choice = ".choice-field:has(> input[type=checkbox])"
    size = theme.fonts.size
    kinds = {f"--ludic-{x}-color": _get_kind_text(theme, x) for x in _PALE_KINDS}
    return {
        ":root": {"--ludic-field-line": colors.light.darken(2), **kinds},
        "html": {"text-wrap": "wrap", "accent-color": "auto"},
        "h1, h2, h3, h4, h5, h6": {"text-wrap": "wrap"},
        "td.text-align-right, th.text-align-right": {"white-space": "normal"},
        # Buttons
        ".btn": {
            "border": "none",
            "font-size": size,
            "font-weight": "400",
            "padding": _get_padding(theme),
        },
        f"a.btn:not({_KINDS}, .invert *, .navigation *)": {
            "background-color": name_value(theme, "look-link", link),
        },
        f".btn:not(a, {_KINDS}, .invert *, .navigation *)": {
            "background-color": background,
            "color": theme.buttons.color or colors.black,
        },
        ".btn.small": {
            "font-size": size * 0.9,
            "padding": f"{sizes.xxxxs * 0.6} {sizes.xxs}",
        },
        ".btn.large": {
            "font-size": size * 1.2,
            "padding": f"{sizes.xxxxs} {sizes.m}",
        },
        ".btn.secondary": shared.get_filled_button(colors.secondary),
        ".btn.secondary:is(:hover, :focus)": shared.get_active_button(),
        ".active .btn:not(.navigation *)": {
            "background-color": colors.text,
            "color": colors.background,
        },
        # Layouts
        ".stack > :is(button, .btn)": {"inline-size": "100%"},
        (
            ".stack:not(.tiny, .small, .large, .recursive, [class*=gap-], "
            "[style*=-gap]) > :is(* + h2, :is(h1, h2, h3, h4, h5, h6) + *, "
            "details + details)"
        ): {"margin-block-start": sizes.xl},
        ".box:not(.transparent) :is(a, h1, h2, h3, h4, .code):not(.btn, .invert *)": {
            "color": "inherit"
        },
        ".box.invert :is(thead, blockquote)": {"color": colors.text},
        ".card > :is(button, .btn)": {"align-self": "stretch"},
        ".card > :last-child": {"margin-block-start": "0"},
        ".card > .cluster:not(.flex-nowrap) > :is(h2, h3, h4)": {"flex": "initial"},
        # Forms
        ".form-field :is(input, select):not([type=checkbox], [type=radio])": (
            _get_field(theme)
        ),
        ".form-field :is(input, textarea)": {"font-size": size * 0.9},
        ".form-field input[type=radio]": {"width": "auto"},
        f".form-field {shared.SELECT}": _get_select(theme),
        ".form-field [aria-invalid=true]": {
            "box-shadow": "none",
            "background-color": colors.card,
        },
        ".form-field [aria-invalid=true]::placeholder": {
            "color": "var(--ludic-placeholder-color)",
        },
        ".form-field :disabled": {"filter": "none"},
        f"{checkbox}, {choice}": {"display": "block"},
        f"{checkbox} > input": {"margin-block": f"{sizes.xxxxs} 0"},
        f"{choice} > input": {"margin-block": "0"},
        f"{checkbox} > label": {
            "font-weight": "bold",
            "margin-block-end": sizes.xxs,
        },
        f"{choice} > label": {
            "font-weight": "bold",
            "margin-block": f"{sizes.xxxxs} {sizes.xxs}",
        },
        # Messages
        ".message": {
            "background-color": colors.background,
            "border-color": colors.line,
            "border-radius": theme.rounding.less,
            "color": colors.text,
            "font-size": size * 0.9,
            "inline-size": "auto",
        },
        ".message > :is(.title, .content)": {"padding": f"{sizes.s} {sizes.l}"},
        ".message > .title": {
            "background-color": colors.surface,
            "border-radius": "0",
            "color": colors.surface.readable(),
            "font-weight": "400",
        },
        **{
            f".message.{kind}": {
                "background-color": colors.background,
                "border-color": getattr(colors, kind),
            }
            for kind in KINDS
        },
        **{
            f".message.{kind} > .title": {
                "background-color": color,
                "color": color.readable(),
            }
            for kind, color in titles.items()
        },
        # Menus
        "nav.navigation .btn": {"padding": f"{sizes.xxxxs} {sizes.xs}"},
        "nav.navigation li + li.stack": {"margin-block-start": sizes.s},
        "nav.navigation .active .btn, .toc-title": {"font-weight": "600"},
        ".navbar:not(.invert)": {
            "background-color": f"color-mix(in srgb, {colors.background} 85%, "
            "transparent)",
            "backdrop-filter": "blur(12px)",
        },
        ".navbar > .navbar-content": {"padding-inline": sizes.l},
        ".navbar:not(.invert) a:not(.btn)": {"color": colors.primary.text},
        ".navbar-content > a:first-child": {"font-weight": "inherit"},
        ".navbar nav.navigation": {"margin-inline": "0", "max-inline-size": "100%"},
        ".navbar nav.navigation li": {"display": "block"},
        ".navbar nav.navigation li + li": {"margin-block-start": sizes.s},
        ".navbar nav.navigation .btn": {
            "font-size": size,
            "min-block-size": "0",
        },
        ".navbar:not(.invert) .color-scheme-toggle": {"color": colors.text},
        ".navbar:not(.invert) .color-scheme-toggle:hover": {
            "background-color": colors.surface
        },
        # Texts
        "code:not(pre *), .code": {"border-radius": theme.rounding.less},
        ".code-block": {"border-radius": theme.rounding.normal},
        "a.anchor:not(:hover)": {"color": shared.get_quiet_text(theme, 80)},
        ".lds-ellipsis": {
            "width": sizes.m * 5,
            "height": sizes.m,
            "margin": sizes.xl,
            "font-size": "16px",
            "opacity": "1",
        },
        ".lds-ellipsis div": {"width": sizes.m, "height": sizes.m},
        ".quote blockquote": {
            **_get_quote(theme),
            "font-family": "inherit",
            "font-size": "inherit",
            "line-height": "inherit",
            "max-inline-size": theme.measure,
            "text-wrap": "wrap",
        },
        ".quote p::before, .quote p::after": {"content": "none"},
        ".quote blockquote code": {"background-color": colors.background},
        ".quote footer": {"margin": "0"},
        # Tables
        ".table table": {"font-variant-numeric": "normal"},
        ".table thead": {"background-color": colors.surface},
        ".table :is(th, td)": {
            "border": line,
            "text-align": "inherit",
            "vertical-align": "middle",
        },
        ".table th": {"text-align": "center"},
        ".table thead :is(th, td)": {"border-color": colors.line, "font-size": "1em"},
        ".tab-input:focus-visible + .tab-label": {
            "border-radius": theme.rounding.less,
        },
    }


def get_unstyled_elements(theme: Theme) -> Any:
    """Get the rules that are there also with ``style_plain_elements=False``."""
    wide = "html, body, header, nav, main, footer, "
    if theme.style_plain_elements:
        wide += "div, section, article, aside, ul[class], ul[style], pre"
    else:
        wide += "div:not(.cluster), .form-field > *, .code-block > pre"
    rules: Any = {
        f":where(:not({wide}))": {"max-inline-size": theme.measure},
        ":where(ul > li)::marker": {"font-size": theme.fonts.size * 1.2},
    }
    if not theme.style_plain_elements:
        rules |= shared.get_unstyled_elements(theme)
        rules["ul > li + li", "ol > li + li"] = {"margin-block-start": theme.sizes.xxs}
    return rules


def get_plain_elements(theme: Theme) -> Any:
    """Get the rules of plain elements as they were in 1.6."""
    colors, sizes = theme.colors, theme.sizes
    gap, small_gap = sizes.xl, sizes.xxs
    space = f"{sizes.l} {sizes.xxl}"
    line = _get_line(theme)
    in_space = {
        "--_ludic-center": "0px",
        "--_ludic-navbar": f"calc(-1 * {sizes.l}) calc(-1 * {sizes.xxl}) 0",
    }
    row = {
        "display": "flex",
        "flex-wrap": "wrap",
        "align-items": "center",
        "gap": f"{small_gap} {sizes.m}",
    }
    focus = {
        "outline": f"{theme.borders.thin} solid {colors.text}",
        "border-color": colors.text,
    }
    return {
        **get_unstyled_elements(theme),
        # Lists
        ":where(dl dd + dt)": {"margin-block-start": sizes.xs},
        ":where(dl dt + dd)": {"margin-block-start": sizes.xxxxs},
        ":where(ul, ol) > :where(li:not(:first-child))": {
            "margin-block-start": small_gap
        },
        ":where(button, input, select, textarea, optgroup)": {
            "font-family": "inherit",
            "font-size": "inherit",
            "line-height": "inherit",
            "color": colors.text,
        },
        # Space around the page
        _BODY: {
            "padding": space,
            "--_ludic-space": "0",
            "--_ludic-body-gap": gap,
            **in_space,
        },
        f":where(body) > {_CONTAINER}": {
            "--_ludic-own-space": f"var(--_ludic-space, {space})",
        },
        f":where(body > div:not([class])) > {_CONTAINER}": {
            "--_ludic-own-space": "var(--_ludic-inner-space, 0)",
        },
        _PARENT: {"--_ludic-between": "0"},
        f":where(body, body > div:not([class])) > {_CONTAINER}{_IS_AREA}": {
            "padding": "var(--_ludic-own-space)",
            "--_ludic-between": gap,
            **in_space,
        },
        _WRAPPER: {
            "padding": "0",
            "--_ludic-inner-space": f"var(--_ludic-space, {space})",
            "--_ludic-between": "0",
            "--_ludic-center": "initial",
            "--_ludic-navbar": "initial",
        },
        # Space between elements
        (
            ":where(p + p)"
            ":where(:not(:where(li, .cluster, .grid, .switcher, .with-sidebar) > *))"
        ): {"margin-block-start": sizes.m},
        (
            (
                f"{_PARENT} > :where(* + {_CONTENT}, {_CONTENT} + :where(main, "
                "header, footer, nav, section, article, aside, div))"
            ),
            f"{_PARENT}:where(:not(body)) > {_GROUP} + {_GROUP}",
            ":where(fieldset) > :where(*) + :where(*)",
            (
                f":where(blockquote:not([class]), details:not([class]))"
                f"{_NOT_IN_COMPONENT} > :where(*) + :where(*)"
            ),
        ): {"margin-block-start": gap},
        ":where(form:not(nav *)) > :where(*) + :where(*)": {
            "margin-block-start": f"var(--_ludic-form-gap, {gap})",
        },
        f"{_PARENT}:where(:has(> {_CONTENT}))": {"--_ludic-between": gap},
        f":where(body) > {_GROUP} + {_GROUP}": {
            "margin-block-start": "var(--_ludic-body-gap, 0)",
        },
        f"{_PARENT} > :where(*) + :where([class])": {
            "margin-block-start": "var(--_ludic-between)",
        },
        f"{_MIXED_PARENT} > :where([class]) + {_PLAIN}": {"margin-block-start": gap},
        (
            f"{_PARENT} > :where(h1, h2, h3, p, ul, ol, dl, table, form)"
            ":where(:has(+ :where(a, span)))"
        ): {"margin-block-end": gap},
        (
            f":where(label) + {_FIELDS}",
            f"{_CHOICES} + :where(label)",
            ":where(fieldset) > :where(legend) + :where(*)",
            ":where(form) > :where(input[type=hidden]) + :where(*)",
        ): {"margin-block-start": "0"},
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
        ): {"margin-block-start": small_gap},
        # Forms
        _ROW_FORM: {"display": "flex", "gap": small_gap, "--_ludic-form-gap": "0"},
        f":where(form) > {_FIELDS}": {"flex-shrink": 9999},
        f":where(label:not([class], :has(> {_CHOICES}), {_CHOICES} + label, nav *))": (
            shared.get_label(theme)
        ),
        f":where(label:not([class]):has(> {_FIELDS}))": {"margin-block-end": "0"},
        f":where(label:has(> {_CHOICES}):not(.form-field *))": {
            "display": "inline-block",
            "margin-inline-end": sizes.m,
        },
        (
            f":where({_CHOICES} + label:not(.form-field *, .tab-label, :has(+ br)))"
            "::after"
        ): {"content": r"'\a'", "white-space": "pre"},
        _FIELDS: {
            **shared.get_field(theme),
            "border": f"{theme.borders.thin} solid {colors.light.darken(2)}",
            "font-size": theme.fonts.size * 0.9,
            "max-inline-size": "none",
        },
        ":where(textarea)": {"resize": "vertical"},
        f":where({_FIELDS}:not(textarea))": {"height": sizes.xxxxl},
        f":where(nav {_FIELDS}, td > select)": {"inline-size": "auto"},
        f"{_FIELDS}::placeholder": shared.get_placeholder(theme),
        f":where({_FIELDS}[aria-invalid=true])": {"border-color": colors.danger},
        (
            ":where(:where([aria-invalid=true], label:has(> [aria-invalid=true]))"
            " + :where(p, small, span))"
        ): {"display": "block", **shared.get_error(theme)},
        f":where({_FIELDS}:focus-visible)": focus,
        ":where(fieldset)": {
            "padding": sizes.m,
            "border": line,
            "border-radius": theme.rounding.more,
        },
        ":where(legend)": {"padding-inline": sizes.xxxxs, "font-weight": "bold"},
        # Buttons
        _BUTTONS: {
            **shared.get_button(theme),
            "background-color": _get_button_background(theme),
            "border": "none",
            "font-weight": "400",
            "padding": _get_padding(theme),
            "cursor": "pointer",
        },
        f"{_BUTTONS}:where(:hover, :focus)": shared.get_active_button(),
        f"{_BUTTONS}:where(:disabled)": {
            **shared.get_disabled_button(),
            "cursor": "default",
        },
        _ACTIONS: {"display": "inline-block", "margin-inline-end": small_gap},
        f":where(a, span, button) + :where({_BUTTONS}, {_ACTIONS})": {
            "margin-inline-start": small_gap,
        },
        f":where(form > button + {_BUTTONS})": {
            "margin-inline-start": f"var(--_ludic-form-gap, {small_gap})",
        },
        f":where(td > button:has(+ :where({_BUTTONS}, form)))": {
            "margin-inline-end": small_gap,
        },
        f":where(td > button + :where({_BUTTONS}, form))": {"margin-inline-start": "0"},
        # The rules after this one are not a space between elements
        OWN_LAYOUTS: {"margin": "0"},
        f":where({_CHOICES}:not(.form-field *, .tab-input))": {
            **shared.get_checkbox(theme),
            "margin-inline-end": sizes.xxxxs,
            "vertical-align": _BELOW_BASELINE,
        },
        # Tables
        ":where(table:has(> thead > tr > th:nth-child(8)))": {
            "max-inline-size": "max-content",
        },
        ":where(table)": {"inline-size": "100%", "border-collapse": "collapse"},
        # With a variable in it, a browser that does not know it would have no limit
        "@supports (inline-size: calc-size(auto, size))": {
            ":where(table)": {
                "max-inline-size": f"calc-size(max-content, max(size, {theme.measure}))"
            },
        },
        ":where(thead)": {"background-color": colors.surface},
        ":where(th, td)": {"border": line, "padding": f"{sizes.xxs} {sizes.xxxs}"},
        # Texts
        ":where(blockquote:not([class]))": _get_quote(theme),
        ":where(code, kbd, samp):where(:not(pre *))": {
            **shared.get_code(theme),
            "border-radius": theme.rounding.less,
        },
        ":where(pre:not(.code-block > *))": {
            **shared.get_code_block(theme),
            "border-radius": theme.rounding.normal,
        },
        ":where(mark)": {
            "background-color": colors.mark,
            "color": colors.mark.readable(),
        },
        ":where(hr)": {"border": "none", "border-block-start": line},
        ":where(summary)": {"cursor": "pointer", "font-weight": "bold"},
        # Menus
        f":where({_NAV}, {_NAV} > :where(ul, ol), {_NAV} form)": row,
        f"{_NAV} > :where(ul, ol)": {"padding": "0", "list-style": "none"},
        f"{_NAV} > * > :where(li + li)": {"margin-block-start": "0"},
        ":where(img:not(a[class] > *), video, canvas, iframe)": {
            "max-inline-size": "100%",
        },
        ":where(img, video)": {"height": "auto"},
        ":where(svg:not([width]))": {"width": "100%"},
        ":where(body, main, .stack, :not([class])) > :where(.navbar)": {
            "margin": "var(--_ludic-navbar, 0)",
        },
        ":where([class]:not(html, body, main, .stack)) :where(.center)": {
            "--_ludic-center": "initial",
        },
        ":where([hidden]:not([hidden=until-found]))": {"display": "none"},
    }


def get_narrow_elements(theme: Theme) -> Any:
    if not theme.style_plain_elements:
        return {}
    return {
        ":where(table:not(.table > *))": {"display": "block", "overflow-x": "auto"},
    }


def get_narrow_rows(theme: Theme) -> Any:
    return {}
