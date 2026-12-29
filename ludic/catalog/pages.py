import json
import re
from collections.abc import Iterable, Iterator
from typing import Any, Literal, Never, Unpack, override
from urllib.parse import urlencode

from ludic.attrs import (
    Attrs,
    AttrText,
    GlobalAttrs,
    HtmlTagAttrs,
    _GlobalAttrs,
    _HtmlTagAttrs,
)
from ludic.base import BaseElement
from ludic.components import Blank, Component, ComponentStrict
from ludic.format import format_attr_value
from ludic.html import body, button, head, html, link, meta, script, span, style, title
from ludic.styles.collect import CollectedStyles, format_styles, from_loaded
from ludic.styles.linked import get_styles_path
from ludic.styles.own_layouts import find_layouts, has_layouts, take_space_away
from ludic.styles.tailwind import (
    LAYERS,
    has_tailwind,
    import_in_layer,
    is_tailwind,
    put_in_layer,
)
from ludic.styles.themes import PAGE_THEME, Theme
from ludic.styles.types import GlobalStyles
from ludic.types import AnyChildren, JavaScript, Nested, Safe

from . import looks

DARK_STYLES_ID = "ludic-dark-styles"
"""The id of the element with the styles of the dark theme, see :class:`Head`."""

COLOR_SCHEME_KEY = "ludic-color-scheme"
"""The localStorage key that remembers the color scheme picked by the visitor."""

_VIEWPORT = re.compile(r"""<meta\s[^>]*\bname\s*=\s*["']?\s*viewport\b""", re.I)

_RESTORE_COLOR_SCHEME = JavaScript(
    "(() => {"
    f"const styles = document.getElementById({json.dumps(DARK_STYLES_ID)});"
    "let scheme = null;"
    f"try {{ scheme = localStorage.getItem({json.dumps(COLOR_SCHEME_KEY)}); }}"
    " catch {}"
    'if (styles && scheme) styles.media = scheme === "dark" ? "all" : "not all";'
    "})();"
)

_TOGGLE_COLOR_SCHEME = (
    f"const styles = document.getElementById({json.dumps(DARK_STYLES_ID)});"
    "if (!styles) return;"
    'const dark = styles.media === "all" || (styles.media !== "not all"'
    ' && matchMedia("(prefers-color-scheme: dark)").matches);'
    'styles.media = dark ? "not all" : "all";'
    f"try {{ localStorage.setItem({json.dumps(COLOR_SCHEME_KEY)},"
    ' dark ? "light" : "dark"); } catch {}'
)

_MOON_ICON = Safe(
    '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" '
    'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
    'stroke-linejoin="round" aria-hidden="true">'
    '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>'
)

_SUN_ICON = Safe(
    '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" '
    'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
    'stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="12" cy="12" r="4"/>'
    '<path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2'
    'M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>'
)


class _HtmlHeadAttrs[T: AttrText, N: Literal[None]](Attrs, total=False):
    title: T | N
    favicon: T | N
    charset: T | N
    viewport: T | N
    load_styles: bool | N
    style_plain_elements: bool | N
    styles_url: str | N  # changed as a text, so it cannot be a t-string
    tailwind: bool | N
    htmx_config: dict[str, Any] | N
    theme: Theme | N
    dark_theme: Theme | N


class HtmlHeadAttrsOf[T: AttrText](_HtmlHeadAttrs[T, Never], total=False):
    pass


class HtmlHeadAttrs(HtmlHeadAttrsOf[str], total=False):
    pass


class _StylesAttrs(Attrs, total=False):
    id: str
    media: str


class _HtmlBodyAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    htmx_path: str | N
    htmx_enabled: bool | N
    htmx_version: str | N


class HtmlBodyAttrsOf[T: AttrText](_HtmlBodyAttrs[T, Never], total=False):
    pass


class HtmlBodyAttrs(HtmlBodyAttrsOf[str], total=False):
    pass


def _has_viewport(children: Iterable[Any]) -> bool:
    """Check if there is a ``meta`` with the name "viewport", in any case of letters."""
    for child in children:
        if isinstance(child, meta):
            if str(child.attrs.get("name")).strip().lower() == "viewport":
                return True
        elif isinstance(child, Safe):
            if _VIEWPORT.search(child):
                return True
        elif isinstance(child, Blank) and _has_viewport(child.children):
            return True
    return False


def _has_tailwind(children: Iterable[Any]) -> bool:
    """Check if there is the script of Tailwind 4, which has its rules in layers."""
    for child in children:
        if isinstance(child, script):
            src = child.attrs.get("src")
            if src is not None and is_tailwind(format_attr_value("src", src)):
                return True
        elif isinstance(child, Safe):
            if has_tailwind(child):
                return True
        elif isinstance(child, Blank) and _has_tailwind(child.children):
            return True
    return False


def _find_styles(children: Iterable[Any]) -> Iterator[style[Any]]:
    for child in children:
        if isinstance(child, style):
            yield child
        elif isinstance(child, Blank):
            yield from _find_styles(child.children)


def _get_css(element: style[Any], theme: Theme) -> str:
    """Get the CSS of the element if it can have ``display: flex`` or ``grid``."""
    styles: Any = element.children[0]
    if isinstance(styles, str):
        return styles
    if callable(styles):
        styles = styles(element.context.get("theme") or theme)
    # The collected ones have it already
    if isinstance(styles, CollectedStyles) or not has_layouts(styles):
        return ""
    return format_styles(styles)


class Head(Component[AnyChildren, HtmlHeadAttrs]):
    """The head of an HTML page with the styles of all loaded components.

    It contains, in this order:

    - ``title``, by default "Ludic App"
    - a link to the ``favicon``, if there is one
    - ``charset``, by default "utf-8"
    - ``viewport``, by default "width=device-width, initial-scale=1", so that phones
      show the page in its real size and do not make it smaller. A ``meta`` with this
      name among the children replaces it.
    - ``htmx_config``. By default, htmx replaces the whole target (``outerHTML``) if an
      element has no ``hx_swap``. ``htmx_config={}`` leaves it out.
    - the styles
    - with ``dark_theme``, its styles and a script that restores the color scheme
      which the visitor picked. There is no other script.
    - the children, for example ``meta(name="description", content="...")``

    The styles of every imported component are included, whether the page uses it
    or not. ``load_styles=False`` leaves them out, for a page with its own
    stylesheet. Catalog components have no styles then.

    ``style_plain_elements=False`` turns only the look of plain elements off, see
    :class:`HtmlPage`. Tables, forms, buttons and so on look then as in the browser,
    and the texts have no space around them. For all pages, set it in the theme:
    ``set_default_theme(LightTheme(style_plain_elements=False))``.

    The styles are rendered with ``theme``, then with the theme of the page from
    ``theme.use(HtmlPage(...))``, and then with the default theme. The components in
    an :class:`HtmlPage` read the theme of its head from ``self.theme``, unless
    ``theme.use(...)`` sets another one for them or for the page.

    Classes of Tailwind CSS 4 work together with the catalog if the styles of Ludic are
    in its layer ``components``. The head puts them there when its script
    ``@tailwindcss/browser`` is among the children. With a compiled file, write it:
    ``Head(link(rel="stylesheet", href="/static/tailwind.css"), tailwind=True)``.

    With ``dark_theme``, the head also renders the styles with the dark theme, which
    apply when the visitor's system is in dark mode. A
    :class:`ColorSchemeToggle` lets the visitor switch the scheme by hand,
    and the choice is remembered in the browser.

    Other elements and components take ``None`` like an attribute that is not given.
    Here, it leaves out what the attribute adds: ``charset=None``, ``viewport=None`` and
    ``htmx_config=None`` write no ``meta``, ``load_styles=None`` no styles, and
    ``title=None`` leaves the title empty. ``style_plain_elements=None`` does what the
    theme says.

    Inline styles computed from ``self.theme`` in a component are the same in both
    schemes, because ``dark_theme`` changes only the styles in the head.

    Example usage:

        Head(title="My App", theme=LightTheme(), dark_theme=DarkTheme())

    Themes created once, e.g. as constants, are faster than new ones in every request,
    because the values of a new theme are compared to find its cached styles.

    In a page returned from a handler of :class:`ludic.web.LudicApp`, the head links
    to the styles instead of containing them, so the browser downloads them once and
    not with every page. ``styles_url=""`` keeps them in the page.

    Other apps, e.g. in FastAPI or Django, can set ``styles_url`` and serve the styles
    on that URL:

        THEMES = {"light": LightTheme(), "dark": DarkTheme()}

        @app.get("/styles.css")
        def styles(theme: str | None) -> Response:
            loaded = from_loaded(cache=True, theme=THEMES.get(theme or ""))
            return Response(
                format_styles(loaded),
                media_type="text/css",
                headers={"Cache-Control": "max-age=3600"},
            )

        Head(title="My App", styles_url="/styles.css")

    The link has the name of the theme in the parameter ``theme`` and a hash of
    the styles in ``v``, so a change of the styles changes the URL. ``THEMES`` must
    contain every theme that the pages use, and their names must be different.
    With ``cache=True``, the styles are collected again only when more components
    are imported. In a mounted app or behind a proxy with a path prefix, use
    ``styles_url=request.url_for("styles").path``, or ``styles_url=reverse("styles")``
    in Django. A view in Django returns ``HttpResponse`` with ``content_type`` instead
    of ``media_type``.

    In a browser without support for ``blocking="render"``, a visitor who switched to
    the dark theme while the system is in light mode can see the light one for a
    moment, until the browser downloads the linked dark styles.
    """

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_HtmlHeadAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> head:
        elements: list[BaseElement] = [title(self.attrs.get("title", "Ludic App"))]

        if favicon := self.attrs.get("favicon"):
            elements.append(link(rel="icon", href=favicon, type="image/x-icon"))
        if charset := self.attrs.get("charset", "utf-8"):
            elements.append(meta(charset=charset))
        viewport = self.attrs.get("viewport", "width=device-width, initial-scale=1")
        if viewport and not _has_viewport(self.children):
            elements.append(meta(name="viewport", content=viewport))
        # The key is "defaultSwapStyle" in htmx 2 and "defaultSwap" in htmx 4.
        default_config = {"defaultSwapStyle": "outerHTML", "defaultSwap": "outerHTML"}
        if config := self.attrs.get("htmx_config", default_config):
            elements.append(meta(name="htmx-config", content=json.dumps(config)))
        if self.attrs.get("load_styles", True):
            if (tailwind := self.attrs.get("tailwind")) is None:
                tailwind = _has_tailwind(self.children)
            if tailwind:
                elements.append(style(LAYERS))
            elements.append(
                self._styles(self.attrs.get("theme") or self.theme, tailwind)
            )
            if dark_theme := self.attrs.get("dark_theme"):
                elements.append(
                    self._styles(
                        dark_theme,
                        tailwind,
                        media="(prefers-color-scheme: dark)",
                        id=DARK_STYLES_ID,
                    )
                )
                elements.append(script(_RESTORE_COLOR_SCHEME))
            elements.extend(
                self._own_layouts(self.attrs.get("theme") or self.theme, tailwind)
            )

        return head(*elements, *self.children)

    def _own_layouts(self, theme: Theme, tailwind: bool) -> Iterator[style[Any]]:
        """Get rules for flex and grid in the children, see ``own_layouts.py``.

        They are after the styles of Ludic and before those of the application.
        """
        styled = self.attrs.get("style_plain_elements")
        if not (theme.style_plain_elements if styled is None else styled):
            return
        for element in _find_styles(self.children):
            if rules := take_space_away(find_layouts(_get_css(element, theme))):
                attrs: Any = {
                    name: value
                    for name in ("media", "nonce")
                    if (value := element.attrs.get(name)) is not None
                }
                yield style(
                    put_in_layer(format_styles(rules)) if tailwind else rules, **attrs
                )

    def _styles(
        self, theme: Theme, tailwind: bool, **attrs: Unpack[_StylesAttrs]
    ) -> style[Theme] | link:
        if (styled := self.attrs.get("style_plain_elements")) is not None:
            theme = theme.with_plain_elements(styled)
        if url := self.attrs.get("styles_url"):
            version = from_loaded(cache=True, theme=theme).version
            query = urlencode({"theme": theme.name, "v": version})
            url = f"{url}{'&' if '?' in url else '?'}{query}"
        elif url is None:
            url = get_styles_path(theme)

        if not url:
            if tailwind:
                css = from_loaded(cache=True, theme=theme).css
                return style(put_in_layer(css), type="text/css", **attrs)
            return style.load(cache=True, theme=theme, **attrs)
        if tailwind:
            return style(import_in_layer(url), blocking="render", **attrs)
        # When the script switches to the dark styles, the browser waits for them
        # instead of showing the light ones first.
        return link(rel="stylesheet", href=url, blocking="render", **attrs)


class Body(Component[AnyChildren, HtmlBodyAttrs]):
    """The body of an HTML page, with htmx if you ask for it.

    Without attributes, there is no script. One of these adds htmx after the children:

    - ``htmx_version="2.0.4"`` loads this version from unpkg.com.
    - ``htmx_enabled=True`` loads the newest htmx 2 from there. With ``htmx_version``,
      ``htmx_enabled=False`` turns it off.
    - ``htmx_path="/static/htmx.js"`` loads your own file and wins over the others.

    Other scripts are children: ``Body(..., script(src="/static/app.js"))``. All other
    attributes go to the ``body`` element, for example ``hx_boost=True``.
    """

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_HtmlBodyAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> body:
        scripts = []
        htmx_version = self.attrs.get("htmx_version")
        htmx_enabled = self.attrs.get("htmx_enabled")
        if htmx_enabled is None:
            htmx_enabled = htmx_version is not None

        if htmx_path := self.attrs.get("htmx_path"):
            scripts.append(script(src=htmx_path))
        elif htmx_enabled:
            htmx_version = "2" if htmx_version is None else htmx_version
            scripts.append(script(src=f"https://unpkg.com/htmx.org@{htmx_version}"))
        return body(*self.children, *scripts, **self.attrs_for(body))


# Links which are a part of a text. They differ from it only a little in the color, so
# they need an underline too. Links in menus do not, their place says what they are.
# Everything is in :where(), so any class of the user or the catalog is stronger.
_LINKS_IN_TEXT = (
    "a:where([href])"
    ":where(p *, li *, dt *, dd *, th *, td *, caption *, figcaption *, blockquote *, "
    "label *, .message *, .quote *)"
    ":where(:not(nav *, header *, footer *, [role=navigation] *, [role=menu] *), "
    ".quote *)"  # Its source is in a footer
)

# The components whose children are in a row
_ROWS = ":where(.cluster, .navbar-content, .with-sidebar)"


def _get_lists(theme: Theme) -> GlobalStyles:
    lists: tuple[str, ...] = ("ul", "ol")
    items: tuple[str, ...] = ("ul > li + li", "ol > li + li", "li > * + *")
    if theme.style_plain_elements:
        # Without specificity, because lists in menus look different
        lists = (":where(ul, ol)",)
        items = (
            ":where(ul, ol) > :where(li) + :where(li)",
            ":where(li) > :where(*) + :where(*)",
        )
    return {
        lists: {
            "padding-inline-start": theme.sizes.xl,
        },
        items: {
            "margin-block-start": theme.sizes.xxs,
        },
        "ul > li::marker": {
            "font-size": theme.fonts.size * 1.2,
        },
    }


def _important(value: str) -> Any:
    """Mark a CSS value as important, which the types of the values do not allow."""
    return f"{value} !important"


class HtmlPage(ComponentStrict[Head, Body, HtmlTagAttrs]):
    """A whole HTML page, starting with the doctype.

    It has exactly two children, :class:`Head` with the title and the styles, and
    :class:`Body` with the content and htmx. It adds the basic styles of elements such
    as headings and links, and the utility classes such as ``text-align-center``.

    Plain elements of :mod:`ludic.html` look like the catalog without a class: ``table``
    like :class:`ludic.catalog.tables.Table`, ``input``, ``select`` and ``textarea``
    like the fields of a :class:`ludic.catalog.forms.Form`, ``button`` like
    :class:`ludic.catalog.buttons.Button`, and also ``fieldset``, ``blockquote``,
    ``code``, ``pre``, ``details``, ``nav`` with a list and others. There is a space
    between them and around the page. A text after a field with ``aria_invalid="true"``
    looks like its error, and a wide table scrolls on a phone. These rules have no
    specificity, so any rule of yours is stronger::

        Body(
            main(
                h1("Orders"),
                table(thead(tr(th("Number"))), tbody(tr(td("1129")))),
            )
        )

    Texts, fields and forms are not wider than ``theme.measure``, so that they can be
    read well. A table is wider if its content needs it, and containers such as ``div``,
    ``section`` or :class:`ludic.catalog.layouts.Cluster` fill the place they have.

    A form with one ``input`` or ``select`` without a label and a button after it is a
    row. An element with a class of your own gets no space around it or between its
    children, except for paragraphs and the content of a ``form`` or ``fieldset``.
    ``Head(style_plain_elements=False)`` turns all of this off.

    Where you use ``display: flex`` or ``grid``, there is only your ``gap`` between the
    children. That works for the styles of components, for ``style(...)`` in ``Head``,
    for the attribute ``style``, and for classes with ``flex`` or ``grid`` in the name.
    Ludic does not know what is in a CSS file of yours, so if you lay out plain elements
    there, take the space away in the file too::

        .toolbar { display: flex; gap: 1rem }
        .toolbar > * { margin: 0 }

    The attributes are passed to the ``html`` element. Set ``lang`` to the language
    of the page, so that screen readers pronounce it right. It has no default.

    Example usage:

        HtmlPage(Head(title="My App"), Body("Hello!"), lang="en")

    With ``load_styles=False`` in the head, this is all of its HTML:

        <!doctype html>
        <html lang="en">
          <head>
            <title>My App</title>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <meta name="htmx-config" content="{...}">
          </head>
          <body>Hello!</body>
        </html>
    """

    styles = style.use(
        lambda theme: {
            # global styling
            "*": {
                "box-sizing": "border-box",
                "max-inline-size": theme.measure,
                # Set for every element, so nothing would be inherited
                **({} if theme.style_plain_elements else looks.get_texts(theme)),
                "overflow-wrap": "break-word",
                "margin": "0",
                "padding": "0",
                **(
                    {}
                    if theme.style_plain_elements
                    else {"line-height": theme.line_height}
                ),
            },
            "html": {
                "color-scheme": theme.color_scheme,
                **(
                    looks.get_texts(theme) | {"line-height": theme.line_height}
                    if theme.style_plain_elements
                    else {}
                ),
            },
            "body": {
                "background-color": theme.colors.white,
            },
            ("html", "body", "div", "header", "nav", "main", "footer"): {
                "max-inline-size": "none",
            },
            # Containers too, and a list with a class or a style can be a grid of cards
            **(
                {
                    ":where(section, article, aside, ul[class], ul[style], .cluster)": {
                        "max-inline-size": "none",
                    },
                }
                if theme.style_plain_elements
                else {}
            ),
            # elements styling
            "h1": {
                "font-size": theme.headers.h1.size,
                "font-family": theme.fonts.secondary,
                "line-height": round(theme.line_height * 0.9, 2),
            },
            "h2": {
                "font-size": theme.headers.h2.size,
                "font-family": theme.fonts.secondary,
                "line-height": round(theme.line_height * 0.9, 2),
            },
            "h3": {
                "font-size": theme.headers.h3.size,
                "font-family": theme.fonts.secondary,
                "line-height": round(theme.line_height * 0.9, 2),
            },
            "h4": {
                "font-size": theme.headers.h4.size,
                "font-family": theme.fonts.secondary,
                "line-height": round(theme.line_height * 0.9, 2),
            },
            "h5": {
                "font-size": theme.headers.h5.size,
                "font-family": theme.fonts.secondary,
                "line-height": round(theme.line_height * 0.9, 2),
            },
            "h6": {
                "font-size": theme.headers.h6.size,
                "font-family": theme.fonts.secondary,
                "line-height": round(theme.line_height * 0.9, 2),
            },
            "a": {
                "color": theme.colors.primary.text,
                "text-decoration": "none",
            },
            "a:hover": {
                "text-decoration": "underline",
            },
            _LINKS_IN_TEXT: {
                "text-decoration": "underline",
                "text-decoration-thickness": "1px",
                "text-underline-offset": "0.2em",
            },
            (f"{_LINKS_IN_TEXT}:hover", f"{_LINKS_IN_TEXT}:focus-visible"): {
                "text-decoration-thickness": "2px",
            },
            "pre": {
                "overflow": "auto",
            },
            ("code", "pre", "pre *"): {
                "font-family": theme.fonts.monospace,
            },
            # It is 0 for every element, and this would be stronger than the space
            **({} if theme.style_plain_elements else {"dl": {"margin-block": "0"}}),
            # Without specificity, so that a grid of the application has no space here
            (":where(dl dd + dt)" if theme.style_plain_elements else "dl dd + dt"): {
                "margin-block-start": theme.sizes.xs,
            },
            (":where(dl dt + dd)" if theme.style_plain_elements else "dl dt + dd"): {
                "margin-block-start": theme.sizes.xxxxs,
            },
            "dt": {
                "font-weight": "bold",
            },
            "dd": {
                "margin-left": "0",
            },
            **_get_lists(theme),
            **(
                looks.get_plain_elements(theme)
                if theme.style_plain_elements
                else {("img", "svg"): {"width": "100%"}}
            ),
            # Nothing should be wider than a phone. Larger windows stay as they are.
            "@media screen and (max-width: 48em)": {
                **(
                    {
                        ("input", "select", "textarea"): {"max-inline-size": "100%"},
                        ("iframe", "video", "canvas"): {
                            "max-inline-size": f"min(100%, {theme.measure})",
                        },
                    }
                    if theme.style_plain_elements
                    else {
                        (
                            *("input", "select", "textarea"),
                            *("iframe", "video", "canvas"),
                        ): {
                            "max-inline-size": f"min(100%, {theme.measure})",
                        },
                    }
                ),
                # A percentage in a cell would make its column too narrow
                (
                    ":where(td, th) input",
                    ":where(td, th) select",
                    ":where(td, th) textarea",
                ): {
                    "max-inline-size": theme.measure,
                },
                # Otherwise, it would keep its height and get empty bands
                "video:where([width][height])": {
                    "block-size": "auto",
                },
                "fieldset": {
                    "min-inline-size": "auto",
                },
                # Long words break. With ``min-inline-size: 0``, they would too, but
                # buttons and icons would shrink in a row that does not wrap.
                f"{_ROWS} > *": {
                    "max-inline-size": f"min(100%, {theme.measure})",
                },
                f"{_ROWS} > :is(div, header, nav, main, footer)": {
                    "max-inline-size": "100%",
                },
                **looks.get_narrow_elements(theme),
            },
            "@media print": {
                # Paper cannot scroll
                "pre": {
                    "white-space": "pre-wrap",
                },
                **(looks.get_printed_elements() if theme.style_plain_elements else {}),
            },
            # utilities
            ".text-align-center": {
                "text-align": _important("center"),
            },
            ".text-align-right": {
                "text-align": _important("right"),
            },
            ".text-align-left": {
                "text-align": _important("left"),
            },
            ".justify-space-between": {
                "justify-content": _important("space-between"),
            },
            ".justify-space-around": {
                "justify-content": _important("space-around"),
            },
            ".justify-space-evenly": {
                "justify-content": _important("space-evenly"),
            },
            ".justify-center": {
                "justify-content": _important("center"),
            },
            ".justify-end": {
                "justify-content": _important("end"),
            },
            ".justify-start": {
                "justify-content": _important("start"),
            },
            ".align-center": {
                "align-items": _important("center"),
            },
            ".align-end": {
                "align-items": _important("end"),
            },
            ".align-start": {
                "align-items": _important("start"),
            },
            ".no-padding": {
                "padding": "0 !important",
            },
            ".no-inline-padding": {
                "padding-inline": "0 !important",
            },
            ".no-margin": {
                "margin": "0 !important",
            },
            ".no-inline-margin": {
                "margin-inline": "0 !important",
            },
            ".no-block-margin": {
                "margin-block": "0 !important",
            },
            ".no-block-padding": {
                "padding-block": "0 !important",
            },
            ".no-border": {
                "border": "none !important",
                "border-radius": "0 !important",
            },
            ".no-border-radius": {
                "border-radius": "0 !important",
            },
        }
    )

    def __init__(
        self,
        *children: *tuple[Head, Body],
        **attrs: Unpack[_HtmlTagAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> html:
        children: Any = self.children  # The components render the head and the body
        page = html(*children, **self.attrs)
        if theme := self.children[0].attrs.get("theme"):
            # Not in the context of this element, which can be used again
            page.context[PAGE_THEME] = theme
        return page


class ColorSchemeToggle(Component[AnyChildren, GlobalAttrs]):
    """A button switching between the light and the dark theme of the page.

    It works with a :class:`Head` that has a ``dark_theme``. Without children,
    the button shows a moon in the light theme and a sun in the dark one.

    Example usage:

        ColorSchemeToggle(aria_label="Switch between light and dark theme")
    """

    classes = ["color-scheme-toggle"]
    styles = style.use(
        lambda theme: {
            ".color-scheme-toggle": {
                "display": "inline-flex",
                "align-items": "center",
                "justify-content": "center",
                "padding": theme.sizes.xxxs,
                "border": "none",
                "border-radius": theme.rounding.normal,
                "background": "none",
                "color": theme.colors.dark,
                "cursor": "pointer",
            },
            ".color-scheme-toggle:hover": {
                "background-color": theme.colors.light,
            },
            ".color-scheme-toggle svg": {
                "width": "1.25em",
                "height": "1.25em",
            },
            ".color-scheme-toggle .when-light": {
                "display": "inline-flex" if theme.color_scheme == "light" else "none",
            },
            ".color-scheme-toggle .when-dark": {
                "display": "inline-flex" if theme.color_scheme == "dark" else "none",
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> button:
        if self.attrs.get("aria_label") is None:
            self.attrs["aria_label"] = "Switch between light and dark theme"
        if self.attrs.get("title") is None:
            self.attrs["title"] = self.attrs["aria_label"]
        content = self.children or (
            span(_MOON_ICON, classes=["when-light"]),
            span(_SUN_ICON, classes=["when-dark"]),
        )
        attrs: GlobalAttrs = {"on_click": _TOGGLE_COLOR_SCHEME, **self.attrs}
        if attrs["on_click"] is None:
            attrs["on_click"] = _TOGGLE_COLOR_SCHEME
        return button(*content, type="button", **attrs)
