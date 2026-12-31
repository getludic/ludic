from collections.abc import ItemsView, Iterable, Mapping
from typing import Any, Literal, Never, Unpack, override

from ludic.attrs import AttrText, GlobalAttrs, _GlobalAttrs
from ludic.components import Component
from ludic.html import dd, dl, dt
from ludic.types import AnyChildren, Nested, PrimitiveChildren

from .utils import NodesOrData, get_heading, read_pairs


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

    # The last one is the type of ``self.attrs.items()``.
    items: (
        Mapping[str, object]
        | Iterable[tuple[str, PrimitiveChildren]]
        | ItemsView[str, object]
        | N
    )


class PairsAttrsOf[T: AttrText](_PairsAttrs[T, Never], total=False):
    """Attributes of the component ``Pairs``."""


class PairsAttrs(PairsAttrsOf[str], total=False):
    """Attributes of the component ``Pairs``."""


def _create_pair(key: Any, value: Any) -> tuple[Key, Value]:
    return Key(get_heading(key) if isinstance(key, str) else key), Value(value)


class Pairs(Component[Key | Value, PairsAttrs]):
    """Simple component rendering as the HTML ``dl`` element.

    Example usage:

        Pairs({"first_name": "John", "E-mail": "john@example.com"})

    A key like a name in Python gets a nice text, here "First Name", and others stay
    as they are. Pairs such as ``[("Age", 42)]`` work too, and so does ``items=``.

    They can also be written one by one:

        Pairs(
            Key("Name"),
            Value("John"),
            Key("Age"),
            Value(42),
        )
    """

    def __init__(
        self,
        *children: NodesOrData[Key | Value, AnyChildren | None]
        | Mapping[str, object]
        | ItemsView[str, object],
        **attrs: Unpack[_PairsAttrs[AttrText, None]],
    ) -> None:
        # A text such as "Nothing yet" is not correct HTML, but applications have it
        example = 'Pairs({"Name": "Ann"})'
        nodes = read_pairs(children, _create_pair, example, takes_text=True)
        self._init_element(nodes, attrs)

    @override
    def render(self) -> dl:
        from_items: list[Key | Value] = []

        items: Any = self.attrs.get("items") or ()
        for key, value in items.items() if isinstance(items, Mapping) else items:
            from_items += _create_pair(key, value)

        return dl(*from_items, *self.children, **self.attrs_for(dl))
