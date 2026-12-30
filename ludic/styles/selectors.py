"""Selectors of nested styles, which work as in SCSS and in CSS."""

import re
from collections.abc import Iterator, Sequence
from itertools import product
from typing import Final

# What can have a comma or ``&`` inside goes first, so it is skipped as a whole.
_TOKEN: Final = re.compile(
    r"""
    \\.
    | "(?:[^"\\]|\\.)*" | '(?:[^'\\]|\\.)*'
    | /\*.*?\*/
    | [][(),&]
    """,
    re.VERBOSE | re.DOTALL,
)
# The space after them is a part of an escape, such as ``\2c`` or an escaped space.
_ESCAPE_AT_END: Final = re.compile(
    r"(?<!\\)(?:\\\\)*\\(?:[0-9a-f]{1,6})?\Z", re.IGNORECASE
)
# Python has more spaces, such as U+00A0, which is a letter in CSS.
_SPACES: Final = " \t\r\n\f"
# With more combinations of the parents in one selector, it has ``:is()`` instead.
_MAX_COMBINATIONS: Final = 100


def strip_selector(selector: str) -> str:
    """Remove the spaces around it, except for one that ends an escape."""
    text = selector.strip(_SPACES)
    if "\\" in text and _ESCAPE_AT_END.search(text):
        return selector.lstrip(_SPACES)[: len(text) + 1]
    return text


def _find(selector: str, token: str) -> Iterator[tuple[int, int]]:
    """Get the positions of a token and in how many parentheses it is."""
    depth = brackets = 0
    for match in _TOKEN.finditer(selector):
        match match[0]:
            case "[":
                brackets += 1
            case "]":
                brackets -= 1
            case "(":
                depth += 1
            case ")":
                depth -= 1
            case text if text == token and brackets <= 0:
                yield match.start(), depth


def split_selectors(selectors: str) -> Sequence[str]:
    """Split a list such as ``h2, :is(a, b)`` at the commas between selectors."""
    if "," not in selectors:
        return (selectors,)
    result: list[str] = []
    start = 0
    for position, depth in _find(selectors, ","):
        if depth <= 0:
            result.append(selectors[start:position])
            start = position + 1
    result.append(selectors[start:])
    return [text for item in result if (text := strip_selector(item))]


def _nest(parents: Sequence[str], selector: str) -> Iterator[str]:
    """Get the selector for every parent, which is ``&`` or goes before it."""
    # In parentheses, all parents have to be there: ``:not(&)`` is none of them.
    everything = parents[0] if len(parents) == 1 else f":is({', '.join(parents)})"
    parts: list[str] = []
    text, start, has_parent = "", 0, False
    for position, depth in _find(selector, "&"):
        has_parent = True
        text += selector[start:position]
        start = position + 1
        if depth > 0:
            text += everything
        else:
            parts.append(text)
            text = ""
    parts.append(text + selector[start:])

    if not has_parent:
        yield from (f"{parent} {selector}" for parent in parents)
        return
    count = len(parts) - 1
    if count > 1 and len(parents) ** count > _MAX_COMBINATIONS:
        parents = (everything,)
    for items in product(parents, repeat=count):
        yield parts[0] + "".join(
            parent + part for parent, part in zip(items, parts[1:], strict=True)
        )


def nest_selector(parent: str, selector: str) -> str:
    """Get the selector of a rule nested in the rule of the parent.

    Both can be lists, and then the result is the list of all combinations.
    """
    # Most selectors have none of them, and looking for a character is much faster.
    if "&" not in selector and "," not in selector and "," not in parent:
        return f"{parent} {selector}"
    parents = split_selectors(parent)
    return ", ".join(
        text for item in split_selectors(selector) for text in _nest(parents, item)
    )
