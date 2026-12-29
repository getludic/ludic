"""Warnings about styles that do something else, turned on by ``check_attributes``.

The styles of a component are checked when they are collected for a page, and those of
a ``style`` element when it is created. A function that needs the theme is called only
for components, so ``style(lambda theme: ...)`` in a page is not checked.
"""

import sys
from collections.abc import Iterator, Mapping
from types import FrameType
from typing import Any, Final

from .base import BaseElement
from .checks import LudicWarning, _get_caller
from .page_checks import Place, _find_place, warn_at
from .styles.selectors import split_selectors

# Elements in the parent seldom have a state or a content of their own to be styled.
_OF_THE_PARENT: Final = frozenset(
    ":hover :focus :focus-visible :active :disabled ::before ::after :before :after"
    "".split()
)


class StyleWarning(LudicWarning):
    """Styles do something else than expected, or browsers skip a part of them."""


def _find_mistakes(styles: Mapping[Any, Any], parent: str = "") -> Iterator[str]:
    for key, value in styles.items():
        if not isinstance(value, Mapping):
            continue
        names = [key] if isinstance(key, str) else [*key]
        selectors = [name for name in names if not name.startswith("@")]
        if parent:
            for name in selectors:
                yield from _check_selector(name, parent)
        if len(selectors) < len(names):
            yield from _find_mistakes(value, parent)
        if selectors:
            yield from _find_mistakes(value, ", ".join(selectors))


def _check_selector(selector: str, parent: str) -> Iterator[str]:
    for name in split_selectors(selector):
        if name in _OF_THE_PARENT:
            yield (
                f"{name!r} inside of {parent!r} is for the elements in it, "
                f"as in '{parent} {name}'. Write '&{name}' for {parent!r} itself."
            )


def check_component(cls: type[BaseElement], styles: Mapping[Any, Any]) -> None:
    """Warn about the styles of a component at the line of its class."""
    owner: Any = next((base for base in cls.__mro__ if "styles" in vars(base)), cls)
    module = sys.modules.get(owner.__module__)
    place = Place(
        file=getattr(module, "__file__", None) or f"<{owner.__module__}>",
        line=getattr(owner, "__firstlineno__", 1),
        module=owner.__module__,
        cls=owner,
    )
    for message in _find_mistakes(styles):
        warn_at(place, f"{owner.__name__}.styles: {message}", StyleWarning)


def check_style(element: BaseElement, frame: FrameType | None) -> None:
    """Warn about the styles in a ``style`` element."""
    styles = element.children[0] if element.children else None
    if not isinstance(styles, Mapping):
        return
    if messages := [*_find_mistakes(styles)]:
        if place := _find_place(element, _get_caller(element, frame)):
            for message in messages:
                warn_at(place, f"style: {message}", StyleWarning)
