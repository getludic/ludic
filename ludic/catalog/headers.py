from copy import copy
from string.templatelib import Template
from typing import Literal, Never, Unpack, override

from ludic.attrs import AttrText, _GlobalAttrs
from ludic.components import Component, ComponentStrict
from ludic.format import format_attr_value
from ludic.html import a, div, h1, h2, h3, h4, style
from ludic.types import Nested

from .utils import text_to_kebab


class _AnchorAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N]):
    target: T


class AnchorAttrsOf[T: AttrText](_AnchorAttrs[T, Never]):
    pass


class AnchorAttrs(AnchorAttrsOf[str]):
    pass


class Anchor(Component[str, AnchorAttrs]):
    """Component representing a clickable anchor."""

    classes = ["anchor"]
    styles = style.use(
        lambda theme: {
            "a.anchor": {
                "font-family": theme.fonts.secondary,
                # Less visible than the heading, but still readable
                "color": (
                    f"color-mix(in srgb, {theme.colors.dark} 80%, {theme.colors.white})"
                ),
                "text-decoration": "none",
            },
            "a.anchor:hover": {
                "color": theme.colors.dark,
                "text-decoration": "none",
            },
        }
    )

    def __init__(
        self,
        *children: Nested[str | None],
        **attrs: Unpack[_AnchorAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> a:
        attrs = self.attrs_for(a)
        attrs.pop("target", None)  # Here, it is the id of the header
        attrs["href"] = f"#{format_attr_value('id', self.attrs['target'])}"
        return a(*(self.children or ("#",)), **attrs)


class _WithAnchorAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    anchor: Anchor | bool | N


class WithAnchorAttrsOf[T: AttrText](_WithAnchorAttrs[T, Never], total=False):
    pass


class WithAnchorAttrs(WithAnchorAttrsOf[str], total=False):
    pass


class WithAnchor(ComponentStrict[h1 | h2 | h3 | h4 | str | Template, WithAnchorAttrs]):
    """Component which renders its content (header) with a clickable anchor.

    The ``id`` goes to the header if it has none, because the anchor links to it. The
    other attributes go to the ``div`` around both.
    """

    classes = ["with-anchor"]
    styles = style.use(
        lambda theme: {
            ".with-anchor": {
                "display": "flex",
                "flex-wrap": "wrap",
                "justify-content": "flex-start",
            },
            ".with-anchor > h1 + a": {
                "margin-inline-start": theme.sizes.m,
                "font-size": theme.headers.h1.size,
                "line-height": round(theme.line_height * 0.9, 2),
            },
            ".with-anchor > h2 + a": {
                "margin-inline-start": theme.sizes.s,
                "font-size": theme.headers.h2.size,
                "line-height": round(theme.line_height * 0.9, 2),
            },
            ".with-anchor > h3 + a": {
                "margin-inline-start": theme.sizes.xs,
                "font-size": theme.headers.h3.size,
                "line-height": round(theme.line_height * 0.9, 2),
            },
            ".with-anchor > h4 + a": {
                "margin-inline-start": theme.sizes.xxs,
                "font-size": theme.headers.h4.size,
                "line-height": round(theme.line_height * 0.9, 2),
            },
        }
    )

    def __init__(
        self,
        *children: *tuple[h1 | h2 | h3 | h4 | str | Template],
        **attrs: Unpack[_WithAnchorAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        element: h1 | h2 | h3 | h4
        if isinstance(self.children[0], h1 | h2 | h3 | h4):
            element = self.children[0]
        else:
            element = h1(*self.children)

        attrs = self.attrs_for(div)
        id = element.attrs.get("id")
        if id is None:
            if (id := attrs.pop("id", None)) is None:
                id = text_to_kebab(element.text)
            element = copy(element)  # It can be used again somewhere else
            element.attrs = {**element.attrs, "id": id}

        return div(
            element,
            (
                self.attrs["anchor"]
                if isinstance(self.attrs.get("anchor"), Anchor)
                else Anchor(target=id)
            ),
            **attrs,
        )


class H1(ComponentStrict[str | Template, WithAnchorAttrs]):
    """Component rendering as h1 with an optional clickable anchor."""

    def __init__(
        self,
        *children: *tuple[str | Template],
        **attrs: Unpack[_WithAnchorAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> h1 | WithAnchor:
        header = h1(*self.children, **self.attrs_for(h1))
        anchor = self.attrs.get("anchor")
        if anchor:
            return WithAnchor(header, anchor=anchor)
        elif self.theme.headers.h1.anchor and anchor is not False:
            return WithAnchor(header)
        else:
            return header


class H2(ComponentStrict[str | Template, WithAnchorAttrs]):
    """Component rendering as h2 with an optional clickable anchor."""

    def __init__(
        self,
        *children: *tuple[str | Template],
        **attrs: Unpack[_WithAnchorAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> h2 | WithAnchor:
        header = h2(*self.children, **self.attrs_for(h2))
        anchor = self.attrs.get("anchor")
        if anchor:
            return WithAnchor(header, anchor=anchor)
        elif self.theme.headers.h2.anchor and anchor is not False:
            return WithAnchor(header)
        else:
            return header


class H3(ComponentStrict[str | Template, WithAnchorAttrs]):
    """Component rendering as h3 with an optional clickable anchor."""

    def __init__(
        self,
        *children: *tuple[str | Template],
        **attrs: Unpack[_WithAnchorAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> h3 | WithAnchor:
        header = h3(*self.children, **self.attrs_for(h3))
        anchor = self.attrs.get("anchor")
        if anchor:
            return WithAnchor(header, anchor=anchor)
        elif self.theme.headers.h3.anchor and anchor is not False:
            return WithAnchor(header)
        else:
            return header


class H4(ComponentStrict[str | Template, WithAnchorAttrs]):
    """Component rendering as h4 with an optional clickable anchor."""

    def __init__(
        self,
        *children: *tuple[str | Template],
        **attrs: Unpack[_WithAnchorAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> h4 | WithAnchor:
        header = h4(*self.children, **self.attrs_for(h4))
        anchor = self.attrs.get("anchor")
        if anchor:
            return WithAnchor(header, anchor=anchor)
        elif self.theme.headers.h4.anchor and anchor is not False:
            return WithAnchor(header)
        else:
            return header
