"""Selectors of nested styles, which work as in SCSS and in CSS."""

import re
from collections.abc import Iterator, Sequence
from functools import lru_cache
from itertools import product
from typing import Any, Final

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

type Specificity = tuple[int, ...]
"""The number of ids, of classes and what is like them, and of names of elements."""

ONE_CLASS: Final[Specificity] = (0, 1, 0)
_KINDS: Final = ("id", "cls", "element")
_PART: Final = re.compile(
    r"""
    (?P<pseudo>::|:(?:before|after|first-line|first-letter)\b)
    | :(?P<function>is|not|has|where)\(
    | (?P<id>\#(?:\\.|[\w-])+)
    | (?P<cls>\.(?:\\.|[\w-])+ | :[\w-]+(?:\([^()]*\))?
        | \[(?:"[^"]*"|'[^']*'|[^]"'])*\])
    | (?P<element>(?:\\.|[\w-])+)
    | [(),]
    """,
    re.VERBOSE | re.IGNORECASE,
)
_NAME: Final = r"(?:\\[0-9a-f]{1,6}[ \t\r\n\f]?|\\.|[\w-]|[^\x00-\x7f])+"
# What ``HtmlPage`` sets without ``:where()``, so a look needs the name to change it
_OF_PAGE: Final = re.compile(r"(a|body|code|d[dt]|h[1-6]|html|pre)(?![\w-])")
_SIMPLE: Final = re.compile(
    rf"""
    (?P<combinator>[ \t\r\n\f]*[>+~][ \t\r\n\f]*|[ \t\r\n\f]+)
    | (?P<cls>\.{_NAME})
    | (?P<other>\[(?:"[^"]*"|'[^']*'|[^]"'])*\] | \* | [:\#]?{_NAME}(?P<open>\()?)
    """,
    re.VERBOSE | re.IGNORECASE,
)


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


def _get_specificity(selector: str) -> tuple[Specificity, int]:
    """Get the specificity without pseudo-elements, and where the first of them is."""
    # The names of the functions around, and the selectors in their lists
    lists: list[list[Any]] = [["", [0, 0, 0]]]
    for part in _PART.finditer(selector):
        kind, sign = part.lastgroup, part[0]
        if kind == "pseudo" and len(lists) == 1:
            return tuple(lists[0][-1]), part.start()
        if sign.endswith("(") and kind in (None, "function"):
            lists.append([(part["function"] or "").lower(), [0, 0, 0]])
        elif sign == ",":
            lists[-1].append([0, 0, 0])
        elif sign == ")" and len(lists) > 1:
            name, *items = lists.pop()
            if name != "where":
                current = lists[-1][-1]
                current[:] = map(sum, zip(current, max(items), strict=True))
        elif kind in _KINDS:
            lists[-1][-1][_KINDS.index(kind)] += 1
    return tuple(lists[0][-1]), len(selector)


def weaken_selector(selectors: str) -> tuple[Specificity, str]:
    """Get the specificity and the selector that is as strong as one class at most."""
    # A theme can have values of users, so a long text must not stay in the memory
    weaken = _weaken if len(selectors) < 2000 else _weaken.__wrapped__
    return weaken(selectors)


@lru_cache(maxsize=2048)
def _weaken(selectors: str) -> tuple[Specificity, str]:
    items = split_selectors(selectors)
    weights = [_get_specificity(item)[0] for item in items]
    return max(weights), ", ".join(
        item if weight <= ONE_CLASS else _get_selector_of_class(item)
        for item, weight in zip(items, weights, strict=True)
    )


def get_selector_of_class(selectors: str) -> str:
    """Get a selector for the same elements that is as strong as one class.

    The first class stays and the rest is in ``:where()``, so ``.btn.primary:hover`` is
    ``.btn:where(.primary:hover)``. Every part has its own ``:where()`` without a list,
    because browsers look for the rules of an element by the last part. Otherwise they
    try such a rule on every element, and a change of a long table takes much longer.
    """
    return ", ".join(map(_get_selector_of_class, split_selectors(selectors)))


def get_selector_of_look(selector: str) -> str:
    """Get the selector for a rule of a look, which loses to ``td {...}`` in a file.

    Without a class it has no specificity, as the plain elements in the catalog, or the
    one of a name such as ``h2`` that has it there. The values in ``:root`` keep it.
    ``:is(.btn, button)`` is divided, so that only the plain button is weak.
    """
    if selector == ":root":
        return selector
    if _needs_class(selector):
        return _get_selector_of_class(selector)
    for text, items in _get_lists(selector):
        if strong := [x for x in items if _needs_class(x)]:
            result = []
            for group in strong, [x for x in items if x not in strong]:
                is_first = len(group) == 1 and selector.startswith(text)
                new = group[0] if is_first else f":is({', '.join(group)})"
                result.append(get_selector_of_look(selector.replace(text, new, 1)))
            return ", ".join(result)
    return _get_selector_of_class(selector, is_weak=True)


def _get_lists(selector: str) -> Iterator[tuple[str, Sequence[str]]]:
    """Get every ``:is()`` and ``:where()`` with the selectors in it."""
    for _, text in _split_parts(selector[: _get_specificity(selector)[1]]):
        if text.startswith((":is(", ":where(")):
            yield text, split_selectors(text.partition("(")[2][:-1])


def _needs_class(selector: str) -> bool:
    """Check if no element fits without a class, on itself or on one before it."""
    parts = _split_parts(selector[: _get_specificity(selector)[1]])
    return any(kind == "cls" for kind, _ in parts) or any(
        all(map(_needs_class, items)) for _, items in _get_lists(selector)
    )


def _split_parts(selector: str) -> Iterator[tuple[str, str]]:
    """Get the kinds and texts of the parts, such as ``.btn``, ``:hover`` and ``>``."""
    position = 0
    while position < len(selector):
        if not (part := _SIMPLE.match(selector, position)):
            raise ValueError(selector)
        depth, end = 0, part.end()
        for token in _TOKEN.finditer(selector, end - 1) if part["open"] else ():
            depth += {"(": 1, ")": -1}.get(token[0], 0)
            if not depth:
                end = token.end()
                break
        kind = next(name for name in ("combinator", "cls", "other") if part[name])
        yield kind, selector[position:end]
        position = end


def _is_one_class(part: str) -> bool:
    return part.startswith(":is(") and _get_specificity(part)[0] == ONE_CLASS


def _get_selector_of_class(selector: str, is_weak: bool = False) -> str:
    end = _get_specificity(selector)[1]
    selector, pseudo_element = selector[:end], selector[end:]
    try:
        parts = [*_split_parts(selector), ("combinator", "")]
    except ValueError:  # Such as a comment
        return f":where({selector}):not(._){pseudo_element}"

    result = rest = ""
    has_class = False
    for index, (kind, text) in enumerate(parts):
        if not has_class and (kind == "cls" or not is_weak and _is_one_class(text)):
            has_class = True
            result += text
        elif kind == "combinator":
            if is_weak and index == len(parts) - 1 and (name := _OF_PAGE.match(rest)):
                result, rest = result + name[0], rest[name.end() :]
            if _get_specificity(rest)[0] != (0, 0, 0):
                is_list = rest == parts[index - 1][1] and rest.startswith(":is(")
                rest = f":where{rest[3:]}" if is_list else f":where({rest})"
            result += rest + text
            rest = ""
        elif text != "*" or parts[index + 1][0] == "combinator":
            rest += text
    # No element has the class ``_``, so it matches always
    return result + ("" if has_class or is_weak else ":not(._)") + pseudo_element
