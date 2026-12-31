from typing import Unpack, override

from ludic.attrs import AttrText, GlobalAttrs, ImgAttrs, _GlobalAttrs, _ImgAttrs
from ludic.components import Component, ComponentStrict
from ludic.html import img, span, style
from ludic.types import AnyChildren, NoChildren


class Icon(Component[NoChildren, ImgAttrs]):
    """A picture as high as a small letter. Its ``alt`` is empty next to a text."""

    classes = ["icon"]
    styles = {
        ".icon": {
            "width": "0.75em",
            "height": "0.75em",
        },
    }

    def __init__(
        self, *children: NoChildren, **attrs: Unpack[_ImgAttrs[AttrText, None]]
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> img:
        return img(*self.children, **self.attrs)


class WithIcon(ComponentStrict[Icon, AnyChildren, GlobalAttrs]):
    """An icon and its text, which can be in a paragraph too.

    Example usage:

        WithIcon(Icon(src="/truck.svg", alt=""), "Delivery in two days")
    """

    classes = ["with-icon"]
    styles = style.use(
        lambda theme: {
            ".with-icon": {
                "display": "inline-flex",
                "align-items": "baseline",
            },
            ".with-icon .icon": {
                "margin-inline-end": theme.sizes.s,
            },
        }
    )

    def __init__(
        self,
        *children: *tuple[Icon, AnyChildren],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> span:
        return span(*self.children, **self.attrs)
