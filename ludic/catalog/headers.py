from copy import copy
from string.templatelib import Template
from typing import ClassVar, Literal, Never, Unpack, override

from ludic.attrs import AttrText, _GlobalAttrs
from ludic.components import Component, ComponentStrict
from ludic.format import format_attr_value
from ludic.html import a, div, h1, h2, h3, h4, style
from ludic.types import Nested

from . import shared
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
                "color": shared.get_quiet_text(theme, 90),
                "text-decoration": "none",
            },
            "a.anchor:hover": {
                "color": theme.colors.text,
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
            **{
                f".with-anchor > {name} + a": {
                    "margin-inline-start": space,
                    "font-size": getattr(theme.headers, name).size,
                    "line-height": shared.get_heading_line_height(theme),
                }
                for name, space in (
                    ("h1", theme.sizes.m),
                    ("h2", theme.sizes.s),
                    ("h3", theme.sizes.xs),
                    ("h4", theme.sizes.xxs),
                )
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


class _Header(ComponentStrict[str | Template, WithAnchorAttrs]):
    """What the headings below have in common."""

    _element: ClassVar[type[h1 | h2 | h3 | h4]] = h1

    def __init__(
        self,
        *children: *tuple[str | Template],
        **attrs: Unpack[_WithAnchorAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> h1 | h2 | h3 | h4 | WithAnchor:
        cls = self._element
        header = cls(*self.children, **self.attrs_for(cls))
        if anchor := self.attrs.get("anchor"):
            return WithAnchor(header, anchor=anchor)
        has_anchor = getattr(self.theme.headers, str(cls.html_name)).anchor
        return WithAnchor(header) if has_anchor and anchor is not False else header


class H1(_Header):
    """Component rendering as h1 with an optional clickable anchor."""

    _element = h1


class H2(_Header):
    """Component rendering as h2 with an optional clickable anchor."""

    _element = h2


class H3(_Header):
    """Component rendering as h3 with an optional clickable anchor."""

    _element = h3


class H4(_Header):
    """Component rendering as h4 with an optional clickable anchor."""

    _element = h4
