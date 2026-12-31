from typing import Literal, Unpack, override

from ludic.attrs import AttrText, GlobalAttrs, _GlobalAttrs
from ludic.components import Component
from ludic.html import div, style
from ludic.styles.themes import Theme
from ludic.styles.types import GlobalStyles
from ludic.types import AnyChildren, Nested

from . import shared


class Title(Component[AnyChildren, GlobalAttrs]):
    """The title of a :class:`Message`, which is its first child."""

    classes = ["title"]

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        return div(*self.children, **self.attrs)


# Only ``__init__`` takes it, so a subclass can pass ``self.attrs`` to ``div``.
class _MessageAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    kind: shared.Kind | N


_IN_ROW = ".message:is(.cluster > *, .entry *, td *, li > *)"
# What stands there directly, and not in a card or a box with the color of the page
_LIGHT = ":is(.card, .box:not(.invert, .transparent))"
_ON_COLOR = (
    f".box.invert .message:not(.box.invert {_LIGHT} *)",
    f".card:is({', '.join(f'.{x}' for x in shared.BUTTON_KINDS)}) .message",
)


def _get_kind_styles(theme: Theme, kind: shared.Kind) -> GlobalStyles:
    color, paper = getattr(theme.colors, kind), theme.colors.background
    return {
        f".message.{kind}": {
            "background-color": f"color-mix(in srgb, {color} 8%, {paper})",
            "border-color": f"color-mix(in srgb, {color} 40%, {paper})",
        },
        (f".message.{kind} > .title", f".compact .message.{kind} > :first-child"): {
            "background-color": shared.get_kind_area(theme, kind),
        },
    }


class Message(Component[AnyChildren, GlobalAttrs]):
    """A framed text about what happened, in the color of its ``kind`` or neutral.

    Example usage:

        Message(Title("Saved"), "The order is on its way.", kind="success")
        Message("The card was declined.", kind="danger")

    It is as wide as its place, and in a row only as its text. On a colored ground, such
    as a :class:`ludic.catalog.layouts.Box` with ``invert=True``, it has the colors of
    that ground, so its words have to say how bad it is.
    """

    classes = ["message"]
    styles = style.use(
        lambda theme: {
            ".message": {
                "background-color": theme.colors.background,
                "border": shared.get_line(theme),
                "border-radius": theme.rounding.more,
            },
            ".message > .title": {
                "padding-inline": theme.sizes.l,
                "padding-block": theme.sizes.s,
                "border-start-start-radius": "inherit",
                "border-start-end-radius": "inherit",
                "background-color": theme.colors.surface,
                "font-weight": "bold",
            },
            ".message > .title:last-child": {"border-radius": "inherit"},
            # The color of a link is made for the page, not for the one of every title
            ".message > :is(.title, .compact .content:first-child) a:not(.btn)": {
                "color": "inherit",
            },
            ".message > .content": {
                "padding-inline": theme.sizes.l,
                "padding-block": theme.sizes.s,
            },
            # Without a title, it is a strip
            ":where(.compact) .message > .content:where(:first-child)": {
                "padding": f"{theme.sizes.xxs} {theme.sizes.s}",
                "border-radius": "inherit",
            },
            # The lines of a text, but a layout, a table or a form can be wider
            ".message > .content:where(:not(:has(> :is(div, form, table))))": {
                "padding-inline-end": (
                    f"max({theme.sizes.l}, 100% - {theme.measure} - {theme.sizes.l})"
                ),
            },
            ".compact :is(.warning, .danger) > .content:first-child:not(:has(p))": {
                "font-weight": "bold",
            },
            **{
                selector: rule
                for kind in shared.KINDS
                for selector, rule in _get_kind_styles(theme, kind).items()
            },
            # Like a badge
            _IN_ROW: {
                "inline-size": "fit-content",
                "border-radius": theme.rounding.normal,
                "font-size": "0.9em",
            },
            f"{_IN_ROW} > :is(.title, .content)": {
                "padding": shared.BADGE_PADDING,
            },
            _ON_COLOR: {
                "background-color": "transparent",
                "border-color": "color-mix(in srgb, currentcolor 40%, transparent)",
                "color": "inherit",
            },
            tuple(f"{x} > *" for x in _ON_COLOR): {
                "background-color": "transparent",
            },
            tuple(f"{x} > .title + .content" for x in _ON_COLOR): {
                "padding-block-start": "0",
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_MessageAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        attrs = shared.add_classes(self, self.attrs, kind=shared.KINDS)
        has_title = bool(self.children) and isinstance(self.children[0], Title)
        title, content = self.children[:has_title], self.children[has_title:]
        # The rules of finished applications count on an empty one
        is_alone = has_title and all(x is None or x == "" for x in content)
        if is_alone and self.theme.look != "1.6":
            return div(*title, **attrs)
        return div(*title, div(*content, classes=["content"]), **attrs)


class MessageSuccess(Message):
    """The same as ``Message(..., kind="success")``."""

    classes = ["message", "success"]


class MessageInfo(Message):
    """The same as ``Message(..., kind="info")``."""

    classes = ["message", "info"]


class MessageWarning(Message):
    """The same as ``Message(..., kind="warning")``."""

    classes = ["message", "warning"]


class MessageDanger(Message):
    """The same as ``Message(..., kind="danger")``."""

    classes = ["message", "danger"]
