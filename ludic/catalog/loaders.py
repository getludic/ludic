from typing import Literal, Never, NotRequired, Unpack, override

from ludic.attrs import AttrText, GlobalAttrs, _GlobalAttrs
from ludic.components import Component
from ludic.html import div, style
from ludic.types import AnyChildren, Nested, URLType


class Loading(Component[AnyChildren, GlobalAttrs]):
    classes = ["loader"]
    styles = style.use(
        lambda theme: {
            ".loader": {
                "text-align": "center",
            },
            ".lds-ellipsis": {
                "display": "inline-block",
                "position": "relative",
                "width": theme.sizes.m * 5,
                "height": theme.sizes.m,
                "margin": theme.sizes.xl,
            },
            ".lds-ellipsis div": {
                "position": "absolute",
                "width": theme.sizes.m,
                "height": theme.sizes.m,
                "border-radius": "50%",
                "background": theme.colors.dark,
                "animation-timing-function": "cubic-bezier(0, 1, 1, 0)",
            },
            ".lds-ellipsis div:nth-child(1)": {
                "left": "8px",
                "animation": "lds-ellipsis1 0.6s infinite",
            },
            ".lds-ellipsis div:nth-child(2)": {
                "left": "8px",
                "animation": "lds-ellipsis2 0.6s infinite",
            },
            ".lds-ellipsis div:nth-child(3)": {
                "left": "32px",
                "animation": "lds-ellipsis2 0.6s infinite",
            },
            ".lds-ellipsis div:nth-child(4)": {
                "left": "56px",
                "animation": "lds-ellipsis3 0.6s infinite",
            },
            "@keyframes lds-ellipsis1": {
                "0%": {
                    "transform": "scale(0)",
                },
                "100%": {
                    "transform": "scale(1)",
                },
            },
            "@keyframes lds-ellipsis3": {
                "0%": {
                    "transform": "scale(1)",
                },
                "100%": {
                    "transform": "scale(0)",
                },
            },
            "@keyframes lds-ellipsis2": {
                "0%": {
                    "transform": "translate(0, 0)",
                },
                "100%": {
                    "transform": "translate(24px, 0)",
                },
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
    def render(self) -> div:
        return div(
            div(div(), div(), div(), div(), classes=["lds-ellipsis"]),
            **self.attrs_for(div),
        )


class _LazyLoaderAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N]):
    load_url: URLType
    placeholder: NotRequired[AnyChildren | N]


class LazyLoaderAttrsOf[T: AttrText](_LazyLoaderAttrs[T, Never]):
    pass


class LazyLoaderAttrs(LazyLoaderAttrsOf[str]):
    pass


class LazyLoader(Component[AnyChildren, LazyLoaderAttrs]):
    """Lazy loader component using HTMX attributes.

    Usage:

        LazyLoader(
            load_url="https://example.com/svg-file"
        )
    """

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_LazyLoaderAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> div:
        if self.attrs.get("hx_trigger") is None:
            self.attrs["hx_trigger"] = "load"
        if self.attrs.get("hx_get") is None:
            self.attrs["hx_get"] = self.attrs["load_url"]
        if self.attrs.get("hx_swap") is None:
            self.attrs["hx_swap"] = "outerHTML"
        placeholder = self.attrs.get("placeholder")
        return div(
            Loading() if placeholder is None else placeholder, **self.attrs_for(div)
        )
