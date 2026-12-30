import json
import re
from collections.abc import Iterable, Iterator, Mapping
from copy import copy
from typing import Any, Final, Literal, Never, Unpack, cast, get_args, override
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
from ludic.components import Blank, Component, ComponentStrict, _get_list
from ludic.format import format_attr_value
from ludic.html import body, button, head, html, link, meta, script, span, style, title
from ludic.styles import linked
from ludic.styles.collect import CollectedStyles, format_styles, from_loaded
from ludic.styles.linked import (
    RESTORE_COLOR_SCHEME,
    get_script_path,
    get_styles_path,
)
from ludic.styles.own_layouts import (
    NARROW,
    find_fixed_tables,
    find_layouts,
    has_fixed_tables,
    has_layouts,
    let_found_tables_fit,
    take_space_away,
)
from ludic.styles.tailwind import (
    LAYERS,
    has_tailwind,
    import_in_layer,
    is_tailwind,
    put_in_layer,
)
from ludic.styles.themes import (
    PAGE_THEME,
    Look,
    Theme,
    get_default_theme,
    load_look,
)
from ludic.styles.types import GlobalStyles
from ludic.styles.variables import name_value
from ludic.types import AnyChildren, Nested, Safe

from . import shared

# Applications import them from here
DARK_STYLES_ID = linked.DARK_STYLES_ID
COLOR_SCHEME_KEY = linked.COLOR_SCHEME_KEY

# With more, a link to the complete styles is better than the changes in every page
_MAX_CHANGES = 10_000

_VIEWPORT = re.compile(r"""<meta\s[^<>]*\bname\s*=\s*["']?\s*viewport\b""", re.I)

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


class _HtmxAttrs[N: Literal[None]](Attrs, total=False):
    htmx_path: str | N
    htmx_enabled: bool | N
    htmx_version: str | N


class _HtmlHeadAttrs[T: AttrText, N: Literal[None]](_HtmxAttrs[N], total=False):
    title: T | N
    description: T | N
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


class _HtmlBodyAttrs[T: AttrText, N: Literal[None]](
    _GlobalAttrs[T, N], _HtmxAttrs[N], total=False
):
    compact: bool | N


class HtmlBodyAttrsOf[T: AttrText](_HtmlBodyAttrs[T, Never], total=False):
    pass


class HtmlBodyAttrs(HtmlBodyAttrsOf[str], total=False):
    pass


class _HtmlPageAttrs[T: AttrText, N: Literal[None]](
    _HtmlTagAttrs[T, N], _HtmlHeadAttrs[T, N], _HtmlBodyAttrs[T, N], total=False
):
    pass


class HtmlPageAttrs(_HtmlPageAttrs[str, Never], total=False):
    pass


# A page loads htmx at the end of its body, unless its own head has these
_HTMX_ATTRS = _HtmxAttrs.__optional_keys__
_HEAD_ATTRS = HtmlHeadAttrs.__optional_keys__ - _HTMX_ATTRS
_BODY_ATTRS = HtmlBodyAttrs.__optional_keys__ - HtmlTagAttrs.__optional_keys__


# A part of the path that is only dots would lead to another package
_HTMX_VERSION = re.compile(r"[\^~]?[a-zA-Z0-9.-]+(/(?!\.+(/|$))[a-zA-Z0-9._-]+)*")


def _load_htmx(attrs: Mapping[str, Any]) -> Iterator[script]:
    """Get the script of htmx if the attributes of a head or a body ask for it."""
    version, is_enabled = attrs.get("htmx_version"), attrs.get("htmx_enabled")
    if path := attrs.get("htmx_path"):
        yield script(src=path)
    elif version is not None if is_enabled is None else is_enabled:
        version = "2" if version is None else version
        if not _HTMX_VERSION.fullmatch(str(version)):
            raise ValueError(
                f"htmx_version={version!r} is not a version. It can have letters, "
                'digits, dots and hyphens, such as "2.0.10", "^" or "~" before it, and '
                'the path of a file after it, such as "2.0.10/dist/htmx.js".'
            )
        yield script(src=f"https://unpkg.com/htmx.org@{version}")


def _find(children: Iterable[Any], *types: Any) -> Iterator[Any]:
    """Get the children of these types, also from inside of ``Blank``."""
    for child in children:
        if isinstance(child, types):
            yield child
        elif isinstance(child, Blank):
            yield from _find(child.children, *types)


def _has_viewport(children: Iterable[Any]) -> bool:
    """Check if there is a ``meta`` with the name "viewport", in any case of letters."""
    return any(
        _VIEWPORT.search(child)
        if isinstance(child, Safe)
        else str(child.attrs.get("name")).strip().lower() == "viewport"
        for child in _find(children, meta, Safe)
    )


def _has_tailwind(children: Iterable[Any]) -> bool:
    """Check if there is the script of Tailwind 4, which has its rules in layers."""
    return any(
        has_tailwind(child)
        if isinstance(child, Safe)
        else is_tailwind(format_attr_value("src", child.attrs.get("src") or ""))
        for child in _find(children, script, Safe)
    )


def _check_themes(attrs: Mapping[str, Any]) -> None:
    for name, cls in (("theme", "LightTheme"), ("dark_theme", "DarkTheme")):
        theme = attrs.get(name)
        if theme is not None and not isinstance(theme, Theme):
            look = f"look={theme!r}" if theme in get_args(Look.__value__) else ""
            raise TypeError(
                f"Head got {name}={theme!r:.80}. It needs an object of a theme, such "
                f"as {name}={cls}({look})."
            )


def _get_css(element: style[Any], theme: Theme) -> str:
    """Get the CSS of the element if it can have a layout, see ``own_layouts.py``."""
    styles: Any = element.children[0]
    if isinstance(styles, str):
        return styles
    if callable(styles):
        styles = styles(element.context.get("theme") or theme)
    # The collected ones have it already
    if isinstance(styles, CollectedStyles):
        return ""
    has_any = has_layouts(styles) or has_fixed_tables(styles)
    return format_styles(styles) if has_any else ""


class Head(Component[AnyChildren, HtmlHeadAttrs]):
    """The head of an HTML page with the styles of all loaded components.

    It contains, in this order:

    - ``title``, by default "Ludic App"
    - ``description``, which search engines show below the title, if there is one
    - a link to the ``favicon``, if there is one
    - ``charset``, by default "utf-8"
    - ``viewport``, by default "width=device-width, initial-scale=1", so that phones
      show the page in its real size and do not make it smaller. A ``meta`` with this
      name among the children replaces it.
    - ``htmx_config``. By default, htmx replaces the whole target (``outerHTML``) if an
      element has no ``hx_swap``. ``htmx_config={}`` leaves it out.
    - the styles
    - with ``dark_theme``, its styles and a script that changes the color scheme with a
      :class:`ColorSchemeToggle` and remembers what the visitor picked
    - htmx, if ``htmx_version``, ``htmx_enabled`` or ``htmx_path`` ask for it. They mean
      the same as in :class:`Body`. If the body of the page has one of them too, only
      the body decides. There is no other script.
    - the children, for example ``link(rel="canonical", href="...")``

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

    The values of the theme are CSS variables with the names of its fields, such as
    ``var(--ludic-colors-primary)`` for ``theme.colors.primary`` and
    ``var(--ludic-sizes-m)`` for ``theme.sizes.m``. Your own CSS can use them too.

    With ``dark_theme``, the head also contains what is different in the dark theme,
    mostly these values. It applies when the visitor's system is in dark mode. A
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

    In a page returned from a handler of :class:`ludic.web.LudicApp`, the head links
    to the styles instead of containing them, so the browser downloads them once and
    not with every page. FastAPI and Starlette need :class:`ludic.web.LinkedStyles` for
    it, and Django ``ludic.contrib.django.LinkedStyles``. ``styles_url=""`` keeps
    them in the page. What is different in the dark theme and the script have links too.
    A theme created in the handler, for example with a color of a customer, adds its
    values to the page.

    Other frameworks can set ``styles_url`` and serve the styles on that URL:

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
    are imported.
    """

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_HtmlHeadAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    def _about(self) -> Iterator[BaseElement]:
        """Get what tabs of a browser and search engines show."""
        yield title(self.attrs.get("title", "Ludic App"))
        if description := self.attrs.get("description"):
            yield meta(name="description", content=description)
        if favicon := self.attrs.get("favicon"):
            yield link(rel="icon", href=favicon, type="image/x-icon")

    @override
    def render(self) -> head:
        elements: list[BaseElement] = [*self._about()]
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
            _check_themes(self.attrs)
            if (tailwind := self.attrs.get("tailwind")) is None:
                tailwind = _has_tailwind(self.children)
            if tailwind:
                elements.append(style(LAYERS))
            theme = self._with_plain_elements(self.attrs.get("theme") or self.theme)
            elements.extend(self._styles(theme, tailwind))
            if dark_theme := self.attrs.get("dark_theme"):
                elements.append(
                    self._dark_styles(
                        self._with_plain_elements(dark_theme),
                        theme,
                        tailwind,
                        media="(prefers-color-scheme: dark)",
                        id=DARK_STYLES_ID,
                    )
                )
                if self.attrs.get("styles_url") is None and (url := get_script_path()):
                    elements.append(script(src=url))
                else:
                    elements.append(script(RESTORE_COLOR_SCHEME))
            elements.extend(self._own_layouts(theme, tailwind))
        elements.extend(_load_htmx(self.attrs))

        return head(*elements, *self.children)

    def _own_layouts(self, theme: Theme, tailwind: bool) -> Iterator[style[Any]]:
        """Get rules for the layouts in the children, see ``own_layouts.py``.

        They are after the styles of Ludic and before those of the application.
        """
        if not theme.style_plain_elements:
            return
        for element in _find(self.children, style):
            css = _get_css(element, theme)
            rules: Any = take_space_away(find_layouts(css))
            if theme.look != "1.6":
                rules |= dict(let_found_tables_fit(find_fixed_tables(css)))
            if rules:
                attrs: Any = {
                    name: value
                    for name in ("media", "nonce")
                    if (value := element.attrs.get(name)) is not None
                }
                yield _write_css(format_styles(rules), tailwind, **attrs)

    def _with_plain_elements(self, theme: Theme) -> Theme:
        styled = self.attrs.get("style_plain_elements")
        return theme if styled is None else theme.with_plain_elements(styled)

    def _styles(self, theme: Theme, tailwind: bool) -> Iterator[style[Any] | link]:
        if not (url := self._get_url(theme)):
            # A theme created in a handler can use the file of the default one
            base = get_default_theme().with_plain_elements(theme.style_plain_elements)
            if path := self._get_url(base):
                if (changes := _get_changes(theme, base)) is not None:
                    yield _link_css(path, tailwind)
                    if changes:
                        yield _write_css(changes, tailwind, type="text/css")
                    return
        yield self._complete_styles(theme, url, tailwind)

    def _dark_styles(
        self,
        theme: Theme,
        light_theme: Theme,
        tailwind: bool,
        **attrs: Unpack[_StylesAttrs],
    ) -> style[Any] | link:
        styles_url = self.attrs.get("styles_url")
        if styles_url is None and (url := get_styles_path(theme, light_theme)):
            return _link_css(url, tailwind, **attrs)
        both = theme._with_styles_of(light_theme)
        if styles_url and both is theme:
            return self._complete_styles(theme, self._get_url(theme), tailwind, **attrs)
        # The application makes the CSS on its own address without the ``styles`` of the
        # light theme, so with them, it is in the page
        if (changes := _get_changes(both, light_theme)) is not None:
            return _write_css(changes, tailwind, **attrs, type="text/css")
        return self._complete_styles(both, None, tailwind, **attrs)

    def _complete_styles(
        self,
        theme: Theme,
        url: str | None,
        tailwind: bool,
        **attrs: Unpack[_StylesAttrs],
    ) -> style[Any] | link:
        if url:
            return _link_css(url, tailwind, **attrs)
        css = from_loaded(cache=True, theme=theme).css
        return _write_css(css, tailwind, **attrs, type="text/css")

    def _get_url(self, theme: Theme) -> str | None:
        if (url := self.attrs.get("styles_url")) is None:
            return get_styles_path(theme)
        if not url:
            return None
        version = from_loaded(cache=True, theme=theme).version
        query = urlencode({"theme": theme.name, "v": version})
        return f"{url}{'&' if '?' in url else '?'}{query}"


def _get_changes(theme: Theme, base: Theme) -> str | None:
    """Get the CSS that is enough after the styles of the base, if it is short."""
    styles = from_loaded(cache=True, theme=theme)
    changes = styles.get_changes(from_loaded(cache=True, theme=base))
    return None if changes is None or len(changes) > _MAX_CHANGES else changes


def _write_css(css: str, tailwind: bool, **attrs: Any) -> style[Any]:
    return style(put_in_layer(css) if tailwind else css, **attrs)


def _link_css(url: str, tailwind: bool, **attrs: Any) -> style[Any] | link:
    if tailwind:
        return style(import_in_layer(url), blocking="render", **attrs)
    # When the script switches to the dark styles, the browser waits for them instead of
    # showing the light ones first
    return link(rel="stylesheet", href=url, blocking="render", **attrs)


class Body(Component[AnyChildren, HtmlBodyAttrs]):
    """The body of an HTML page, with htmx if you ask for it.

    Without attributes, there is no script. One of these adds htmx after the children:

    - ``htmx_version="2.0.4"`` loads this version from unpkg.com, and
      ``"2.0.4/dist/htmx.js"`` one of its files.
    - ``htmx_enabled=True`` loads the newest htmx 2 from there. With ``htmx_version``,
      ``htmx_enabled=False`` turns it off.
    - ``htmx_path="/static/htmx.js"`` loads your own file and wins over the others.

    ``compact=True`` is for a tool that people work with: the spaces and headings are
    smaller, but not the text, and an ``Item`` is one line in a wide list. The class
    ``compact`` does it for a part of a page.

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
        attrs = self.attrs_for(body)
        if self.attrs.get("compact"):
            attrs["classes"] = [*_get_list(attrs.get("classes")), "compact"]
        return body(*self.children, *_load_htmx(self.attrs), **attrs)


# Links which are a part of a text. They differ from it only a little in the color, so
# they need an underline too. Links in menus do not, their place says what they are.
# Everything is in :where(), so any class of the user or the catalog is stronger.
_LINKS_IN_TEXT = (
    "a:where([href])"
    ":where(p *, li *, dt *, dd *, th *, td *, caption *, figcaption *, blockquote *, "
    "label *, .message *, .quote *, .badge *)"
    ":where(:not(nav *, header *, footer *, [role=navigation] *, [role=menu] *), "
    ".quote *)"  # Its source is in a footer
)

# Only these are not wider than the measure, everything else fills its place. A list
# with a class or a style can be a grid of cards. Stack stretches buttons, and the frame
# of a fieldset ends where the other fields do.
_TEXTS = (
    ":where(p, h1, h2, h3, h4, h5, h6, dt, dd, figcaption, label, button, .btn, "
    "form fieldset, :where(ul, ol):not([class], [style], nav *), blockquote)"
)

# The components whose children are in a row
_ROWS = ":where(.cluster, .navbar-content, .with-sidebar)"


# Classes such as ``justify-center``, with the property and the values of each group
_UTILITIES: Final = {
    "text-align": ("text-align", "center right left"),
    "justify": (
        "justify-content",
        "space-between space-around space-evenly center end start",
    ),
    "align": ("align-items", "center end start stretch baseline"),
}
# Classes such as ``no-margin``, with the property that is 0
_NONE: Final = {
    "padding": "padding",
    "inline-padding": "padding-inline",
    "margin": "margin",
    "inline-margin": "margin-inline",
    "block-margin": "margin-block",
    "block-padding": "padding-block",
    "border-radius": "border-radius",
}


def _get_plain(theme: Theme) -> Any:
    """Get the module with the rules of plain elements, which one look has too."""
    return load_look("1.6") if theme.look == "1.6" else shared


def _get_lists(theme: Theme) -> GlobalStyles:
    lists: tuple[str, ...] = ("ul", "ol")
    items: tuple[str, ...] = ("ul > li + li", "ol > li + li")
    in_items = "li > * + *"
    if theme.style_plain_elements:
        # Without specificity, because lists in menus look different. With ``li + li``,
        # browsers would look at the whole list again for every new item.
        lists = (":where(ul, ol)",)
        items = (":where(ul, ol) > :where(li:not(:first-child))",)
        in_items = ":where(li) > :where(*) + :where(*)"
    return {
        lists: {
            "padding-inline-start": theme.sizes.xl,
        },
        items: {
            "margin-block-start": theme.sizes.xxxxs,
        },
        in_items: {
            "margin-block-start": theme.sizes.xxs,
        },
    }


def _important(value: str) -> Any:
    """Mark a CSS value as important, which the types of the values do not allow."""
    return f"{value} !important"


def _get_own(part: BaseElement) -> dict[str, Any]:
    """Get the attributes with a value. In a head, ``None`` is one, see ``Head``."""
    return {
        name: value
        for name, value in part.attrs.items()
        if value is not None or (isinstance(part, Head) and name in _HEAD_ATTRS)
    }


def _has_htmx(part: BaseElement) -> bool:
    """Check if the head or the body says if it loads htmx."""
    return any(part.attrs.get(name) is not None for name in _HTMX_ATTRS)


def _remove_htmx[T: BaseElement](part: T) -> T:
    """Get a copy that does not load htmx, because the head can be in another page."""
    part = copy(part)
    attrs = {key: part.attrs[key] for key in part.attrs if key not in _HTMX_ATTRS}
    part.attrs = cast(Any, attrs)
    return part


class HtmlPage(ComponentStrict[Head, Body, HtmlPageAttrs]):
    """A whole HTML page, starting with the doctype.

    Example:

        menu = header(nav(ul(li(a("Orders", href="/orders")))))
        content = main(h1("Orders"), orders)

        HtmlPage(menu, content, title="Orders", htmx_version="2.0.11", lang="en")

    The children are the content. The attributes of :class:`Head`, such as ``title``,
    ``description`` and ``theme``, and those of :class:`Body` for htmx go there, all
    others to the ``html`` element. If the head needs more elements, write it as a
    child: ``HtmlPage(Head(style(...), title="Orders"), menu, content, lang="en")``. You
    can write :class:`Body` too, for example for its attributes. The page gives them its
    attributes that they do not have.

    It adds the basic styles of elements such as headings and links, and the utility
    classes such as ``text-align-center``.

    Plain elements of :mod:`ludic.html` look like the catalog without a class: ``table``
    like :class:`ludic.catalog.tables.Table`, ``input``, ``select`` and ``textarea``
    like the fields of a :class:`ludic.catalog.forms.Form`, ``button`` like
    :class:`ludic.catalog.buttons.Button`, and also ``fieldset``, ``blockquote``,
    ``code``, ``pre``, ``details``, ``nav`` with a list and others. There is a space
    between them and around the page. A text after a field with ``aria_invalid="true"``
    looks like its error, and a wide table scrolls on a phone. These rules have no
    specificity, so any rule of yours is stronger.

    Paragraphs, headings, lists, quotes, captions and the fields of a form are not
    wider than ``theme.measure``, so that they can be read well. Everything else fills
    its place.

    A form with one ``input`` or ``select`` without a label and a button after it is a
    row. In every form, the first button that sends it looks like ``ButtonPrimary``.
    The page is as wide as ``theme.page_width``, and a background of a ``header`` or
    ``footer`` goes to the edges. Texts, lists and tables have a space between them also
    in an element with a class of your own, other elements there do not.
    ``Head(style_plain_elements=False)`` turns all of this off.

    Where you use ``display: flex`` or ``grid``, there is only your ``gap`` between the
    children. That works for the styles of components, for ``style(...)`` in ``Head``,
    for the attribute ``style``, and for classes with ``flex`` or ``grid`` in the name.
    Ludic does not know what is in a CSS file of yours, so if you lay out plain elements
    there, take the space away in the file too::

        .toolbar { display: flex; gap: 1rem }
        .toolbar > * { margin: 0 }

    Set ``lang`` to the language of the page, so that screen readers pronounce it
    right. It has no default.

    With ``HtmlPage("Hello!", title="My App", lang="en", load_styles=False)``, this is
    all of its HTML:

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
                # Set for every element, so nothing would be inherited
                **({} if theme.style_plain_elements else shared.get_texts(theme)),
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
                    shared.get_texts(theme)
                    | {
                        "line-height": theme.line_height,
                        "text-wrap": "pretty",  # No word alone in the last line
                        "accent-color": shared.get_accent(theme),
                    }
                    if theme.style_plain_elements
                    else {}
                ),
            },
            "body": {
                "background-color": theme.colors.background,
            },
            _TEXTS: {
                "max-inline-size": theme.measure,
            },
            # elements styling
            **{
                name: shared.get_heading(theme, getattr(theme.headers, name).size)
                for name in ("h1", "h2", "h3", "h4", "h5", "h6")
            },
            # Without specificity, because menus of plain elements look different
            (":where(a)" if theme.style_plain_elements else "a"): {
                "color": theme.colors.primary.text,
                "text-decoration": "none",
            },
            (":where(a:hover)" if theme.style_plain_elements else "a:hover"): {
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
            **(
                {}
                if theme.style_plain_elements
                else {
                    "dl dd + dt": {"margin-block-start": theme.sizes.xs},
                    "dl dt + dd": {"margin-block-start": theme.sizes.xxxxs},
                }
            ),
            "dt": {
                "font-weight": "bold",
            },
            "dd": {
                "margin-left": "0",
            },
            **_get_lists(theme),
            **(
                _get_plain(theme).get_plain_elements(theme)
                if theme.style_plain_elements
                else _get_plain(theme).get_unstyled_elements(theme)
            ),
            # Nothing should be wider than a phone. Larger windows stay as they are.
            NARROW: {
                ("input", "select", "textarea", "iframe", "video", "canvas"): {
                    "max-inline-size": "100%",
                },
                # A percentage in a cell would make its column too narrow
                (
                    ":where(td, th) input",
                    ":where(td, th) select",
                    ":where(td, th) textarea",
                ): {
                    "max-inline-size": "none",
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
                    "max-inline-size": "100%",
                },
                **_get_plain(theme).get_narrow_elements(theme),
                **_get_plain(theme).get_narrow_rows(theme),
            },
            "@media print": {
                # Paper cannot scroll
                "pre": {
                    "white-space": "pre-wrap",
                },
                **(shared.get_printed_elements() if theme.style_plain_elements else {}),
            },
            **shared.get_large_texts(theme),
            **shared.get_compact(theme),
            # utilities
            **{
                f".{group}-{value}": {name: _important(value)}
                for group, (name, values) in _UTILITIES.items()
                for value in values.split()
            },
            # No line between a number and its unit
            ":where(td, th).text-align-right": {
                "white-space": "nowrap",
            },
            **{f".no-{key}": {name: _important("0")} for key, name in _NONE.items()},
            ".no-border": {
                "border": _important("none"),
                "border-radius": _important("0"),
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_HtmlPageAttrs[AttrText, None]],
    ) -> None:
        self._init_element(self._create_parts(children, attrs), attrs)

    @staticmethod
    def _create_parts(children: Any, attrs: Any) -> tuple[BaseElement, ...]:
        """Get the head and the body, and give them their attributes of the page."""
        kinds = (Head | head, _HEAD_ATTRS), (Body | body, _BODY_ATTRS)
        heads, bodies = ([x for x in children if isinstance(x, y)] for y, _ in kinds)
        content = [x for x in children if not isinstance(x, Head | head | Body | body)]
        has_both = len(heads) == len(bodies) == 1
        if heads and _has_htmx(heads[0]):  # Not twice
            for name in _HTMX_ATTRS:
                attrs.pop(name, None)
            if bodies and _has_htmx(bodies[0]):
                heads[0] = _remove_htmx(heads[0])

        parts: list[BaseElement] = []
        for cls, given, (_, names), inside in (
            (Head, heads, kinds[0], []),
            (Body, bodies, kinds[1], content),
        ):
            is_component = all(isinstance(x, cls) for x in given)
            own: Any = {name: attrs[name] for name in attrs if name in names}
            is_wrong = len(given) > 1 or any(x is not None for x in inside)
            if given and (is_wrong or not is_component and own and not has_both):
                what = ", ".join(own) or "the rest of the content"
                raise TypeError(
                    f"HtmlPage() has its own {cls.__name__}, so write {what} there."
                )
            if not is_component:  # An element, which cannot have them
                parts += given
                continue
            for name in own:
                del attrs[name]
            part = given[0] if given else cls(*inside)
            if own:
                part = copy(part)  # It can be in another page too
                part.attrs = cast(Any, {**own, **_get_own(part)})
            parts.append(part)
        return tuple(parts)

    @override
    def render(self) -> html:
        children: Any = self.children  # The components render the head and the body
        attrs: Any = self.attrs  # Those of the head and the body are there
        page = html(*children, **attrs)
        if theme := self.children[0].attrs.get("theme"):
            # Not in the context of this element, which can be used again
            page.context[PAGE_THEME] = theme
        return page


def _get_display(theme: Theme, scheme: str) -> Any:
    """Get the ``display`` of the icon for the color scheme."""
    display = "inline-flex" if theme.color_scheme == scheme else "none"
    return name_value(theme, f"color-scheme-toggle-{scheme}", display)


class ColorSchemeToggle(Component[AnyChildren, GlobalAttrs]):
    """A button switching between the light and the dark theme of the page.

    It works with a :class:`Head` that has a ``dark_theme``, whose script listens to it.
    Your own ``on_click`` replaces that. Without children, the button shows a moon in
    the light theme and a sun in the dark one. It is hidden without JavaScript.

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
                # It can be in a bar with a color
                "color": "inherit",
                "cursor": "pointer",
            },
            ".color-scheme-toggle:hover": {
                "background-color": "color-mix(in srgb, currentcolor 14%, transparent)",
            },
            "@media print": {
                ".color-scheme-toggle": {"display": "none"},
            },
            "@media (scripting: none)": {
                ".color-scheme-toggle": {"display": "none"},
            },
            ".color-scheme-toggle svg": {
                "width": "1.25em",
                "height": "1.25em",
            },
            ".color-scheme-toggle .when-light": {
                "display": _get_display(theme, "light"),
            },
            ".color-scheme-toggle .when-dark": {
                "display": _get_display(theme, "dark"),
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
        return button(*content, type="button", **self.attrs)
