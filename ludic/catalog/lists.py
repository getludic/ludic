from collections.abc import Iterable
from copy import copy
from typing import Any, Literal, Never, Unpack, cast, override

from ludic.attrs import AttrText, GlobalAttrs, OlAttrs, _GlobalAttrs, _OlAttrs
from ludic.base import BaseElement
from ludic.components import Component, _get_list
from ludic.html import div, li, ol, style, ul
from ludic.types import AnyChildren, Nested
from ludic.utils import get_tag

from . import shared
from .badges import Badge
from .layouts import Frame

_ROW = ("note", "side")
_PICTURES = ("img", "picture", "svg", "video")
# The letters of a state, from "Sold out" to "25 minutes by bicycle", which has two
# lines in a half of a phone. Most prices are shorter and need no rule, and a longer
# text such as "Out, back by 14 December" is better in one line below the name
_STATE = range(8, 23)
_TEXT = ".entry-state > .entry-side:not(:has(> .badge))"


class _ItemAttrs[T: AttrText, N: Literal[None]](_GlobalAttrs[T, N], total=False):
    note: AnyChildren | N
    side: AnyChildren | N


class ItemAttrs(_ItemAttrs[str, Never], total=False):
    pass


class Item(Component[AnyChildren, ItemAttrs]):
    """An item of a list, or a row with a name, a note below it and something aside.

    Example usage:

        Item("Item 1")
        Item("Dark rye", note="Stays fresh for a week", side="€5.40")
        Item(person.name, note=Badge("Beginner"), side=Button("Check in"))
        Item(img(src="/bowl.jpg", alt=""), "Blue bowl", side="€48")

    ``note`` and ``side`` are one component or a text. With one of them, the item has no
    bullet and there is a line between it and the item before. A picture before the name
    is at the left of all of it. Numbers in ``side`` are below each other.
    """

    styles = style.use(
        lambda theme: {
            "ul:has(> .entry)": {
                "list-style": "none",
                "padding-inline-start": "0",
            },
            # As wide as what is around it, and not only as a text
            (
                ":is(ul, ol):has(> .entry > * > .entry-side, "
                "> .entry > .entry-picture > * > .entry-side)"
            ): {
                "max-inline-size": "none",
            },
            ".entry:not(:first-child)": {
                "margin-block-start": theme.sizes.xs,
                "border-block-start": shared.get_line(theme),
                "padding-block-start": theme.sizes.xs,
            },
            ".entry-picture": {
                "display": "flex",
                "align-items": "center",
                "gap": theme.sizes.m,
            },
            ".entry-picture > .entry-row": {"flex": 1, "min-inline-size": "0"},
            # The same width in all rows and on a phone, unless it has one of its own
            ".entry-picture > :first-child": {
                "flex-shrink": 0,
                "max-inline-size": "30%",
            },
            ".entry-picture > :first-child:not([width], .icon)": {"inline-size": "5em"},
            # Not the item, because browsers do not count one that is flexible
            ".entry-row": {
                "display": "flex",
                "flex-wrap": "wrap",
                "align-items": "baseline",
                "gap": f"{theme.sizes.xxs} {theme.sizes.m}",
            },
            ".entry-row:has(> .entry-side :is(button, .btn))": {
                "align-items": "center",
            },
            # On a phone, a side wider than about a third is below the name. So every
            # row decides by its side alone, and not by the length of its name
            ".entry-row > :first-child": {
                "flex": "1 1 min(55%, 16rem)",
                "min-inline-size": "0",
            },
            ".entry-name": {
                "font-weight": "bold",
            },
            # A text, and not a component such as Stack
            ".entry-note:not(:has(> div))": {
                "font-size": "0.9em",
                "max-inline-size": theme.measure,
            },
            # The edge of a badge or a button would touch the name, a text does not
            (
                ".entry-note:has(> [class], > :not(a, b, br, code, em, i, p, small, "
                "span, strong, time))"
            ): {
                "margin-block-start": theme.sizes.xxxxs,
            },
            ".entry-side": {
                "flex-shrink": 0,
                "max-inline-size": "max(50%, min(100%, 20rem))",
                "font-variant-numeric": "tabular-nums",
                "text-align": "end",
            },
            # A state stays at the side, so that a list looks the same in all rows. Only
            # where the name would not have the place for a word, it is below
            ".entry-state > :first-child": {"flex-basis": "7rem"},
            # A badge has one line, and a text can have two in a half of the row
            _TEXT: {
                "min-inline-size": "min-content",
                "max-inline-size": f"calc(50% - {theme.sizes.m})",
                "text-wrap": "balance",
            },
            shared.LARGE_TEXTS: {
                ".entry-row > :first-child": {"flex-basis": "100%"},
                _TEXT: {"max-inline-size": "100%"},
            },
        }
    )

    def __init__(
        self,
        *children: Nested[AnyChildren | None],
        **attrs: Unpack[_ItemAttrs[AttrText, None]],
    ) -> None:
        self._init_element(children, attrs)

    @override
    def render(self) -> li:
        attrs: Any = dict(self.attrs)
        note, side = (
            None if value in (None, "") else div(value, class_=f"entry-{name}")
            for name in _ROW
            for value in [attrs.pop(name, None)]
        )
        classes = _get_list(attrs.get("classes"))
        if "entry" not in classes:
            if note is side is None:
                return li(*self.children, **attrs)
            attrs["classes"] = [*classes, "entry"]
        has_picture = len(self.children) > 1 and _is_picture(self.children[0])
        name = div(*self.children[has_picture:], class_="entry-name")
        state = "entry-row entry-state" if side and _is_state(side) else "entry-row"
        row = div(div(name, note), side, class_=state)
        if has_picture:
            row = div(self.children[0], row, class_="entry-picture")
        return li(row, **attrs)


def _is_picture(child: Any) -> bool:
    """Check if the child is a picture, which can be in a link."""
    while get_tag(type(child)) == "a" and len(child.children) == 1:
        child = child.children[0]
    return isinstance(child, Frame) or get_tag(type(child)) in _PICTURES


def _is_state(side: div) -> bool:
    """Check if there are only two or three words at the side, or a badge with them."""
    badge = side.children[0]
    parts = badge.children if isinstance(badge, Badge) else side.children
    is_text = not any(isinstance(x, BaseElement) for x in parts)
    return is_text and len(side.text) in _STATE


def _get_items(children: Iterable[Any]) -> list[Item | li]:
    """Get the items of a list. If one of them is a row, all of them look like one."""
    items = [
        x if isinstance(x, Item | li) else Item(x) for x in children if x is not None
    ]
    if any(x.attrs.get(name) not in (None, "") for x in items for name in _ROW):
        for index, item in enumerate(items):
            items[index] = item = copy(item)  # It can be in another list too
            classes = [*_get_list(item.attrs.get("classes")), "entry"]
            item.attrs = cast(Any, {**item.attrs, "classes": classes})
    return items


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
        return ul(*_get_items(self.children), **self.attrs_for(ul))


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
        return ol(*_get_items(self.children), **self.attrs_for(ol))
