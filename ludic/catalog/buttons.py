from typing import Any, Literal, Unpack, override

from ludic import attrs
from ludic.attrs import AttrText, ButtonAttrs
from ludic.components import Component
from ludic.html import a, button, style
from ludic.styles.themes import Theme
from ludic.styles.types import GlobalStyles
from ludic.types import AnyChildren, Nested

from . import shared
from .typography import Link, _LinkAttrs


# Only ``__init__`` takes them, so a subclass can pass ``self.attrs`` to ``button``.
class _LookAttrs[N: Literal[None]](attrs.Attrs, total=False):
    kind: shared.ButtonKind | N
    size: shared.ButtonSize | N


class _ButtonAttrs[T: AttrText, N: Literal[None]](
    attrs._ButtonAttrs[T, N], _LookAttrs[N], total=False
):
    pass


class _ButtonLinkAttrs[T: AttrText, N: Literal[None]](_LinkAttrs[T, N], _LookAttrs[N]):
    pass


def _get_attrs(component: Button | ButtonLink, attrs: Any) -> dict[str, Any]:
    return shared.add_classes(
        component, attrs, kind=shared.BUTTON_KINDS, size=shared.BUTTON_SIZES
    )


def _get_quiet_secondary(theme: Theme) -> GlobalStyles:
    """Get a tint for the secondary button, which was louder than the primary one.

    The primary button is filled, and one without a kind has only a line. The tint is
    from the color of the text around, so it is right on light and on dark areas.
    An area of a design can say another one in ``--look-shade``.
    """
    # Only for the designs, because finished applications know the filled one
    if getattr(theme, "look", None) is None:
        return {}
    return {
        ".btn.secondary": {
            "background-color": "var(--look-shade, "
            "color-mix(in srgb, currentcolor 11%, transparent))",
            "border-color": "transparent",
            "color": "inherit",
        },
        # A stronger tint would make the text of a dark theme hard to read
        ".btn.secondary:is(:hover, :focus)": {
            "border-color": "currentcolor",
            "background-image": "none",
        },
    }


class Button(Component[AnyChildren, ButtonAttrs]):
    """A button, quiet or in the color of its ``kind``.

    Example usage:

        Button("Edit", size="small")
        Button("Delete", kind="danger", hx_delete="/orders/1")

    A theme can set the colors of a quiet one with
    :class:`ludic.styles.themes.Buttons`. In a form, the first button is filled with the
    primary color, because it sends the form.
    """

    classes = ["btn"]
    styles = style.use(
        lambda theme: {
            ".btn": shared.get_button(theme),
            ".btn:enabled": {
                "cursor": "pointer",
            },
            f".btn:where(button){shared.SUBMIT}": shared.get_primary_button(theme),
            (".btn:hover", ".btn:focus"): shared.get_active_button(),
            ".btn:disabled": shared.get_disabled_button(),
            ".btn.small": {
                "font-size": "0.9em",
                "padding": f"{theme.sizes.xxxxs * 0.6} {theme.sizes.xxs}",
            },
            ".btn.large": {
                "font-size": "1.2em",
                "padding": f"{theme.sizes.xs} {theme.sizes.l}",
            },
            ".invert .btn": {
                "background-color": theme.colors.text,
                "color": theme.colors.background,
                "border-color": shared.get_quiet_text(theme, 50),
            },
            **{
                f".btn.{kind}": shared.get_filled_button(getattr(theme.colors, kind))
                for kind in shared.BUTTON_KINDS
            },
            ".btn.primary": shared.get_primary_button(theme),
            **_get_quiet_secondary(theme),
            "@media print": {
                ".btn.btn": shared.get_printed_button(),  # As strong as with a kind
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_ButtonAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> button:
        return button(*self.children, **_get_attrs(self, self.attrs))


class ButtonLink(Link):
    """A link that looks like :class:`Button`, for example to a page with a form.

    Example usage:

        ButtonLink("New order", to="/orders/new", kind="primary")
    """

    classes = ["btn"]

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_ButtonLinkAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> a:
        link = super().render()
        return a(*link.children, **_get_attrs(self, link.attrs))


class ButtonPrimary(Button):
    """The same as ``Button(..., kind="primary")``."""

    classes = ["btn", "primary"]


class ButtonSecondary(Button):
    """The same as ``Button(..., kind="secondary")``."""

    classes = ["btn", "secondary"]


class ButtonSuccess(Button):
    """The same as ``Button(..., kind="success")``."""

    classes = ["btn", "success"]


class ButtonDanger(Button):
    """The same as ``Button(..., kind="danger")``."""

    classes = ["btn", "danger"]


class ButtonWarning(Button):
    """The same as ``Button(..., kind="warning")``."""

    classes = ["btn", "warning"]


class ButtonInfo(Button):
    """The same as ``Button(..., kind="info")``."""

    classes = ["btn", "info"]
