from typing import Any, Literal, Never, Unpack, cast, override

from ludic.attrs import AttrText, _GlobalAttrs
from ludic.base import BaseElement
from ludic.components import Component
from ludic.html import div, p, style
from ludic.types import AnyChildren, Nested

from . import shared


class _StatAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    label: AnyChildren | N
    note: AnyChildren | N
    kind: shared.Kind | N


class StatAttrs(_StatAttrs[str, Never], total=False):
    pass


class Stat(Component[AnyChildren, StatAttrs]):
    """A large number or a price, with a label above it and a note below it.

    Example usage:

        Stat("€29 a year")
        Stat("1,240", label="Orders", note="5 % more than last week")
        Stat("310 kWh", note="4 % less than last year", kind="danger")

    The note has the color of the ``kind``, for example for a change to the better, and
    without a note the number has it.
    The label and the note are one component or a text. It is not a heading. Screen
    readers read the label, the number and the note.
    """

    classes = ["stat"]
    styles = style.use(
        lambda theme: {
            ".stat > *": {
                "margin": "0",
                "font-size": "0.9em",
            },
            ".stat > .stat-value": {
                "font-size": theme.headers.h2.size,
                "font-weight": cast(Any, theme.headers.weight or "bold"),
                "line-height": shared.get_heading_line_height(theme),
            },
            # Not stronger, so that it stays light in an inverted box
            **{
                f":where(.{kind}) > .stat-value + *": {
                    **shared.get_kind_text(theme, kind),
                    "font-weight": "bold",
                }
                for kind in shared.KINDS
            },
            **{
                f":where(.{kind}) > .stat-value:where(:last-child)": (
                    shared.get_kind_text(theme, kind)
                )
                for kind in shared.KINDS
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_StatAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        label, note = (
            # A paragraph cannot contain a component such as Cluster
            None if x in (None, "") else div(x) if isinstance(x, BaseElement) else p(x)
            for x in (self.attrs.get("label"), self.attrs.get("note"))
        )
        return div(
            label,
            p(*self.children, classes=["stat-value"]),
            note,
            **shared.add_classes(self, self.attrs_for(div), kind=shared.KINDS),
        )
