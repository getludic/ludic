from typing import Literal, Never, NotRequired, Unpack, override

from ludic.attrs import AttrText, GlobalAttrs, _GlobalAttrs
from ludic.components import Component
from ludic.html import div, style
from ludic.types import AnyChildren, Nested, URLType


class Loading(Component[AnyChildren, GlobalAttrs]):
    """Moving dots to show while something is loading, with a text or without."""

    classes = ["loader"]
    styles = style.use(
        lambda theme: {
            ".loader": {
                "text-align": "center",
            },
            # Quiet dots, whose size is the one of the letters here
            ".lds-ellipsis": {
                "display": "inline-block",
                "position": "relative",
                "width": "5em",
                "height": "1em",
                "margin": theme.sizes.m,
                "font-size": theme.sizes.m * 0.5,
                "opacity": "0.7",
            },
            ".lds-ellipsis div": {
                "position": "absolute",
                "width": "1em",
                "height": "1em",
                "border-radius": "50%",
                "background": "currentcolor",
                "animation-timing-function": "cubic-bezier(0, 1, 1, 0)",
            },
            **{
                f".lds-ellipsis div:nth-child({index})": {
                    "left": left,
                    "animation": f"lds-ellipsis{name} 0.6s infinite",
                }
                for index, left, name in (
                    (1, "0.5em", 1),
                    (2, "0.5em", 2),
                    (3, "2em", 2),
                    (4, "3.5em", 3),
                )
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
                    "transform": "translate(1.5em, 0)",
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
            div(*self.children) if self.children else None,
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
            if "load_url" not in self.attrs:
                raise TypeError(
                    "LazyLoader() needs the address of what it loads, such as "
                    'LazyLoader(load_url="/orders").'
                )
            self.attrs["hx_get"] = self.attrs["load_url"]
        if self.attrs.get("hx_swap") is None:
            self.attrs["hx_swap"] = "outerHTML"
        placeholder = self.attrs.get("placeholder")
        return div(
            Loading() if placeholder is None else placeholder, **self.attrs_for(div)
        )
