from typing import Literal, Never, Unpack, override

from ludic.attrs import AttrText, _GlobalAttrs
from ludic.components import Component
from ludic.html import a, div, style
from ludic.types import AnyChildren, Nested

from . import shared


class _CardAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    to: T | N
    kind: shared.ButtonKind | N


class CardAttrsOf[T: AttrText](_CardAttrs[T, Never], total=False):
    pass


class CardAttrs(CardAttrsOf[str], total=False):
    pass


# A row with nothing but buttons or badges
_CLUSTER = ".cluster:not(:has(> :not(button, .btn, form, .badge)))"


class Card(Component[AnyChildren, CardAttrs]):
    """A framed box for a short piece of content, such as a feature.

    The children are stacked with a small space between them. With ``to``,
    the whole card is a link, and with a ``kind``, its line is stronger and in this
    color. Put cards in a :class:`ludic.catalog.layouts.Grid` to lay them out in
    responsive columns. A button or a badge at the end is at the bottom, in line with
    the others.

    Example usage:

        Grid(
            Card(h3("Typed"), Paragraph("Mypy checks the markup.")),
            Card(h3("Fast"), Paragraph("Renders plain strings."), to="/docs"),
            Card(h3("Free"), Paragraph("For everybody."), kind="primary"),
        )
    """

    classes = ["card"]
    styles = style.use(
        lambda theme: {
            ".card": {
                "display": "flex",
                "flex-direction": "column",
                "gap": theme.sizes.xs,
                "padding": f"{theme.sizes.l} {shared.get_side(theme.sizes.l)}",
                "border": shared.get_line(theme),
                "border-radius": theme.rounding.more,
                "background-color": theme.colors.card,
                "color": theme.colors.text,
            },
            "@media print": {
                ".card": {
                    "break-inside": "avoid",
                },
            },
            ".card > *": {
                "margin": "0",
            },
            # A button is as wide as its text, as in Stack
            ".card > :where(button, .btn)": {
                "align-self": "flex-start",
            },
            f".card > :where({shared.BUTTONS}, .badge, {_CLUSTER}):last-child": {
                "margin-block-start": "auto",
            },
            # The title breaks before a badge goes below it, or gets two lines
            ".card > .cluster.justify-space-between > :is(h2, h3, h4)": {
                "flex": "1 1 min-content",
            },
            "a.card": {
                "text-decoration": "none",
                "transition": "border-color 0.15s, transform 0.15s",
            },
            ("a.card:hover", "a.card:focus-visible"): {
                "border-color": theme.colors.primary,
                "text-decoration": "none",
                "transform": "translateY(-2px)",
            },
            # The shadow makes the line wider and does not move the content
            **{
                f".card.{kind}": {
                    "border-color": getattr(theme.colors, kind),
                    "box-shadow": f"inset 0 0 0 1px {getattr(theme.colors, kind)}",
                }
                for kind in shared.BUTTON_KINDS
            },
            "@media (prefers-reduced-motion: reduce)": {
                "a.card": {
                    "transition": "none",
                },
                "a.card:hover": {
                    "transform": "none",
                },
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_CardAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div | a:
        tag = a if self.attrs.get("to") else div
        attrs = shared.add_classes(self, self.attrs_for(tag), kind=shared.BUTTON_KINDS)
        if to := self.attrs.get("to"):
            return a(*self.children, href=to, **attrs)
        return div(*self.children, **attrs)
