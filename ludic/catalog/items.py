from collections.abc import ItemsView, Iterable
from typing import Any, Literal, Never, Unpack, cast, override

from ludic.attrs import AttrText, GlobalAttrs, _GlobalAttrs
from ludic.components import Component
from ludic.html import dd, dl, dt
from ludic.types import Nested, PrimitiveChildren

from .utils import attr_to_camel


class Key(Component[PrimitiveChildren, GlobalAttrs]):
    """Simple component rendering as the HTML ``dt`` element."""

    def __init__(
        self,
        *children: Nested[PrimitiveChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> dt:
        return dt(*self.children, **self.attrs)


class Value(Component[PrimitiveChildren, GlobalAttrs]):
    """Simple component rendering as the HTML ``dd`` element."""

    def __init__(
        self,
        *children: Nested[PrimitiveChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> dd:
        return dd(*self.children, **self.attrs)


class _PairsAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    """Attributes of the component ``Pairs``."""

    # The second one is the type of ``self.attrs.items()``.
    items: Iterable[tuple[str, PrimitiveChildren]] | ItemsView[str, object] | N


class PairsAttrsOf[T: AttrText](_PairsAttrs[T, Never], total=False):
    """Attributes of the component ``Pairs``."""


class PairsAttrs(PairsAttrsOf[str], total=False):
    """Attributes of the component ``Pairs``."""


class Pairs(Component[Key | Value, PairsAttrs]):
    """Simple component rendering as the HTML ``dl`` element.

    Example usage:

        Pairs(
            Key("Name"),
            Value("John"),
            Key("Age"),
            Value(42),
        )

    The components accepts the ``items`` attribute, which allow the following usage:

        Pairs(
            items=[("name", "John"), ("age", 42)],
        )

    Or alternatively:

        Pairs(
            items={"name": "John", "age": 42}.items(),
        )
    """

    def __init__(
        self,
        *children: Nested[Key | Value | None],
        **attrs: Unpack[_PairsAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> dl:
        from_items: list[Key | Value] = []

        items = cast("Iterable[tuple[str, Any]]", self.attrs.get("items") or ())
        for key, value in items:
            from_items.append(Key(attr_to_camel(key)))
            from_items.append(Value(value))

        return dl(*from_items, *self.children, **self.attrs_for(dl))
