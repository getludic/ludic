"""Warnings about values in JavaScript, CSS and addresses, by ``check_attributes``.

Ludic writes a value there so that it stays a value, see :mod:`ludic.contexts`. That
changes code which was put together from texts on purpose, and browsers say nothing or
only show an error in the console. The warnings say what to write instead.

The same functions that write the page find out what they change, so nothing is checked
twice and nothing of it runs in production.
"""

from collections.abc import Callable, Iterator, Mapping
from string.templatelib import Template
from types import FrameType
from typing import Any

from . import html
from .base import BaseElement
from .checks import CodeWarning, _get_caller, _get_html_name
from .contexts import (
    URL_ATTRS,
    format_css,
    format_css_name,
    format_css_value,
    format_url,
    get_language,
    is_escaped,
    is_javascript,
    read_template,
)
from .format import RenderedHTML, format_attr_value, format_code, to_css_property
from .page_checks import _find_place, warn_at
from .style_checks import CONDITIONS, get_text_message
from .styles.collect import CollectedStyles

type Report = Callable[[str], None]

# In these directives of Alpine.js, a text is never what the author wants. In others,
# such as "x-text", it is fine.
_NEVER_TEXT = ("x-data", "x-show", "x-if", "x-model", "x-for")


def _get_attrs(attrs: Mapping[str, Any]) -> Iterator[tuple[str, Any]]:
    """Get the names in HTML and the values, also of the nested attributes."""
    for key, value in attrs.items():
        if key == "attrs" and isinstance(value, dict):
            yield from value.items()
        elif key == "dataset" and isinstance(value, dict):
            yield from ((f"data-{name}", item) for name, item in value.items())
        else:
            yield _get_html_name(key), value


def _is_only_text(template: Any) -> bool:
    """Check if the code has nothing but the text of one value."""
    if not isinstance(template, Template):
        return False
    values = []
    for text, part in read_template(template, is_javascript):
        if part is not None:
            values.append(part.value)
        elif text.strip("; \t\r\n"):
            return False
    if len(values) != 1 or not isinstance(value := values[0], str):
        return False
    return bool(value) and is_escaped(value)


def _check_js(name: str, value: Any, report: Report) -> None:
    messages: list[str] = []
    format_code(name, value, messages.append)
    if not messages and name.startswith(_NEVER_TEXT) and _is_only_text(value):
        messages.append(
            "A text is a string in JavaScript, so this code does nothing. Mark code "
            "that you wrote as JavaScript(...)."
        )
    for message in messages:
        report(message)


def _check_srcdoc(_: str, value: Template, report: Report) -> None:
    parts = [part for _, part in read_template(value, is_javascript) if part]
    if any(isinstance(part.value, RenderedHTML) for part in parts):
        report(
            "An element was converted to a string, so its tags are in the document as "
            "a text. Pass the element itself."
        )


def _check_htmx(name: str, value: Template, report: Report) -> None:
    if format_attr_value(name, value).startswith("unsafe:"):
        report(
            f"htmx 4 runs {name!r} that starts with js: as code, so a value there gets "
            "another start. Write js: before the value yourself, or mark code that you "
            "wrote as JavaScript(...)."
        )


def _check_attr(name: str, value: Any, report: Report) -> None:
    if name.lower() in URL_ATTRS:
        format_url(value, format_attr_value(name, value), report)
        return
    language, name = get_language(name), name.lower()
    if language == "css" and isinstance(value, Mapping):
        # A rule has no effect there, which is a ``StyleWarning``
        styles = {k: v for k, v in value.items() if not isinstance(v, Mapping)}
        check_styles(styles, report)
    elif language == "css" and isinstance(value, Template):
        format_css(value, report)
    elif name == "x-bind" and isinstance(value, Mapping):
        for key, item in value.items():
            _check_attr(str(key), item, report)
    elif name in ("hx-on", "data-hx-on") and isinstance(value, Mapping):
        for item in value.values():
            _check_attr("hx-on:", item, report)
    elif language in ("html", "htmx") and isinstance(value, Template):
        check = _check_htmx if language == "htmx" else _check_srcdoc
        check(name, value, report)
    elif language in ("js", "json") and not isinstance(value, str | bool | None):
        _check_js(name, value, report)


def check_styles(
    styles: Mapping[Any, Any], report: Report, needs_selector: bool = False
) -> None:
    """Check the properties of a dictionary with styles and all rules inside of it.

    A value without a selector, or one that should be a dictionary, already has a
    ``StyleWarning``, and one mistake needs only one warning.
    """
    for key, value in styles.items():
        for name in key if isinstance(key, tuple) else (key,):
            formatted = format_css_name(to_css_property(name), report)
        if isinstance(value, Mapping):
            is_missing = needs_selector and str(formatted).startswith(CONDITIONS)
            check_styles(value, report, is_missing)
        elif isinstance(value, str | Template):
            if isinstance(key, str) and not key.startswith("@"):
                if needs_selector or get_text_message(key, value):
                    continue
            format_css_value(formatted, value, report)


def find_style_mistakes(styles: Mapping[Any, Any]) -> list[str]:
    """Get the messages about the values in the styles of a component."""
    messages: list[str] = []
    try:
        check_styles(styles, messages.append, needs_selector=True)
    except Exception:  # It fails again when the styles are rendered
        return []
    return [*dict.fromkeys(messages)]


def _check_style(styles: Any, report: Report) -> None:
    if isinstance(styles, Template):
        format_css(styles, report)
    # The mapping can be another style, which reads the theme when it is rendered.
    # Those of components are checked with the name of the component.
    elif isinstance(styles, dict) and not isinstance(styles, CollectedStyles):
        check_styles(styles, report, needs_selector=True)


def _get_items(children: Any) -> Iterator[Any]:
    for child in children:
        if isinstance(child, list | tuple):
            yield from _get_items(child)
        else:
            yield child


def _check_script(element: html.script, children: Any, report: Report) -> None:
    if not element.has_code():
        return
    formatter = element.get_formatter(report)
    for item in _get_items(children):
        if isinstance(item, str | Template):
            formatter.write(item)


def check_code(
    element: BaseElement,
    children: tuple[Any, ...],
    attrs: Mapping[str, Any],
    frame: FrameType | None,
) -> None:
    """Warn about values that Ludic changes, because they would change the code.

    Args:
        element: The new element.
        children: The children as they were given to it, with t-strings.
        attrs: The attributes as they were given to it.
        frame: The frame in which the element is created.
    """
    messages: dict[str, None] = {}  # Without duplicates

    def report(message: str) -> None:
        messages[message] = None

    try:
        for name, value in _get_attrs(attrs):
            _check_attr(name, value, report)
        if isinstance(element, html.script):
            _check_script(element, children, report)
        elif isinstance(element, html.style):
            _check_style(children[0], report)
    except Exception:  # It fails again when the element is rendered
        return
    if messages and (place := _find_place(element, _get_caller(element, frame))):
        for message in messages:
            warn_at(place, f"{place.cls.__name__}: {message}", CodeWarning)
