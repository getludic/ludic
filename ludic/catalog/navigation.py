import sys
from collections.abc import Iterable, Iterator, Mapping, Sequence
from copy import copy
from typing import Any, Literal, Never, NotRequired, Unpack, cast, override
from urllib.parse import SplitResult, unquote, urlsplit

from ludic.attrs import AttrText, GlobalAttrs, _GlobalAttrs
from ludic.base import BaseElement
from ludic.components import Component, ComponentStrict, _get_list
from ludic.elements import Blank
from ludic.format import format_attr_value
from ludic.html import a, div, h2, h3, h4, header, li, nav, p, span, style, ul
from ludic.styles.themes import Theme
from ludic.types import AnyChildren, Nested, NoChildren, PrimitiveChildren

from . import shared
from .buttons import ButtonLink
from .headers import H2, H3, H4
from .layouts import Cluster, _read_value
from .typography import LinkAttrs
from .utils import NodesOrData, change_query, get_query, read_pairs, text_to_kebab


class _NavItemAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N]):
    to: T
    active: NotRequired[bool | N]
    active_subsection: NotRequired[bool | N]


class NavItemAttrsOf[T: AttrText](_NavItemAttrs[T, Never]):
    pass


class NavItemAttrs(NavItemAttrsOf[str]):
    pass


class NavHeader(ComponentStrict[str, GlobalAttrs]):
    """Simple component simulating a navigation header.

    This component is supposed to be used as a child of the :class:`Navigation`
    component.
    """

    classes = ["nav-header"]
    styles = style.use(
        lambda theme: {
            "h2.nav-header": {
                "font-size": theme.headers.h2.size * 0.7,
            }
        }
    )

    def __init__(
        self, *children: *tuple[str], **attrs: Unpack[_GlobalAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> h2:
        return h2(*self.children, **self.attrs_for(h2))


class NavItem(Component[PrimitiveChildren, NavItemAttrs]):
    """Simple component simulating a navigation item.

    This component is supposed to be used as a child of the :class:`Navigation`
    component. With ``active=True``, it is the current page, also for screen readers.
    """

    classes = ["nav-item"]
    styles = style.use(
        lambda theme: {
            "li.nav-item.section.active-subsection .btn": {
                "font-weight": "bold",
                "background": "none",
            },
            "li.nav-item.subsection": {
                "padding-inline-start": theme.sizes.m,
            },
        }
    )

    def __init__(
        self,
        *children: Nested[PrimitiveChildren | None],
        **attrs: Unpack[_NavItemAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @property
    def _address(self) -> AttrText:
        if "to" not in self.attrs:
            raise TypeError(
                'NavItem() needs an address, such as NavItem("Home", to="/").'
            )
        return self.attrs["to"]

    @override
    def render(self) -> li:
        # The list can be shared with other elements, so it must not be changed.
        attrs = self.attrs_for(li)
        attrs["classes"] = list(self.attrs.get("classes") or [])

        if self.attrs.get("active_subsection", False):
            attrs["classes"].append("active-subsection")

        link_attrs: LinkAttrs = {
            "to": cast(str, self._address),
            "external": False,
            "classes": ["small"] if "subsection" in attrs["classes"] else [],
        }
        if self.attrs.get("active", False):
            attrs["classes"].append("active")
            link_attrs["aria_current"] = "page"

        return li(ButtonLink(*self.children, **link_attrs), **attrs)


class NavSection(ComponentStrict[NavHeader, *tuple[NavItem, ...], GlobalAttrs]):
    """Simple component simulating a navigation section.

    This component is supposed to be used as a child of the :class:`Navigation`
    component.
    """

    def __init__(
        self,
        *children: *tuple[NavHeader, *tuple[NavItem, ...]],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> li:
        if self.attrs.get("classes") is None:
            self.attrs["classes"] = ["stack", "tiny"]
        return li(
            self.children[0],
            ul(*self.children[1:], classes=["stack", "tiny"]),
            **self.attrs_for(li),
        )


class _NavigationAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    current: object | N
    """The address of the current page, such as ``request.url``."""


class NavigationAttrs(_NavigationAttrs[str, Never], total=False):
    pass


def _split(url: str) -> SplitResult | None:
    try:
        return urlsplit(url)
    except ValueError:  # Such as "http://[x"
        return None


def _find_current(items: Iterable[NavItem], url: object) -> NavItem | None:
    """Find the item with the longest address that the current one belongs to."""
    if (page := _split(str(url))) is None:
        return None
    here, place = unquote(page.path).rstrip("/"), unquote(page.fragment)
    found: NavItem | None = None
    best = (-1, 0, False)
    for item in items:
        to = format_attr_value("to", item._address)
        if (target := _split(to)) is None:
            continue
        path, query = unquote(target.path).rstrip("/"), get_query(to)
        if not target.path or (target.netloc and target.netloc != page.netloc):
            continue
        # "/#rooms" is a place on a page, which is the page only for "/#rooms"
        has_place = bool(target.fragment)
        if has_place and unquote(target.fragment) != place:
            continue
        # "/" would fit to all pages, and "?category=cups" is only about this one
        is_part = path and not query and not has_place and here.startswith(f"{path}/")
        is_same = here == path and set(query) <= set(get_query(url))
        rank = (len(path), len(query), has_place)
        if (is_part or is_same) and rank > best:
            found, best = item, rank
    return found


def _create_item(text: Any, to: Any) -> tuple[NavItem]:
    is_address = isinstance(to, str) or not isinstance(to, Mapping | Sequence)
    if to is None or not is_address or isinstance(to, BaseElement):
        raise TypeError(
            f"Navigation() needs an address for {str(text)!r}, such as "
            f'Navigation({{"Home": "/"}}), but got one {type(to).__name__}. Write '
            "NavSection(...) for a part with a heading."
        )
    return (NavItem(text, to=to),)


def _get_padding(theme: Theme) -> str:
    """Get the space at the sides of an item, which the styles of a theme can change.

    The menu of a ``NavBar`` starts that much earlier.
    """
    return f"var(--ludic-nav-padding, var(--_ludic-nav, {theme.sizes.xs}))"


class Navigation(Component[NavItem | NavSection, NavigationAttrs]):
    """A menu in a column, or in a row inside of a :class:`NavBar`.

    Example usage:

        Navigation(
            {"Home": "/", "Orders": "/orders", "Products": "/products"},
            current=request.url,
        )

    The item whose address fits the ``current`` one best is marked, so "Orders" also at
    ``/orders/1129``. "/" fits only itself, and "/#rooms" is a place on a page, which is
    not marked on "/". Pairs such as ``[("Home", "/")]`` work too.

    Items can also be written one by one, for example in sections:

        Navigation(
            NavItem("Home", to="/"),
            NavSection(NavHeader("Shop"), NavItem("Orders", to="/orders")),
            current=request.url,
        )
    """

    classes = ["navigation"]
    styles = style.use(
        lambda theme: {
            "nav.navigation ul": {
                "list-style": "none",
                "padding": "0",
            },
            # A section, all others have the same space between them
            "nav.navigation li + li.stack": {
                "margin-block-start": theme.sizes.l,
            },
            "nav.navigation .btn": {
                "display": "block",
                "padding": f"{theme.sizes.xxxxs} {_get_padding(theme)}",
                "border-color": "transparent",
                "background": "none",
                "color": theme.colors.text,
            },
            ("nav.navigation .btn:hover", "nav.navigation .btn:focus-visible"): {
                "background-color": theme.colors.surface,
            },
            "nav.navigation .active .btn": {
                "background-color": theme.colors.surface,
                "color": theme.colors.primary.darken(1),
                "font-weight": "bold",
            },
            (".box.invert .nav-item:not(.active) > .btn:not(:hover, :focus-visible)"): {
                "color": "inherit",
            },
            # Two rows are about as long, so no item is alone in the second one
            ".navbar nav.navigation ul": {
                "display": "block",
                "text-wrap": "balance",
            },
            # The texts of the items are in line with the page, not their backgrounds
            ".navbar-content > nav.navigation": {
                "max-inline-size": "none",
                "margin-inline-start": f"calc(-1 * {_get_padding(theme)} - 1px)",
            },
            ".navbar-content > nav.navigation:last-child": {
                "margin-inline-end": f"calc(-1 * {_get_padding(theme)} - 1px)",
            },
            ".navbar nav.navigation li": {
                "display": "inline-block",
                "margin": "0",
                "inline-size": "auto",
            },
            # Four short links fit in one row of a phone, high enough for a thumb
            "@media (max-width: 30em)": {
                ".navbar": cast(Any, {"--_ludic-nav": "0.35rem"}),
                ".navbar nav.navigation .btn": {
                    "min-block-size": "2.75rem",
                    "align-content": "center",
                    "font-size": "0.9em",
                },
            },
        }
    )

    def __init__(
        self,
        *children: NodesOrData[NavItem | NavSection, AttrText],
        **attrs: Unpack[_NavigationAttrs[AttrText, None]],
    ) -> None:
        nodes = read_pairs(children, _create_item, 'Navigation({"Home": "/"})')
        self._init_element(nodes, attrs)

    @override
    def render(self) -> nav:
        children: Iterable[Any] = self.children
        if (url := self.attrs.get("current")) is not None:
            sections = [
                x.children if isinstance(x, NavSection) else [x] for x in children
            ]
            items = [
                x for section in sections for x in section if isinstance(x, NavItem)
            ]
            if current := _find_current(items, url):
                children = _mark(children, current)
        # The rules of finished applications find the list by this class
        space = "small" if self.theme.look == "1.6" else "tiny"
        return nav(
            ul(*children, classes=["stack", space]),
            **self.attrs_for(nav),
        )


def _mark(children: Iterable[Any], current: NavItem) -> Iterator[Any]:
    """Mark one item. The elements can be used again, so only copies are changed."""
    for child in children:
        if isinstance(child, NavSection):
            child = copy(child)
            child.children = tuple(_mark(child.children, current))
        elif child is current:
            child = copy(child)
            child.attrs = {**child.attrs, "active": True}
        yield child


class _PaginationAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N]):
    page: int | str
    """The number, or its text from an address."""
    pages: int | str
    url: object
    """The address of the current page, such as ``request.url``."""

    previous: NotRequired[T | N]
    next: NotRequired[T | N]


class PaginationAttrs(_PaginationAttrs[str, Never]):
    pass


class Pagination(Component[NoChildren, PaginationAttrs]):
    """Links to the pages of a long list, such as ``1 … 4 5 6 … 20``.

    Example usage:

        Pagination(page=2, pages=7, url=request.url)

    Up to seven pages are all there. A link is the address of the current page with
    another ``page``, so filters stay.
    A ``page`` that is not there is the nearest one, and a text that is no number is
    the first one. With one page or none, nothing is rendered. The texts can be
    changed, for example with ``previous="Zpět", next="Další",
    aria_label="Stránky"``.
    """

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_PaginationAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)

    def _read_number(self, name: Literal["page", "pages"]) -> int:
        if any(self.attrs.get(x) is None for x in ("page", "pages", "url")):
            raise TypeError(
                "Pagination() needs three attributes, such as "
                "Pagination(page=2, pages=7, url=request.url)."
            )
        value = self.attrs[name]
        try:
            number = int(value)
            if isinstance(value, str) or number == value:
                return number
        except (TypeError, ValueError, OverflowError):
            # A visitor can write anything there
            if isinstance(value, str) and name == "page":
                # Python does not read thousands of digits
                return sys.maxsize if value.strip().isdecimal() else 1
        raise ValueError(f"Pagination got {name}={value!r}. It can be a number.")

    def _create_link(self, text: AttrText, page: int, **attrs: Any) -> ButtonLink:
        return ButtonLink(text, to=change_query(self.attrs["url"], page=page), **attrs)

    @override
    def render(self) -> nav | Blank[Never]:
        page, pages = self._read_number("page"), self._read_number("pages")
        if pages < 2:
            return Blank()

        page = min(max(page, 1), pages)
        links: list[AnyChildren] = []
        if page > 1:
            text = self.attrs.get("previous") or "Previous"
            links.append(self._create_link(text, page - 1, rel="prev"))
        last = 0
        shown = {1, page - 1, page, page + 1, pages} - {0, pages + 1}
        # As many places as there are with "…" on both sides
        for number in range(1, pages + 1) if pages <= 7 else sorted(shown):
            if number - last == 2:  # One page takes no more space than "…"
                links.append(self._create_link(str(last + 1), last + 1))
            elif number - last > 2:
                links.append(span("…"))
            is_current = number == page
            attrs = {"kind": "primary", "aria_current": "page"} if is_current else {}
            links.append(self._create_link(str(number), number, **attrs))
            last = number
        if page < pages:
            text = self.attrs.get("next") or "Next"
            links.append(self._create_link(text, page + 1, rel="next"))

        if self.attrs.get("aria_label") is None:
            self.attrs["aria_label"] = "Pages"
        return nav(Cluster(*links, gap="xs"), **self.attrs_for(nav))


class _TableOfContentsAttrs[T: AttrText, N: Literal[None]](
    _GlobalAttrs[T, N], total=False
):
    label: T | N
    max_level: int | N


class TableOfContentsAttrsOf[T: AttrText](_TableOfContentsAttrs[T, Never], total=False):
    pass


class TableOfContentsAttrs(TableOfContentsAttrsOf[str], total=False):
    pass


class TableOfContents(Component[AnyChildren, TableOfContentsAttrs]):
    """Links to the headings found among the given elements.

    Pass the elements of a page, the table of contents picks the level 2
    headings (``H2`` or ``h2``), and with ``max_level=3`` or ``4`` also the
    deeper ones. A heading links to its ``id``, or to the id a header with an
    anchor gets, which is its text in kebab case. Headings without an id, such
    as ``H2("Example", anchor=False)``, are left out. The ``label`` is shown
    above the links.

    Example usage:

        content = [H1("Guide"), H2("Install"), Paragraph("..."), H2("Usage")]
        TableOfContents(*content, label="On this page")
    """

    classes = ["table-of-contents"]
    styles = style.use(
        lambda theme: {
            ".table-of-contents .toc-title": {
                "margin-block-end": theme.sizes.xxs,
                "color": theme.colors.text,
                "font-size": "0.8em",
                "font-weight": "bold",
                "text-transform": "uppercase",
                "letter-spacing": "0.05em",
            },
            ".box.invert .table-of-contents .toc-title": {
                "color": "inherit",
            },
            ".table-of-contents ul": {
                "list-style": "none",
                "padding": "0",
            },
            ".table-of-contents li + li": {
                "margin-block-start": theme.sizes.xxxs,
            },
            ".table-of-contents a": {
                "color": theme.colors.text.lighten(1),
                "font-size": "0.9em",
            },
            ".table-of-contents a:hover": {
                "color": theme.colors.primary.darken(1),
            },
            ".table-of-contents .level-3": {
                "padding-inline-start": theme.sizes.s,
            },
            ".table-of-contents .level-4": {
                "padding-inline-start": theme.sizes.xl,
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_TableOfContentsAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> nav:
        max_level = self.attrs.get("max_level")
        if max_level is None:
            max_level = 2
        items = []
        for child in self.children:
            level = self._heading_level(child)
            if not isinstance(child, BaseElement) or not 0 < level <= max_level:
                continue
            if target := self._target(child):
                items.append(
                    li(a(child.text, href=f"#{target}"), classes=[f"level-{level}"])
                )

        label = self.attrs.get("label")
        if self.attrs.get("aria_label") is None:
            self.attrs["aria_label"] = label or "Table of contents"
        return nav(
            *([p(label, classes=["toc-title"])] if label else []),
            ul(*items),
            **self.attrs_for(nav),
        )

    def _target(self, heading: BaseElement) -> str | None:
        """The id of the heading, or None if it is rendered without one."""
        if target := heading.attrs.get("id"):
            return format_attr_value("id", target)
        if isinstance(heading, H2 | H3 | H4):
            anchor = heading.attrs.get("anchor")
            level = self._heading_level(heading)
            header_theme = getattr(self.theme.headers, f"h{level}")
            if anchor or (header_theme.anchor and anchor is not False):
                return text_to_kebab(heading.text)
        return None

    @staticmethod
    def _heading_level(child: AnyChildren) -> int:
        if isinstance(child, H2 | h2):
            return 2
        if isinstance(child, H3 | h3):
            return 3
        if isinstance(child, H4 | h4):
            return 4
        return 0


class _NavBarAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    invert: bool | N


class NavBarAttrs(_NavBarAttrs[str, Never], total=False):
    pass


class NavBar(Component[AnyChildren, NavBarAttrs]):
    """A bar at the top of the page, which stays visible when the page scrolls.

    The children, typically a logo, links and actions, are laid out in a row
    with the space distributed between them, and wrap on narrow screens.

    Example usage:

        NavBar(
            Link("My App", to="/"),
            Cluster(Link("Docs", to="/docs"), Link("Blog", to="/blog")),
        )

    With ``invert=True``, it is dark with a light text, as :class:`Box`.
    """

    classes = ["navbar"]
    styles = style.use(
        lambda theme: {
            ".navbar": {
                "position": "sticky",
                "top": "0",
                "z-index": "10",
                "border-block-end": shared.get_line(theme),
                "background-color": theme.colors.background,
            },
            # An inverted one is a ``Box`` too, for the colors of everything in it
            ".navbar.box": {
                "padding": "0",
                "border-width": "0",
                "border-radius": "0",
                "background-color": theme.colors.text,
            },
            ".navbar :where(a:not(.btn))": {
                "color": "inherit",
            },
            ".navbar-content > :where(a:first-child)": {
                "font-weight": "bold",
            },
            ".navbar > .navbar-content": {
                "display": "flex",
                "flex-wrap": "wrap",
                "align-items": "center",
                "justify-content": "space-between",
                "gap": theme.sizes.m,
                "padding-block": theme.sizes.xs,
                "padding-inline": (
                    shared.get_edge(theme)
                    if theme.style_plain_elements
                    else theme.sizes.l
                ),
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_NavBarAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> header:
        attrs = self.attrs_for(header)
        invert = self.attrs.get("invert")
        if invert is not None and _read_value(self, "invert", invert) == "True":
            attrs["classes"] = [*_get_list(attrs.get("classes")), "box", "invert"]
        return header(div(*self.children, classes=["navbar-content"]), **attrs)
