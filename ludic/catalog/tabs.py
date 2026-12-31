import hashlib
from typing import Any, Literal, Never, Unpack, override

from ludic import html
from ludic.attrs import AttrText, _GlobalAttrs
from ludic.components import Component
from ludic.format import format_attr_value
from ludic.html import div, style
from ludic.types import AnyChildren, Nested

from . import shared
from .utils import NodesOrData, read_pairs


class _TabAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N]):
    label: T


class TabAttrsOf[T: AttrText](_TabAttrs[T, Never]):
    pass


class TabAttrs(TabAttrsOf[str]):
    pass


class Tab(Component[AnyChildren, TabAttrs]):
    """One tab of :class:`Tabs`: a label and the content shown when it is selected.

    Example usage:

        Tab(CodeBlock("pip install ludic"), label="pip")
    """

    classes = ["tab-panel"]

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_TabAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        return div(*self.children, **self.attrs_for(div))


class _TabsAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    name: T | N


class TabsAttrsOf[T: AttrText](_TabsAttrs[T, Never], total=False):
    pass


class TabsAttrs(TabsAttrsOf[str], total=False):
    pass


def _create_tab(label: Any, content: Any) -> tuple[Tab]:
    return (Tab(content, label=label),)


class Tabs(Component[Tab, TabsAttrs]):
    """Tabs showing the content of one :class:`Tab` at a time.

    The tabs work without JavaScript. Each label belongs to a hidden radio
    button, so a click or the arrow keys select a tab, and CSS shows the
    content of the selected one. The first tab is selected.

    The radio buttons of one ``Tabs`` share a name, which is the ``name`` or
    the ``id`` attribute, or a name derived from the labels. Give two ``Tabs``
    with the same labels on one page different names.

    Example usage:

        Tabs(
            {
                "pip": CodeBlock("pip install ludic"),
                "uv": CodeBlock("uv add ludic"),
            }
        )

    Pairs such as ``[("pip", CodeBlock("pip install ludic"))]`` work too, and so do
    elements such as ``Tab(CodeBlock("pip install ludic"), label="pip", id="pip")``.
    """

    classes = ["tabs"]
    styles = style.use(
        lambda theme: {
            ".tabs": {
                "display": "flex",
                "flex-wrap": "wrap",
                "align-items": "flex-end",
                "column-gap": theme.sizes.xxs,
            },
            ".tabs > .tab-input": {
                "position": "absolute",
                "opacity": "0",
                "width": "1px",
                "height": "1px",
                "pointer-events": "none",
            },
            ".tabs > .tab-label": {
                "padding": f"{theme.sizes.xxxs} {theme.sizes.xs}",
                "border-block-end": f"{theme.borders.normal} solid transparent",
                "color": theme.colors.text.lighten(1),
                "font-weight": "500",
                "cursor": "pointer",
                "user-select": "none",
            },
            ".tabs > .tab-label:hover": {
                "color": theme.colors.text,
            },
            ".tabs > .tab-input:checked + .tab-label": {
                "color": theme.colors.text,
                "border-block-end-color": theme.colors.primary,
            },
            ".box.invert .tabs > .tab-input + .tab-label": {
                "color": "inherit",
            },
            ".tabs > .tab-input:focus-visible + .tab-label": {
                "outline": f"{theme.borders.normal} solid {theme.colors.primary}",
                "outline-offset": theme.borders.normal,
                "border-radius": theme.rounding.normal,
            },
            ".tabs > .tab-panel": {
                "display": "none",
                "order": "1",
                "flex-basis": "100%",
                "min-inline-size": "0",
                "padding-block-start": theme.sizes.s,
                "border-block-start": shared.get_line(theme),
            },
            ".tabs > .tab-input:checked + .tab-label + .tab-panel": {
                "display": "block",
            },
        }
    )

    def __init__(
        self,
        *children: NodesOrData[Tab, Nested[AnyChildren | None]],
        **attrs: Unpack[_TabsAttrs[AttrText, None]],
    ) -> None:
        nodes = read_pairs(children, _create_tab, 'Tabs({"First": "Text"})')
        self._init_element(nodes, attrs)

    @property
    def _tabs(self) -> list[Tab]:
        tabs = [x for x in self.children if x is not None and x != ""]
        for tab in tabs:
            if "label" not in getattr(tab, "attrs", ()):
                raise TypeError(
                    f"Tabs() got one {type(tab).__name__} without a label. Write "
                    'Tabs({"First": "Text"}) or Tab("Text", label="First").'
                )
        return tabs

    @override
    def render(self) -> div:
        name = self.attrs.get("name") or self.attrs.get("id") or self._default_name()
        parts: list[AnyChildren] = []
        for index, tab in enumerate(self._tabs):
            input_id = f"{format_attr_value('id', name)}-{index}"
            parts.append(
                html.input(
                    type="radio",
                    name=name,
                    id=input_id,
                    checked=index == 0,
                    classes=["tab-input"],
                )
            )
            parts.append(
                html.label(tab.attrs["label"], for_=input_id, classes=["tab-label"])
            )
            parts.append(tab)
        return div(*parts, **self.attrs_for(div))

    def _default_name(self) -> str:
        labels = "\x00".join(
            format_attr_value("label", tab.attrs["label"]) for tab in self._tabs
        )
        return f"tabs-{hashlib.sha256(labels.encode()).hexdigest()[:8]}"
