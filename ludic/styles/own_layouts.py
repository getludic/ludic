"""The elements that the styles of an application lay out with flex or grid.

Plain elements have a space between them, see ``ludic.catalog.shared``. In a container
with ``display: flex`` or ``grid`` it would be on top of the ``gap``, and CSS cannot ask
for the display of the parent. So the selectors with it are found in the styles of the
application, and the space is taken away from the children of these elements.

In the same way, tables with ``table-layout: fixed`` are found, which fit into their
place also on a phone, where other wide tables scroll.
"""

import re
from collections.abc import Iterable, Iterator, Mapping
from functools import lru_cache
from string.templatelib import Template
from typing import Any, Final, cast

from ludic.contexts import ascii_except, format_css_name

from .selectors import nest_selector, split_selectors, strip_selector
from .types import GlobalStyles

type AtRules = tuple[str, ...]
type Layouts = Mapping[AtRules, Iterable[str]]
"""The selectors by the at-rules around them, such as ``@media``."""

# Those written in the element itself: ``style={"display": "flex"}`` or in a text, and
# classes such as ``flex`` and ``md:grid`` of Tailwind. A style with ``flex: 1`` is not
# here, because that is a child of such a container. ``Cluster`` of the catalog often
# has plain buttons inside.
_IN_ELEMENTS: Final = (
    ".cluster",
    "[class*=flex]",
    "[class*=grid]",
    '[style*="display: flex"]',
    '[style*="display:flex"]',
    '[style*="display: grid"]',
    '[style*="display:grid"]',
    "[style*=inline-flex]",
    "[style*=inline-grid]",
)

FIXED_TABLES: Final = (
    ".table-fixed",
    '[style*="table-layout: fixed"]',
    '[style*="table-layout:fixed"]',
)
"""The tables that fit into their place because of their own attributes."""

NARROW: Final = "@media screen and (max-width: 48em)"
"""The at-rule for what is different on phones."""

# They have no elements, or they are for a state that does not last
_WITHOUT_ELEMENTS: Final = ("@keyframes", "@-", "@font-", "@page", "@property")

_NOT_A_RULE: Final[tuple[str, AtRules]] = ("", ("@-",))
_MAX_AT_RULES: Final = 20
_MAX_CACHED: Final = 100_000  # Characters, enough for the whole CSS of Tailwind

_DISPLAY: Final = re.compile(r"display\s*:[^;]*\b(?:flex|grid)\b", re.IGNORECASE)
_FIXED: Final = re.compile(r"table-layout\s*:\s*fixed\b", re.IGNORECASE)
_PSEUDO_ELEMENT: Final = re.compile(r"::|:(?:before|after|first-l)", re.IGNORECASE)
# Where the signs of CSS have no meaning. An escape can end with a space.
_TEXT: Final = rf"""
    \\(?:[0-9a-f]{{1,6}}[ \t\r\n\f]?|.) | "(?:[^"\\]|\\.)*" | '(?:[^'\\]|\\.)*'
    | (?<![^{ascii_except("-")}])url\((?:[^"'()\\]|\\.)*\)
"""
_FLAGS: Final = re.VERBOSE | re.DOTALL | re.IGNORECASE
_SPACE: Final = re.compile(
    rf"(?P<text>{_TEXT}) | (?:[ \t\r\n\f]|/\*.*?(?:\*/|\Z))+", _FLAGS
)
_TOKEN: Final = re.compile(rf"{_TEXT} | [(){{}};]", _FLAGS)
_CUSTOM_PROPERTY: Final = re.compile(r"--[^:]*:")


def _get_selector(selectors: Iterable[str]) -> str:
    return f":where({', '.join(selectors)}) > *"


OWN_LAYOUTS: Final = _get_selector(_IN_ELEMENTS)
"""The selector of the rule without space, to which the selectors found are added."""

_NO_SPACE: Final[Any] = {"margin": "0"}


def find_layouts(css: str) -> Layouts:
    """Find the selectors of the rules with ``display: flex`` or ``grid``."""
    lower = css.lower()
    if "display" not in lower or ("flex" not in lower and "grid" not in lower):
        return {}
    return _find(css, _DISPLAY)


def find_fixed_tables(css: str) -> Layouts:
    """Find the selectors of the rules with ``table-layout: fixed``."""
    return _find(css, _FIXED) if "table-layout" in css.lower() else {}


def _find(css: str, declaration: re.Pattern[str]) -> Layouts:
    find = _find_layouts if len(css) <= _MAX_CACHED else _find_layouts.__wrapped__
    return find(css, declaration)


@lru_cache(maxsize=16)  # An application has only a few styles in its pages
def _find_layouts(css: str, declaration: re.Pattern[str]) -> Layouts:
    """Find the selectors of the rules with the declaration."""
    css = _SPACE.sub(lambda match: match["text"] or " ", css)
    found: dict[AtRules, dict[str, None]] = {}
    # A value from a visitor can be in the text. A few nested lists would give millions
    # of selectors, so the reading ends when they are much longer than the text.
    room = 10_000 + 10 * len(css)

    # Whether the at-rules have elements. They can be long and have many declarations.
    has_elements = lru_cache(maxsize=None)(_has_elements)

    # The selector and the at-rules of the blocks around the current position
    blocks: list[tuple[str, AtRules]] = [("", ())]
    start = depth = 0
    is_custom = False  # The values of custom properties have blocks, which are no rules
    for match in _TOKEN.finditer(css):
        sign = match[0]
        if sign in "()":
            depth = max(depth + (1 if sign == "(" else -1), 0)
        elif sign in "{};" and (depth == 0 or sign != ";"):
            text = strip_selector(css[start : match.start()])
            start, depth = match.end(), 0
            selector, at_rules = blocks[-1]
            if sign == "{":
                copies = 1 + text.count(",") + text.count("&") if selector else 0
                room -= len(selector) * copies + sum(map(len, at_rules))
                if room < 0 or len(at_rules) > _MAX_AT_RULES:
                    break
                if is_custom or _CUSTOM_PROPERTY.match(text):
                    blocks.append(_NOT_A_RULE)
                else:
                    blocks.append(_enter(selector, at_rules, text))
                is_custom = False
                continue
            if (
                selector
                and declaration.match(text)
                and all(map(has_elements, at_rules))
            ):
                found.setdefault(at_rules, {})[selector] = None
            is_custom = False
            if sign == "}" and len(blocks) > 1:
                is_custom = blocks.pop() is _NOT_A_RULE
    return {
        at_rules: items
        for at_rules, selectors in found.items()
        if (items := _split(selectors))
    }


def _split(selectors: Iterable[str]) -> dict[str, None]:
    """Get the single selectors with elements, each of them once.

    One that is not valid would end the rule for all of them.
    """
    items = (item for selector in selectors for item in split_selectors(selector))
    return dict.fromkeys(
        item
        for item in items
        if not _PSEUDO_ELEMENT.search(item) and format_css_name(item) == item
    )


def _enter(selector: str, at_rules: AtRules, name: str) -> tuple[str, AtRules]:
    """Get the selector and the at-rules inside of a block with the given name."""
    if not name.startswith("@"):
        # The parents stay together, otherwise there would be every combination
        if "," in selector:
            selector = f":is({selector})"
        return (nest_selector(selector, name) if selector else name), at_rules
    # The space is not in a layer, so a rule in one could not take it away
    if name.startswith("@layer"):
        return selector, at_rules
    return selector, (*at_rules, name)


def _has_elements(at_rule: str) -> bool:
    is_known = not at_rule.startswith(_WITHOUT_ELEMENTS)
    return is_known and format_css_name(at_rule) == at_rule


def has_layouts(styles: Mapping[Any, Any]) -> bool:
    """Check if a dictionary with styles has ``display: flex`` or ``grid`` in it."""
    for key, value in styles.items():
        if isinstance(value, Mapping):
            if has_layouts(value):
                return True
        elif key == "display" and (
            isinstance(value, Template) or "flex" in str(value) or "grid" in str(value)
        ):
            return True
    return False


def has_fixed_tables(styles: Mapping[Any, Any]) -> bool:
    """Check if a dictionary with styles has ``table-layout: fixed`` in it."""
    for key, value in styles.items():
        if isinstance(value, Mapping):
            if has_fixed_tables(value):
                return True
        elif str(key).replace("_", "-") == "table-layout" and (
            isinstance(value, Template) or "fixed" in str(value)
        ):
            return True
    return False


def let_tables_fit(tables: Iterable[str]) -> GlobalStyles:
    """Get the rules for phones that leave these tables to their own CSS."""
    selector = f":where({', '.join(tables)}):where(table)"
    # Without the caption that makes a table with many columns wide
    rules: Any = {
        # The variables are for a look with its own values
        selector: {
            "display": "table",
            "--_ludic-table": "100%",
            "--_ludic-cell": "0.2rem",
        },
        f"{selector}::before": {"content": "none"},
        # "Wed" fits seven times next to each other
        f"{selector} :where(th, td)": {
            "min-inline-size": "0",
            "padding-inline": "0.2rem",
        },
    }
    return cast(GlobalStyles, rules)


def let_found_tables_fit(tables: Layouts) -> Iterator[tuple[str, Mapping[Any, Any]]]:
    """Get the at-rules with them, which have to be after all others for phones."""
    for at_rules, selectors in tables.items():
        *outer, name = (*at_rules, NARROW)
        rule: Any = let_tables_fit(selectors)
        for inner in (name, *reversed(outer)):
            rule = {inner: rule}
        yield from rule.items()


def take_space_away(layouts: Layouts, *selectors: str) -> GlobalStyles:
    """Get the rules for the children of the elements, one for all without at-rules."""
    rules: dict[Any, Any] = {}
    if without := (*selectors, *layouts.get((), ())):
        rules[_get_selector(without)] = _NO_SPACE
    for at_rules, inside in layouts.items():
        if at_rules:
            rule: dict[Any, Any] = {_get_selector(inside): _NO_SPACE}
            for name in reversed(at_rules):
                rule = {name: rule}
            for name, content in rule.items():
                rules[name] = {**rules.get(name, {}), **content}
    return rules


def take_space_of_elements_away(layouts: Layouts) -> GlobalStyles:
    """Get the rules together with those for layouts in attributes of elements."""
    return take_space_away(layouts, *_IN_ELEMENTS)
