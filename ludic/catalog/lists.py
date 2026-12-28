from typing import Unpack, override

from ludic.attrs import AttrText, GlobalAttrs, OlAttrs, _GlobalAttrs, _OlAttrs
from ludic.components import Component
from ludic.html import li, ol, ul
from ludic.types import AnyChildren, Nested


class Item(Component[AnyChildren, GlobalAttrs]):
    """Simple component simulating an item in a list.

    Example usage:

        Item("Item 1")
    """

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> li:
        return li(*self.children, **self.attrs)


class List(Component[AnyChildren, GlobalAttrs]):
    """Simple component simulating a list.

    There is basically just an alias for the :class:`ul` element
    without the requirement to pass `li` as children.

    Example usage:

        List("Item 1", "Item 2")
        List(Item("Item 1"), li("Item 2"))
    """

    template_wrap_in = Item

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_GlobalAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> ul:
        children = (
            child if isinstance(child, Item | li) else Item(child)
            for child in self.children
            if child is not None
        )
        return ul(*children, **self.attrs_for(ul))


class NumberedList(Component[AnyChildren, OlAttrs]):
    """Simple component simulating a numbered list.

    There is basically just an alias for the :class:`ol` element
    without the requirement to pass `li` as children.

    Example usage:

        NumberedList("Item 1", "Item 2")
        NumberedList(Item("Item 1"), li("Item 2"))
    """

    template_wrap_in = Item

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_OlAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> ol:
        children = (
            child if isinstance(child, Item | li) else Item(child)
            for child in self.children
            if child is not None
        )
        return ol(*children, **self.attrs_for(ol))
