from typing import Literal, Never, Unpack, override

from ludic.attrs import AttrText, _GlobalAttrs
from ludic.components import Component
from ludic.html import span, style
from ludic.styles.types import Color
from ludic.styles.utils import find_shade, make_shade
from ludic.styles.variables import name_value
from ludic.types import AnyChildren, Nested

from . import shared


class _BadgeAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    kind: shared.Kind | N


class BadgeAttrs(_BadgeAttrs[str, Never], total=False):
    pass


class Badge(Component[AnyChildren, BadgeAttrs]):
    """A small label for a state, in the color of its ``kind`` or neutral.

    Only ``danger`` and ``warning`` are loud, because somebody has to do something.

    Example usage:

        Badge("Paid", kind="success")
        Badge("Draft")
    """

    classes = ["badge"]
    styles = style.use(
        lambda theme: {
            ".badge": {
                "display": "inline-block",
                # Also where the layout around it stretches its children
                "max-inline-size": "fit-content",
                "padding": shared.BADGE_PADDING,
                "border": f"{theme.borders.thin} solid transparent",
                "border-radius": theme.rounding.normal,
                "background-color": (
                    f"color-mix(in srgb, {theme.colors.text} 8%, "
                    f"{theme.colors.background})"
                ),
                "color": theme.colors.text,
                "font-size": "0.9em",
                # Otherwise, white letters on red would be pale ones on white paper
                "print-color-adjust": "exact",
            },
            # The text next to it in a row breaks. ``Cluster`` has its own rule for it.
            ".badge:where(:not(.cluster > *))": {"flex-shrink": 0},
            # Elsewhere, a long one breaks and does not push a button out of its card
            ".badge:where(td *, th *)": {"white-space": "nowrap"},
            ".badge a": {"color": "inherit"},
            **{
                f".badge.{kind}": {
                    "background-color": shared.get_kind_area(theme, kind)
                }
                for kind in shared.KINDS
            },
            # A problem is louder than a good state
            **{
                f".badge.{kind}": shared.get_filled_button(
                    name_value(theme, f"badges-{kind}", Color(shade))
                )
                | {"font-weight": "bold"}
                for kind, shade in {
                    "danger": find_shade(theme.colors.danger, ["#fff"], False),
                    "warning": make_shade(theme.colors.warning, 0.83, 0.17, 1.5),
                }.items()
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_BadgeAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> span:
        return span(
            *self.children,
            **shared.add_classes(self, self.attrs_for(span), kind=shared.KINDS),
        )
