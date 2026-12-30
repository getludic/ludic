"""Warnings about children of elements, turned on by ``check_attributes``.

They find children that are in the page as something else than expected, for example as
the word ``False`` or as the source of an element.

A false alarm is worse than a missing one, so everything unclear stays silent. Only HTML
elements are checked: components pass their children on to them. A class with its own
``to_html`` can do anything with its children, so it is not checked.
"""

import threading
from collections import deque
from collections.abc import Iterable, Mapping, Set
from types import (
    BuiltinFunctionType,
    CoroutineType,
    FrameType,
    FunctionType,
    MethodType,
)
from typing import Any, Final

from .base import WRITERS, BaseElement
from .checks import ChildWarning, _get_caller
from .format import ENDLESS, RenderedHTML
from .page_checks import _find_place, warn_at
from .utils import NOT_IN_P, get_tag, has_only_repr

_to_str: Final = BaseElement.__str__
_CALLABLE: Final = (FunctionType, MethodType, BuiltinFunctionType, type)
# These show the source of something, so any text can be right.
_SOURCES: Final = frozenset(
    "code kbd option pre samp script style template textarea title".split()
)
# A text alone makes no sense here. It can be right in others, as in td(user.active).
_CONTAINERS: Final = frozenset(
    "article aside audio body colgroup div dl fieldset footer form head header html "
    "main nav ol picture section select table tbody tfoot thead tr ul video".split()
)


class _Recent(threading.local):
    """The HTML of elements that this thread has converted to a string."""

    def __init__(self) -> None:
        self.html: deque[str] = deque(maxlen=64)


_recent: Final = _Recent()


def _to_str_remembered(self: BaseElement) -> str:
    text = _to_str(self)
    if text.startswith("<"):
        _recent.html.append(text)
    return text


def remember_html(enabled: bool) -> None:
    method = _to_str_remembered if enabled else _to_str
    BaseElement.__str__ = method  # type: ignore[method-assign]
    _recent.html.clear()


def _get_text_message(name: str, text: str) -> str | None:
    """Get the message about a string, which is always escaped."""
    if name == "script" and any(char in text for char in "<>&"):
        return (
            "The characters <, > and & are escaped, which breaks the script. "
            "Wrap code that you wrote in JavaScript(...)."
        )
    if name in _SOURCES:
        return None
    if "Template(strings=(" in text:
        return "A t-string was converted to a string. Pass it as it is."
    if "<" in text and any(html in text for html in _recent.html):
        return (
            "An element was converted to a string, so its tags are in the page as a "
            "text. Pass it as a child or write a t-string instead of an f-string."
        )
    return None


def _get_message(name: str, child: Any) -> str | None:
    """Get the message about a child or None if it can be right."""
    cls = type(child)
    if cls is str:
        return _get_text_message(name, child)
    if name == "script" and isinstance(child, Mapping):
        return 'A dictionary is in the script as its repr(). Write t"{data}" as JSON.'
    if name in _SOURCES:
        return None
    if isinstance(child, RenderedHTML):
        return (
            "An element was converted to a string, so its tags are in the page as a "
            "text. Pass it as a child."
        )
    if child is False and name in _CONTAINERS:
        return "The child False is in the page as a word. Write '' for nothing."
    if isinstance(child, _CALLABLE):
        return f"{child.__name__} is not called. Write {child.__name__}(...)."
    if cls is CoroutineType:
        return f"{child.__name__}(...) is not awaited."
    if has_only_repr(child):
        advice = _get_advice(child)
        return f"{cls.__name__} as a child is in the page as its repr(). {advice}"
    return None


def _get_paragraph_message(child: Any) -> str | None:
    cls = type(child)
    if (tag := get_tag(cls)) not in NOT_IN_P:
        return None
    what = f"A {tag}" if cls.__name__ == tag else f"{cls.__name__} is a {tag}, which"
    return (
        f"{what} cannot be in a p. Browsers end the p before it, so what follows is "
        "outside. Write div(...) instead of the p, or put it after the p."
    )


def _get_advice(child: Any) -> str:
    """Get what to write instead of a child that has no text of its own."""
    if isinstance(child, bytes):
        return "Write .decode() to get its text."
    if isinstance(child, Mapping):
        return (
            "Attributes are keyword arguments: id='x' or **attrs. To show the data, "
            "write Pairs({...}) or Table([{...}])."
        )
    if isinstance(child, ENDLESS):
        return "It can be endless, so take a part of it with itertools.islice(...)."
    if isinstance(child, Set):
        return "It has no order, write sorted(...) to render its items."
    if isinstance(child, Iterable):
        return "Unpack it with * to render its items."
    return "Pass one of its attributes, or define __str__ in its class."


def check_children(element: BaseElement, frame: FrameType | None) -> None:
    """Warn about children that are in the page as something else than expected."""
    if type(element).to_html not in WRITERS:
        return
    name = element.html_name or ""
    if element.void_element:
        messages = {"It cannot have children, so they are not in the page."}
    else:
        messages = {
            message
            for child in element.children
            if (message := _get_message(name, child))
            or (name == "p" and (message := _get_paragraph_message(child)))
        }
    if not messages or not (place := _find_place(element, _get_caller(element, frame))):
        return
    for message in sorted(messages):
        warn_at(place, f"{type(element).__name__}: {message}", ChildWarning)
