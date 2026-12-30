"""Warnings about mistakes in whole pages, turned on by ``check_attributes``.

They find things that a person who sees the page on a computer does not notice: a form
field without a name for screen readers, a page without a language, and a page without
``viewport``, which phones show in a small size. A page is checked when
it is rendered. Its final HTML decides, because a label can also be in a ``Safe`` text.
Fragments for htmx are not checked, because the label can be elsewhere in the page.
In a page with htmx 4, they also find two attributes that have another name there, and
in one without htmx those that need it.

A false alarm is worse than a missing one, so everything unclear stays silent.
"""

import json
import re
import sys
import threading
import warnings
from collections import Counter
from collections.abc import Iterator
from html.parser import HTMLParser
from types import FrameType
from typing import Any, Final, NamedTuple

from . import html
from .base import (
    WRITERS,
    BaseElement,
    Context,
    _write_base_element,
    render_element,
)
from .checks import (
    IS_PYTEST,
    AccessibilityWarning,
    HtmxWarning,
    UnknownAttributeWarning,
    _get_caller,
    _get_known,
)
from .styles.linked import RESTORE_COLOR_SCHEME, STYLES_PATH

_FIELDS: Final = (html.input, html.select, html.textarea)
_CHECKED: Final[tuple[type[BaseElement], ...]] = (html.html, *_FIELDS)
_FIELD_NAMES: Final = frozenset(cls.html_name for cls in _FIELDS)
_VOID: Final = frozenset(
    "area base br col embed hr img input link meta source track wbr".split()
)
# These have a name of their own or are not shown.
_NAMED_TYPES: Final = ("hidden", "submit", "reset", "button", "image")
# The second one is the default of ``ludic.catalog.pages.Head``.
_NO_TITLES: Final = ("", "Ludic App")
# Also a part of names such as ``:aria-label`` or ``x-bind:title``.
_NAMING: Final = ("label", "title", "placeholder")
# Attributes of htmx 2 and their names in htmx 4
_OLD_HTMX: Final = {"hx-disabled-elt": "hx_disable", "hx-disable": "hx_ignore"}
_REQUESTS: Final = ("hx-get", "hx-post", "hx-put", "hx-patch", "hx-delete")
# Without htmx, what is there from the start can be enough, for example a chart
_AUTOMATIC: Final = re.compile("every|load|revealed|intersect|sse:")
# The start of the script of ``Form(refresh=...)``, not of one of the application
_REFRESHED: Final = re.compile(
    r'const ids = ("(?:#(?:[\w-]|\\u[0-9a-f]{4}|\\\\(?:0.|10)[0-9a-f]{4})+,?)+");'
    r"\nif \(event\.target !== this\) return;\nconst \{xhr, etc,"
)


class Place(NamedTuple):
    """The place in the code of the user where an element was created."""

    file: str
    line: int
    module: str
    cls: type[BaseElement]


class _Field(NamedTuple):
    tag: str
    element: BaseElement


class _State(threading.local):
    fields: list[_Field] | None = None
    """The fields of the page that this thread is just rendering."""


_state: Final = _State()


def remember_place(element: BaseElement, frame: FrameType | None) -> None:
    """Remember where the element was created if a warning can need it."""
    if element._is_component or isinstance(element, _CHECKED):
        element.__dict__["_place"] = _find_place(element, _get_caller(element, frame))


def _find_place(element: BaseElement, frame: FrameType | None) -> Place | None:
    while frame:
        module = frame.f_globals.get("__name__", "")
        if module.partition(".")[0] != "ludic":
            file, line = frame.f_code.co_filename, frame.f_lineno
            return Place(file, line, module, type(element))
        # Elements in a component of Ludic are where the user created the component.
        owner = frame.f_locals.get("self")
        if isinstance(owner, BaseElement) and owner is not element:
            return owner.__dict__.get("_place")
        frame = frame.f_back
    return None


class _PageParser(HTMLParser):
    """Finds the fields of a page without a name."""

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[tuple[str, bool]] = []
        self.labels: set[str] = set()
        self.all_tags: Counter[str] = Counter()
        self.unnamed: dict[str, list[tuple[int, str]]] = {}
        self.has_lang: bool | None = None
        self.has_viewport = False
        self.title = ""
        self.scripts = ""
        self.old_htmx: set[str] = set()
        self.ids: set[str] = set()
        self.refreshed: list[str] = []
        self.needs_htmx: list[str] = []
        self.has_requests = False
        self.has_own_script = False

    def _read_htmx(self, tag: str, values: dict[str, str]) -> None:
        """Find what needs htmx, and whether something else can change the page."""
        self.ids.add(values.get("id", ""))
        if found := _REFRESHED.match(values.get("hx-on::before-on-load", "")):
            for name in json.loads(found[1]).split(","):
                id = re.sub(r"\\([0-9a-f]{6})", lambda x: chr(int(x[1], 16)), name[1:])
                self.refreshed.append(id)
            self.needs_htmx.append(f"refresh={self.refreshed}")
        elif names := [name for name in _REQUESTS if name in values]:
            self.has_requests = True
            works_without = (
                (tag == "a" and "href" in values)
                or (tag == "form" and ("action" in values or "method" in values))
                or any(parent == "form" for parent, _ in self.stack)
                or _AUTOMATIC.search(values.get("hx-trigger", ""))
            )
            if not works_without:
                self.needs_htmx.append(f"{names[0].replace('-', '_')} of {tag}")
        elif any(key.startswith(("sse-", "ws-", "hx-ext")) for key in values):
            self.has_requests = True
        if tag == "script" and (src := values.get("src")):
            self.has_own_script |= "htmx" not in src and STYLES_PATH not in src

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key: value or "" for key, value in attrs}
        is_silent = _is_silent(tag, values)
        self._read_htmx(tag, values)
        if tag == "script":
            self.scripts += f"{values.get('src')} "
        old_htmx = values.keys() & _OLD_HTMX.keys()
        if values.get("hx-disable") != "true" or "hx-ignore" in values:
            old_htmx.discard("hx-disable")  # In htmx 4, its value is a selector
        self.old_htmx |= old_htmx
        if tag == "html" and self.has_lang is None:
            self.has_lang = any("lang" in key for key in values)
        elif tag == "meta" and values.get("name", "").strip().lower() == "viewport":
            self.has_viewport = True
        elif tag == "label":
            self.labels.add(values.get("for", ""))
        elif tag in _FIELD_NAMES:
            text = self.get_starttag_text() or ""
            is_inside = any(is_silent for _, is_silent in self.stack)
            if not is_silent and not is_inside and not _has_name(values):
                item = (self.all_tags[text], values.get("id", ""))
                self.unnamed.setdefault(text, []).append(item)
            self.all_tags[text] += 1
        if tag not in _VOID:
            self.stack.append((tag, is_silent))

    def handle_data(self, data: str) -> None:
        tags = [tag for tag, _ in self.stack]
        if tags[-1:] == ["title"] and "head" in tags:  # SVG has titles too
            self.title += data.strip()
        elif tags[-1:] == ["script"] and data.strip():  # It can load htmx too
            self.has_own_script |= data != RESTORE_COLOR_SCHEME

    def handle_startendtag(self, tag: str, attrs: Any) -> None:
        self.handle_starttag(tag, attrs)  # Browsers ignore the slash

    def handle_endtag(self, tag: str) -> None:
        for index in reversed(range(len(self.stack))):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def find_unnamed(self, fields: list[_Field]) -> Iterator[BaseElement]:
        elements: dict[str, list[BaseElement]] = {}
        for tag, element in fields:
            elements.setdefault(tag, []).append(element)
        for tag, items in self.unnamed.items():
            same = elements.get(tag, [])
            # Another number means that some of them are not from the elements.
            if len(same) == self.all_tags[tag]:
                for index, id in items:
                    if not id or id not in self.labels:
                        yield same[index]


def _is_silent(tag: str, attrs: dict[str, str]) -> bool:
    """Check if the element is hidden or gives a name to the fields inside."""
    style = attrs.get("style", "").replace(" ", "").lower()
    return (
        tag in ("label", "template", "noscript")
        or "-" in tag  # Custom elements can label what is inside
        or "hidden" in attrs
        or "inert" in attrs
        or attrs.get("aria-hidden") == "true"
        or "display:none" in style
        or "visibility:hidden" in style
    )


def _has_name(attrs: dict[str, str]) -> bool:
    return (
        attrs.get("type", "").lower() in _NAMED_TYPES
        or attrs.get("role") in ("none", "presentation")
        or attrs.get("tabindex", "").startswith("-")  # A trap for robots
        or any(
            value and part in key for key, value in attrs.items() for part in _NAMING
        )
        or not attrs.keys().isdisjoint(("x-bind", "v-bind", "data-attr", "data-bind"))
    )


def _write_field(element: BaseElement, out: list[str], context: Context) -> None:
    if _state.fields is not None:
        attrs = element._format_attributes(is_html=True)
        tag = f"<{element.html_name} {attrs}>" if element.attrs else ""
        _state.fields.append(_Field(tag or f"<{element.html_name}>", element))
    _write_base_element(element, out, context)


def _write_page(element: BaseElement, out: list[str], context: Context) -> None:
    if _state.fields is not None:  # A page in a page
        _write_base_element(element, out, context)
        return
    start = len(out)
    fields = _state.fields = []
    try:
        _write_base_element(element, out, context)
    finally:
        _state.fields = None
    _check_page(element, "".join(out[start:]), fields)


def _check_page(page: BaseElement, text: str, fields: list[_Field]) -> None:
    parser = _PageParser()
    parser.feed(text)
    parser.close()
    # Tests render short pages such as html(body("x")) to check something else. They are
    # told from real pages by the title, which every page needs.
    is_short = IS_PYTEST and parser.title in _NO_TITLES
    if not parser.has_lang and not is_short:
        _warn(
            page,
            "{} has no lang, so screen readers do not know how to pronounce the page. "
            "Set the language of its text, for example lang='en'.",
        )
    if not parser.has_viewport and not is_short and not _is_viewport_off(page):
        _warn(
            page,
            "{} has no viewport, so phones show the page in a small size. Add "
            "meta(name='viewport', content='width=device-width, initial-scale=1') "
            "to its head.",
        )
    for element in parser.find_unnamed(fields):
        _warn(element, _get_field_message(element))
    place = page.__dict__.get("_place")
    if place and "htmx.org@4" in parser.scripts and "2-compat" not in parser.scripts:
        for name in sorted(parser.old_htmx):
            text = f"loads htmx 4, which ignores {name!r} here. Use {_OLD_HTMX[name]}."
            warn_at(place, f"{place.cls.__name__} {text}", UnknownAttributeWarning)
    if place and not parser.has_own_script and not is_short:
        _check_htmx(page, place, parser)


def _check_htmx(page: BaseElement, place: Place, parser: _PageParser) -> None:
    name = place.cls.__name__
    is_off = any(
        isinstance(child, BaseElement) and child.attrs.get("htmx_enabled") is False
        for child in page.children
    )
    if parser.needs_htmx and "htmx" not in parser.scripts and not is_off:
        repair = (
            "Add script(src='https://unpkg.com/htmx.org@2') to its head."
            if place.cls is html.html
            else "Set htmx_enabled=True, or False if that is on purpose."
        )
        text = f"does not load htmx, so {parser.needs_htmx[0]} does nothing. {repair}"
        warn_at(place, f"{name} {text}", HtmxWarning)
    if not parser.has_requests:  # Otherwise, the element can come later
        for id in dict.fromkeys(parser.refreshed):
            if id not in parser.ids:
                text = f"has no element with id={id!r}, which is in Form(refresh=...)."
                warn_at(place, f"{name} {text}", HtmxWarning)


def _is_viewport_off(page: BaseElement) -> bool:
    """Check if the component ``Head`` was told to leave it out."""
    place: Place | None = page.__dict__.get("_place")
    # ``HtmlPage`` has always a ``Head``, which writes it by itself
    return (place is not None and place.cls is not html.html) or any(
        isinstance(child, BaseElement) and "viewport" in child.attrs
        for child in page.children
    )


def _get_field_message(element: BaseElement) -> str:
    place: Place | None = element.__dict__.get("_place")
    known = _get_known(place.cls) if place else None
    name = element.attrs.get("name")
    field = f"{{}} with name={name!r}" if isinstance(name, str) else "{}"
    if known and "label" in known:
        repair = (
            "Set label='...', or aria_label='...' if the label should not be visible."
        )
    else:
        repair = "Put it in a label(...), or set aria_label='...'."
    return (
        f"{field} has no label, so screen readers do not say what to fill in. {repair}"
    )


def _warn(element: BaseElement, message: str) -> None:
    if place := element.__dict__.get("_place"):
        message = message.replace("{}", place.cls.__name__, 1)
        warn_at(place, message, AccessibilityWarning)


def warn_at(place: Place, message: str, category: type[Warning]) -> None:
    scope = getattr(sys.modules.get(place.module), "__dict__", {})
    warnings.warn_explicit(
        message,
        category,
        place.file,
        place.line,
        place.module,
        scope.setdefault("__warningregistry__", {}),
    )


def _page_to_html(self: BaseElement) -> str:
    return render_element(self)


def _field_to_html(self: BaseElement) -> str:
    return render_element(self)


# The compiler looks there to find out that these write the same HTML.
_write_page.__dict__["__wrapped__"] = _write_base_element
_write_field.__dict__["__wrapped__"] = _write_base_element


def check_pages(enabled: bool) -> None:
    """Turn the checks of pages on or off."""
    WRITERS[_page_to_html] = _write_page
    WRITERS[_field_to_html] = _write_field
    for cls in _CHECKED:
        if enabled:
            method = _page_to_html if cls is html.html else _field_to_html
            cls.to_html = method  # type: ignore[method-assign]  # ty: ignore[invalid-assignment]
        elif "to_html" in vars(cls):
            del cls.to_html
