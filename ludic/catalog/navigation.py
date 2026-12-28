from typing import Literal, Never, NotRequired, Unpack, override

from ludic.attrs import AttrText, GlobalAttrs, _GlobalAttrs
from ludic.base import BaseElement
from ludic.components import Component, ComponentStrict
from ludic.format import format_attr_value
from ludic.html import a, div, h2, h3, h4, header, li, nav, p, style, ul
from ludic.types import AnyChildren, Nested, PrimitiveChildren

from .buttons import ButtonLink
from .headers import H2, H3, H4
from .typography import LinkAttrs
from .utils import text_to_kebab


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

    @override
    def render(self) -> li:
        # The list can be shared with other elements, so it must not be changed.
        attrs = self.attrs_for(li)
        attrs["classes"] = list(self.attrs.get("classes") or [])

        if self.attrs.get("active_subsection", False):
            attrs["classes"].append("active-subsection")

        link_attrs: LinkAttrs = {
            "to": self.attrs["to"],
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


class Navigation(Component[NavItem | NavSection, GlobalAttrs]):
    """Simple component simulating a navigation bar.

    Example usage:

        Navigation(
            NavItem("Home", to="/"),
            NavItem("About", to="/about"),
        )
    """

    classes = ["navigation"]
    styles = style.use(
        lambda theme: {
            "nav.navigation ul": {
                "list-style": "none",
                "padding": "0",
            },
            "nav.navigation .btn": {
                "display": "block",
                "padding": f"{theme.sizes.xxxxs} {theme.sizes.xs}",
                "background": "none",
                "color": theme.colors.dark,
            },
            ("nav.navigation .btn:hover", "nav.navigation .btn:focus-visible"): {
                "background-color": theme.colors.light,
            },
            "nav.navigation .active .btn": {
                "background-color": theme.colors.light,
                "color": theme.colors.primary.darken(1),
                "font-weight": "600",
            },
            (".box.invert .nav-item:not(.active) > .btn:not(:hover, :focus-visible)"): {
                "color": "inherit",
            },
        }
    )

    def __init__(
        self,
        *children: Nested[NavItem | NavSection | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> nav:
        return nav(
            ul(*self.children, classes=["stack", "small"]),
            **self.attrs_for(nav),
        )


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
                "color": theme.colors.dark,
                "font-size": theme.fonts.size * 0.8,
                "font-weight": "600",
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
                "color": theme.colors.dark.lighten(1),
                "font-size": theme.fonts.size * 0.9,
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
            header_theme = {
                2: self.theme.headers.h2,
                3: self.theme.headers.h3,
                4: self.theme.headers.h4,
            }[self._heading_level(heading)]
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


class NavBar(Component[AnyChildren, GlobalAttrs]):
    """A bar at the top of the page, which stays visible when the page scrolls.

    The children, typically a logo, links and actions, are laid out in a row
    with the space distributed between them, and wrap on narrow screens.

    Example usage:

        NavBar(
            Link("My App", to="/"),
            Cluster(Link("Docs", to="/docs"), Link("Blog", to="/blog")),
        )
    """

    classes = ["navbar"]
    styles = style.use(
        lambda theme: {
            ".navbar": {
                "position": "sticky",
                "top": "0",
                "z-index": "10",
                "border-block-end": (
                    f"{theme.borders.thin} solid {theme.colors.light.darken(1)}"
                ),
                "background-color": (
                    f"color-mix(in srgb, {theme.colors.white} 85%, transparent)"
                ),
                "backdrop-filter": "blur(12px)",
            },
            ".navbar > .navbar-content": {
                "display": "flex",
                "flex-wrap": "wrap",
                "align-items": "center",
                "justify-content": "space-between",
                "gap": theme.sizes.m,
                "padding-block": theme.sizes.xs,
                "padding-inline": theme.sizes.l,
            },
            # A long word in a child must not make a narrow window wider
            ".navbar > .navbar-content > *": {
                "min-inline-size": "0",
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
    def render(self) -> header:
        return header(
            div(*self.children, classes=["navbar-content"]),
            **self.attrs_for(header),
        )
