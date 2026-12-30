from typing import Any, ClassVar, Generic

from .attrs import NoAttrs
from .base import WRITERS, BaseElement, write_children
from .format import RenderedHTML
from .types import Nested, TAttrs, TChildren, TChildrenArgs


class Element(Generic[TChildren, TAttrs], BaseElement):
    """Base class for Ludic elements.

    Args:
        *children (TChild): The children of the element.
        **attrs (Unpack[TAttrs]): The attributes of the element.
    """

    # Subclasses narrow the attributes of the base element. That is safe as long as
    # nobody assigns a wider value to them through the base class.
    children: tuple[TChildren, ...]  # ty: ignore[incompatible-mutable-override]
    attrs: TAttrs  # ty: ignore[incompatible-mutable-override]

    formatter_wrap_in: ClassVar[type[BaseElement] | None] = None

    def __init__(
        self,
        *children: Nested[TChildren],
        # ``Unpack`` does not accept a type variable, see
        # https://github.com/python/typing/issues/1399. The mypy plugin generates
        # an ``__init__`` with the attributes for each subclass.
        **attrs: Any,
    ) -> None:
        self._init_element(children, attrs)


class ElementStrict(Generic[*TChildrenArgs, TAttrs], BaseElement):
    """Base class for strict elements (elements with concrete types of children).

    Args:
        *children (*TChildTuple): The children of the element.
        **attrs (Unpack[TAttrs]): The attributes of the element.
    """

    # Narrowed on purpose, see ``Element``.
    children: tuple[*TChildrenArgs]  # ty: ignore[incompatible-mutable-override]
    attrs: TAttrs  # ty: ignore[incompatible-mutable-override]

    formatter_wrap_in: ClassVar[type[BaseElement] | None] = None

    def __init__(
        self,
        *children: *TChildrenArgs,
        # ``Unpack`` does not accept a type variable, see
        # https://github.com/python/typing/issues/1399. The mypy plugin generates
        # an ``__init__`` with the attributes for each subclass.
        **attrs: Any,
    ) -> None:
        self._init_element(children, attrs)


class Blank(Element[TChildren, NoAttrs]):
    """Element representing no element at all, just children.

    The purpose of this element is to be able to return only children
    when rendering a component.
    """

    def __init__(self, *children: Nested[TChildren | None]) -> None:
        self._init_element(children, {})

    def to_html(self) -> str:
        return RenderedHTML(self._format_children())


WRITERS[Blank.to_html] = write_children
