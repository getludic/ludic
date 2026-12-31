"""Warnings about styles that do something else, turned on by ``check_attributes``.

They find selectors that are for other elements, and declarations and values that
browsers skip without a word. A false alarm is worse than a missing one, so only
properties that always need a unit are checked for one, and unknown properties are not
reported.

The styles of a component are checked when they are collected for a page, and those of
a ``style`` element when it is created. A function that needs the theme is called only
for components, so ``style(lambda theme: ...)`` in a page is not checked.
"""

import re
import sys
from collections.abc import Iterator, Mapping
from numbers import Number
from string.templatelib import Template
from types import FrameType
from typing import Any, Final

from .base import BaseElement
from .checks import AccessibilityWarning, CodeWarning, StyleWarning, _get_caller
from .contexts import format_css_name
from .format import to_css_property
from .page_checks import Place, _find_place, warn_at
from .styles.collect import CachedStyles, CollectedStyles
from .styles.selectors import split_selectors
from .styles.themes import Theme
from .styles.types import CSSProperties
from .styles.utils import get_contrast, is_dark
from .styles.values import is_chosen

# Elements in the parent seldom have a state or a content of their own to be styled.
_OF_THE_PARENT: Final = frozenset(
    ":hover :focus :focus-visible :active :disabled ::before ::after :before :after"
    "".split()
)
# Only properties for which a number other than zero is never valid.
_SIDE: Final = "top|right|bottom|left|(?:block|inline)(?:-(?:start|end))?"
_NEEDS_UNIT: Final = re.compile(
    rf"""
    (?:min-|max-)?(?:width|height|block-size|inline-size)
    | (?:margin|padding|inset)(?:-(?:{_SIDE}))?
    | top | right | bottom | left
    | (?:row-|column-)?gap
    | border-(?:(?:top|bottom|start|end)-(?:left|right|start|end)-)?radius
    | border(?:-(?:{_SIDE}))?-width
    | font-size | letter-spacing | flex-basis
    """,
    re.VERBOSE,
)
_NUMBER: Final = re.compile(r"\s*[+-]?(?:\d+\.?\d*|\.\d+)\s*")
_CAMEL_CASE: Final = re.compile(r"[A-Za-z]*[a-z][A-Z][A-Za-z]*")
_SELECTOR: Final = re.compile(r"[.#:&>+~\[\s]")
# At-rules that have rules inside, and declarations only if they are in a selector.
CONDITIONS: Final = ("@media", "@supports", "@container", "@layer")
_DECLARATION: Final = re.compile(r"\s*[a-z-]+\s*:\s*\S")
_IS_CHECKED: Final = "_is_checked"


def _ignore_errors(messages: Iterator[str]) -> Iterator[str]:
    """Stop at a value without a text, which can be in a place that is not rendered."""
    try:
        yield from messages
    except Exception:  # noqa: S110
        pass


def _get_names(key: Any) -> list[str]:
    """Get the selectors of a rule as they are in the CSS, also of t-strings."""
    keys = (key,) if isinstance(key, str | Template) else key
    return [str(format_css_name(name)) for name in keys]


def _find_mistakes(
    styles: Mapping[Any, Any],
    parent: str = "",
    class_name: str = "name",
    needs_selector: bool = True,
) -> Iterator[str]:
    if needs_selector:
        yield from _check_top_level(styles, class_name)
    for key, value in styles.items():
        if not isinstance(value, Mapping):
            if not needs_selector:
                yield from _check_declaration(key, value)
            continue
        names = _get_names(key)
        selectors = [name for name in names if not name.startswith("@")]
        if parent:
            for name in selectors:
                yield from _check_selector(name, parent)
        if at_rules := tuple(name for name in names if name.startswith("@")):
            is_missing = needs_selector and at_rules[0].startswith(CONDITIONS)
            yield from _find_mistakes(value, parent, class_name, is_missing)
        if selectors:
            yield from _find_mistakes(value, ", ".join(selectors), class_name, False)


def _check_top_level(styles: Mapping[Any, Any], class_name: str) -> Iterator[str]:
    """Check declarations where only rules belong, with one message for all of them."""
    loose: dict[str, Any] = {}
    for key, value in styles.items():
        if isinstance(value, Mapping) or value is None:
            continue
        if not isinstance(key, str) or key.startswith("@"):
            continue
        if message := get_text_message(key, value):
            yield message
        else:
            loose[key] = value
    if loose:
        key, value = next(iter(loose.items()))
        has, it = ("has", "it has") if len(loose) == 1 else ("have", "they have")
        more = ", ..." if len(loose) > 1 else ""
        text = "..." if isinstance(value, Template) else f"{value!r:.80}"
        yield (
            f"{' and '.join(map(repr, loose))} {has} no selector, so {it} no effect. "
            f"Write {{'.{class_name}': {{{key!r}: {text}{more}}}}}."
        )


def _check_selector(selector: str, parent: str) -> Iterator[str]:
    for name in split_selectors(selector):
        if name in _OF_THE_PARENT:
            yield (
                f"{name!r} inside of {parent!r} is for the elements in it, "
                f"as in '{parent} {name}'. Write '&{name}' for {parent!r} itself."
            )


def _check_declaration(
    key: Any, value: Any, is_attribute: bool = False
) -> Iterator[str]:
    if not isinstance(key, str) or key.startswith(("--", "@")) or value is None:
        return
    name = to_css_property(key.strip())
    if message := _get_value_message(key, name, value, is_attribute):
        yield message
    elif _CAMEL_CASE.fullmatch(name):
        right = re.sub("[A-Z]", lambda match: f"-{match[0].lower()}", name)
        yield f"{key!r} is not a property of CSS, browsers skip it. Write {right!r}."


def get_text_message(key: str, value: Any) -> str | None:
    """Get the message about a selector with a text instead of its declarations."""
    name = to_css_property(key.strip())
    if name.startswith("--") or name in CSSProperties.__annotations__:
        return None
    if isinstance(value, str):
        if _SELECTOR.search(name) or _DECLARATION.match(value):
            return (
                f"{key!r} got the text {value!r:.80}, so browsers skip it. "
                "Write a dictionary, such as {'color': 'red'}."
            )
    return None


def _get_value_message(
    key: str, name: str, value: Any, is_attribute: bool
) -> str | None:
    if isinstance(value, bool | Template):
        return None
    if message := get_text_message(key, value):
        return message
    if isinstance(value, list | tuple):
        text = ", ".join(map(str, value))
        kind = type(value).__name__
        return f"{key}={value!r:.80} is a {kind}, so it has no effect. Write {text!r}."
    if _NEEDS_UNIT.fullmatch(name) and _NUMBER.fullmatch(str(value)):
        if float(str(value)):
            text = str(value).strip()
            return (
                f"{key}={value!r} has no unit, so browsers skip it. Write '{text}px'."
            )
    # The attribute is made from the text of any object.
    if not is_attribute and not isinstance(value, str | int | float):
        what = "a number" if isinstance(value, Number) else "text"
        return f"{key}={value!r} is left out. Write it as {what}."
    return None


def check_text(theme: Theme) -> None:
    """Warn about a text of the page that nobody can read, if the application chose it.

    The other ones follow the background.
    """
    background, text = theme.colors.background, theme.colors.dark
    try:
        contrast = get_contrast(text, background)
    except ValueError:  # Not a hex code
        return
    if contrast >= 3 or not is_chosen("dark", text):
        return
    cls = type(theme)
    kind = "a light" if is_dark(background) else "a dark"
    message = (
        f"{cls.__name__}(name={theme.name!r}) has the text {str(text)!r} on the "
        f"background {str(background)!r}, with a contrast of {contrast:.1f}. People "
        f"need at least 4.5. Leave the text out of Colors(...), or write {kind} one."
    )
    warn_at(_get_place(cls), message, AccessibilityWarning)


def _get_place(owner: Any) -> Place:
    module = sys.modules.get(owner.__module__)
    return Place(
        file=getattr(module, "__file__", None) or f"<{owner.__module__}>",
        line=getattr(owner, "__firstlineno__", 1),
        module=owner.__module__,
        cls=owner,
    )


def check_component(cls: type, styles: Mapping[Any, Any]) -> None:
    """Warn about the styles of a component or a theme at the line of its class.

    A ``style`` element with a dictionary was checked at its own line already.
    """
    if getattr(styles, "__dict__", {}).get(_IS_CHECKED):
        return
    owner: Any = cls
    if issubclass(cls, BaseElement):
        owner = next((base for base in cls.__mro__ if "styles" in vars(base)), cls)
    place = _get_place(owner)
    classes = getattr(owner, "classes", ())
    names = classes if isinstance(classes, str) else " ".join(classes)
    class_name = next(iter(names.split()), "name")
    for message in _ignore_errors(_find_mistakes(styles, class_name=class_name)):
        warn_at(place, f"{owner.__name__}.styles: {message}", StyleWarning)

    from .code_checks import find_style_mistakes

    for message in find_style_mistakes(styles):
        warn_at(place, f"{owner.__name__}.styles: {message}", CodeWarning)


def check_style(element: BaseElement, frame: FrameType | None) -> None:
    """Warn about the styles in a ``style`` element.

    Those collected from components were checked with the name of the component.
    """
    styles = element.children[0] if element.children else None
    if not isinstance(styles, Mapping):
        return
    if isinstance(styles, CollectedStyles | CachedStyles):
        return
    if place := _find_place(element, _get_caller(element, frame)):
        vars(element)[_IS_CHECKED] = True
        for message in _ignore_errors(_find_mistakes(styles)):
            warn_at(place, f"style: {message}", StyleWarning)


def _find_mistakes_in_attribute(styles: Mapping[Any, Any]) -> Iterator[str]:
    for key, value in styles.items():
        if isinstance(value, Mapping):
            yield (
                f"{key!r} got a dictionary, but an attribute cannot have rules. "
                "Write them in the styles of a component or in a style element."
            )
        else:
            yield from _check_declaration(key, value, is_attribute=True)


def check_attribute(
    element: BaseElement, styles: Mapping[Any, Any], frame: FrameType | None
) -> None:
    """Warn about the styles in the attribute ``style`` of an element."""
    messages = [*_ignore_errors(_find_mistakes_in_attribute(styles))]
    if messages and (place := _find_place(element, _get_caller(element, frame))):
        for message in messages:
            warn_at(place, f"style: {message}", StyleWarning)
