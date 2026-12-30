"""Warnings about unknown attributes during development, see ``check_attributes``.

It also turns on the checks of whole pages in ``ludic.page_checks``, of children in
``ludic.child_checks``, of the values of inputs in ``ludic.value_checks``, of styles in
``ludic.style_checks``, and of values in JavaScript and CSS in ``ludic.code_checks``.

It replaces the method that every element calls when it is created, so it costs nothing
when it is off.
"""

import os
import re
import sys
import warnings
from annotationlib import Format, get_annotations
from collections.abc import Iterable, Iterator, Mapping
from functools import cache
from inspect import getfullargspec
from types import FrameType, get_original_bases
from typing import Any, Final, TypeVar, Unpack, get_args, get_origin, get_type_hints

from typing_extensions import is_typeddict

from .base import BaseElement
from .elements import Element, ElementStrict
from .format import _load_attrs_names, _to_attr_name

IS_PYTEST: Final = "PYTEST_VERSION" in os.environ
"""Pytest sets it for the whole run, so also before it imports the tests."""

_init_element: Final = BaseElement._init_element
_ROOTS: Final = (BaseElement, Element, ElementStrict)
_CLASS_NAMES: Final = ("cls", "classname", "class-name")  # In other libraries
_FREE_PREFIXES: Final = ("data-", "hx-on", "x-")
_ARIA_NAMES: Final = {
    *(name for name in _load_attrs_names().values() if name.startswith("aria-")),
    # Deprecated ones and new ones, which are not in ``ludic.attrs``.
    *("aria-dropeffect", "aria-grabbed", "aria-actions", "aria-description"),
    *("aria-braillelabel", "aria-brailleroledescription"),
    *("aria-colindextext", "aria-rowindextext"),
}
_LIBRARY_PREFIXES: Final = tuple("hx- loading- on path- sse- up- v- ws-".split())
# Valid names of HTML, SVG and htmx that are not in ``ludic.attrs``.
_VALID_NAMES: Final = frozenset(
    "about attributionsrc autocapitalize autocorrect datatype dur elementtiming "
    "exportparts headingoffset headingreset hx-vars inlist interestfor is itemid "
    "itemprop itemref itemscope itemtype nonce part prefix remove-me resource rev "
    "typeof virtualkeyboardpolicy vocab writingsuggestions".split()
)
# Mistakes in the functions that were compiled before the checks were turned on.
_pending: Final[list[tuple[list[str], str, int, dict[str, Any]]]] = []


class LudicWarning(UserWarning):
    """The parent of all warnings that Ludic gives during development."""


class UnknownAttributeWarning(LudicWarning):
    """An element or a component got an attribute that it does not have."""


class AccessibilityWarning(LudicWarning):
    """A page does not work for people who use a screen reader or a phone."""


class InputValueWarning(LudicWarning):
    """Browsers do not accept the value of an ``input``, so they do not show it."""


class MissingFieldWarning(LudicWarning):
    """A form created from data has no field for a value that is missing."""


class FormEncodingWarning(LudicWarning):
    """A form sends only the name of a file, because it has no ``enctype``."""


class ChildWarning(LudicWarning):
    """A child of an element is in the page as something else than expected."""


class StyleWarning(LudicWarning):
    """Styles do something else than expected, or browsers skip a part of them."""


class CodeWarning(LudicWarning):
    """A value in JavaScript or CSS is not used as the code that it looks like."""


class UnfilledParameterWarning(LudicWarning):
    """A request has a query parameter that the handler does not get."""


class PathParameterWarning(LudicWarning):
    """A handler declares a type, but it gets a text from the path."""


class PathValueWarning(LudicWarning):
    """A parameter of a path is probably a mistake: it is ``None`` or has a query."""


class SubmittedText(str):
    """A text from a form. A wrong one is a mistake of a person, not of the code."""

    __slots__ = ()


def warn_caller(message: str, category: type[LudicWarning]) -> None:
    """Warn at the line outside of Ludic that runs now, if the checks are on."""
    if BaseElement._init_element is _init_element:
        return
    frame: FrameType | None = sys._getframe(1)
    while frame and frame.f_globals.get("__name__", "").startswith("ludic."):
        frame = frame.f_back
    if frame:
        warnings.warn_explicit(
            message,
            category,
            frame.f_code.co_filename,
            frame.f_lineno,
            frame.f_globals.get("__name__"),
            frame.f_globals.setdefault("__warningregistry__", {}),
        )


def _get_specs(cls: Any, args: tuple[Any, ...] = ()) -> Iterator[Any]:
    """Get the types of attributes that the class gives to its generic bases."""
    params: tuple[Any, ...] = getattr(cls, "__parameters__", ())
    for base in get_original_bases(cls):
        origin = get_origin(base) or base
        if origin is BaseElement or not issubclass(origin, BaseElement):
            continue
        base_args = get_args(base)
        is_root = origin in _ROOTS
        for spec in base_args[-1:] if is_root else _get_specs(origin, base_args):
            if isinstance(spec, TypeVar) and args:
                # Only the last one has a known position next to a TypeVarTuple.
                if spec is params[-1]:
                    spec = args[-1]
                elif len(args) == len(params):
                    spec = args[params.index(spec)]
            yield spec


def _get_own_specs(cls: type) -> Iterator[Any]:
    """Get the types of attributes in annotations and in ``__init__``."""
    for base in cls.__mro__:
        if base in _ROOTS or not issubclass(base, BaseElement):
            continue
        annotations = get_annotations(base, format=Format.FORWARDREF)
        if "attrs" in annotations:
            yield annotations["attrs"]
        init = vars(base).get("__init__")
        if init and (name := getfullargspec(init).varkw):
            hint = get_type_hints(init).get(name)
            yield get_args(hint)[0] if get_origin(hint) is Unpack else None


def _is_closed(spec: Any) -> bool:
    """Check if it is a ``TypedDict`` that does not take any other keys."""
    extra = repr(getattr(spec, "__extra_items__", None))
    bases = get_original_bases(spec) if is_typeddict(spec) else [None]
    return extra.endswith(("None", "NoExtraItems")) and all(
        _is_closed(base) for base in bases if base is None or is_typeddict(base)
    )


@cache
def _get_known(cls: type[BaseElement]) -> frozenset[str] | None:
    """Get the names of the attributes or None if they are not known for sure."""
    if "-" in (cls.html_name or ""):
        return None  # Custom elements can have any attributes
    try:
        specs = [*_get_specs(cls), *_get_own_specs(cls)]
        specs = [get_origin(spec) or spec for spec in specs]
        if not specs or not all(is_typeddict(s) and _is_closed(s) for s in specs):
            return None
    except Exception:  # For example a name imported only for type checking
        return None
    return frozenset(
        key
        for spec in specs
        for key in {*spec.__required_keys__, *spec.__optional_keys__}
    )


def _get_html_name(key: str) -> str:
    return (_load_attrs_names().get(key) or _to_attr_name(key)).lower()


def _is_typo(name: str, other: str) -> bool:
    """Check if one letter is missing, added, changed or swapped with the next one."""
    if max(len(name), len(other)) < 3 or min(len(name), len(other)) < 2:
        return False
    while name and other and name[0] == other[0]:
        name, other = name[1:], other[1:]
    while name and other and name[-1] == other[-1]:
        name, other = name[:-1], other[:-1]
    return max(len(name), len(other)) == 1 or (len(name) == 2 and name == other[::-1])


def _get_aria_message(cls: type[BaseElement], key: str, name: str) -> str | None:
    """Get the message about a name that is not in the closed list of WAI-ARIA."""
    if name in _ARIA_NAMES:
        return None
    from difflib import get_close_matches

    # The same prefix would make all names similar.
    names = [item.removeprefix("aria-") for item in sorted(_ARIA_NAMES)]
    matches = get_close_matches(name.removeprefix("aria-"), names, 1, 0.75)
    hint = f" Did you mean 'aria_{matches[0]}'?" if matches else ""
    return f"{cls.__name__} got an unknown attribute {key!r}.{hint}"


def _get_event_name(key: str) -> str | None:
    """Get the right name if htmx never runs the code in this attribute ``hx-on``."""
    if key[5:6] not in "_-:":
        return f"{key[:5]}{':' if '-' in key[:5] else '_'}{key[5:].lower()}"
    # HTML has no upper case in names, but htmx sends its events also in kebab case.
    if key != key.lower() and re.match("([_:-]|htmx[_:-])", key[6:]):
        separator = "-" if "-" in key[:5] else "_"
        return re.sub("([a-z0-9])([A-Z])", rf"\1{separator}\2", key).lower()
    return None


def _get_advice(cls: type[BaseElement], key: str, known: frozenset[str]) -> str | None:
    """Get what to write instead of a name that works in other libraries."""
    if key.startswith(("hx_on", "hx-on")) and (event := _get_event_name(key)):
        return f"Did you mean {event!r}?"
    if key in ("html_for", "htmlFor") and "for_" in known:
        return "Did you mean 'for_'?"
    if key in ("text", "children") and not cls.void_element:
        return "Children are positional arguments, not attributes."
    if key == "href" and "to" in known:
        return "Did you mean 'to'?"
    html_name = cls.html_name or getattr(cls, "_field_name", None)
    if key == "value" and html_name == "textarea":
        return f"Its text is a child: {cls.__name__}('text')."
    if key == "value" and html_name == "select":
        return "Use selected=True on one of its options."
    return None


@cache
def _get_message(cls: type[BaseElement], key: str) -> str | None:
    """Get the message about an attribute or None if it can be right."""
    known = _get_known(cls)
    if known is None or key in known or key in ("attrs", "dataset"):
        return None
    name = _get_html_name(key)
    names = {_get_html_name(item): item for item in sorted(known, reverse=True)}
    if name == "class" and "class_" not in known and "classes" in known:
        # The same attribute in HTML, but the component reads only the list
        return f"{cls.__name__} got an unknown attribute {key!r}. Write classes=[...]."
    if not name.strip("_") or name in {*names, *_VALID_NAMES}:  # hyperscript has "_"
        return None
    if name.startswith("aria-"):
        return _get_aria_message(cls, key, name)
    if advice := _get_advice(cls, key, known):
        return f"{cls.__name__} got an unknown attribute {key!r}. {advice}"
    if name.startswith(_FREE_PREFIXES):
        return None

    similar = [item for item in sorted(known) if _is_typo(key, item)]
    similar += [names[item] for item in sorted(names) if _is_typo(name, item)]
    match = next(iter(similar), None)
    if name in _CLASS_NAMES and "class_" in known:
        match = "class_"
    if not match:
        # HTML has more attributes, and components often pass them on to an element.
        if (
            not cls._is_component
            or "class_" in known
            and (
                name in _load_attrs_names().values()
                or name.startswith(_LIBRARY_PREFIXES)
            )
        ):
            return None
        from difflib import get_close_matches  # Slow to import and rarely needed

        match = next(iter(get_close_matches(key, known, 1, 0.7)), None)
    hint = f" Did you mean {match!r}?" if match else ""
    return f"{cls.__name__} got an unknown attribute {key!r}.{hint}"


def _get_messages(cls: type[BaseElement], keys: Iterable[str]) -> list[str]:
    return [message for key in keys if (message := _get_message(cls, key))]


def _warn(messages: list[str], file: str, line: int, scope: dict[str, Any]) -> None:
    # Python uses the registry to show the same warning only once for each line.
    registry = scope.setdefault("__warningregistry__", {})
    name = scope.get("__name__")
    for text in messages:
        warnings.warn_explicit(
            text, UnknownAttributeWarning, file, line, name, registry
        )


def check_call(
    cls: type[BaseElement], keys: Iterable[str], file: str, line: int, scope: Any
) -> None:
    """Check a call in the source of a compiled function, which does not run it."""
    if messages := _get_messages(cls, keys):
        if BaseElement._init_element is _init_element:
            _pending.append((messages, file, line, scope))
        else:
            _warn(messages, file, line, scope)


def _init_checked(
    self: BaseElement, children: tuple[Any, ...], attrs: Mapping[str, Any]
) -> None:
    from .child_checks import check_children
    from .code_checks import check_code
    from .page_checks import remember_place

    known = _get_known(type(self))
    if known is not None and ("attrs" in attrs or not attrs.keys() <= known):
        _check(self, attrs, sys._getframe(1))
    remember_place(self, sys._getframe(1))
    _init_element(self, children, attrs)
    if self.html_name == "input":
        from .value_checks import check_value

        check_value(self, attrs, sys._getframe(1))
    elif self.html_name == "style":
        from .style_checks import check_style

        check_style(self, sys._getframe(1))
    if not self._is_component:  # Components pass on what they get to an element
        if isinstance(styles := attrs.get("style"), Mapping):
            from .style_checks import check_attribute

            check_attribute(self, styles, sys._getframe(1))
        if self.children:
            check_children(self, sys._getframe(1))
        if attrs or children:
            check_code(self, children, attrs, sys._getframe(1))


def _get_caller(self: BaseElement, frame: FrameType | None) -> FrameType | None:
    """Get the frame that creates the element, behind all its ``__init__``."""
    while frame and frame.f_code.co_name == "__init__":
        if frame.f_locals.get(frame.f_code.co_varnames[0]) is not self:
            break
        frame = frame.f_back
    return frame


def _check(
    self: BaseElement, attrs: Mapping[str, Any], frame: FrameType | None
) -> None:
    frame = _get_caller(self, frame)
    # Ludic only passes on attributes, which were checked when it got them.
    if not frame or frame.f_globals.get("__name__", "").startswith("ludic."):
        return
    code, owner = frame.f_code, frame.f_locals.get("self")
    # The attributes are not there yet if the owner is just being created.
    passed_on = getattr(owner, "attrs", ()) if isinstance(owner, BaseElement) else ()
    # Data unpacked with ** can have more keys than needed, so only the names written
    # in the function count. Python keeps the names of keywords in a tuple.
    written = {*code.co_consts}.union(*(c for c in code.co_consts if type(c) is tuple))
    # Any name can be right in ``attrs={...}``, except for events of htmx.
    raw = attrs.get("attrs")
    names = raw if isinstance(raw, Mapping) else ()
    events = [key for key in names if str(key).startswith("hx-on")]
    keys = [key for key in (*attrs, *events) if key in written and key not in passed_on]
    if messages := _get_messages(type(self), keys):
        _warn(messages, code.co_filename, frame.f_lineno, frame.f_globals)


def check_attributes(enabled: bool = True) -> None:
    """Warn about unknown attributes of elements and components during development.

    That is an ``UnknownAttributeWarning``. All warnings are in ``ludic.checks`` and
    inherit from ``LudicWarning``. To turn off one of them in pytest, add for example
    ``"ignore::ludic.checks.ChildWarning"`` to ``filterwarnings``.

    Whole pages are also checked when they are rendered: an ``AccessibilityWarning``
    reports a form field without a name for screen readers and a page without ``lang``
    or without a ``viewport`` for phones.
    A ``ChildWarning`` reports a child that is in the page as something else than
    expected, for example a dictionary or a function that is not called. An
    ``InputValueWarning`` reports a value that browsers do not show, for example a
    ``datetime`` with a time zone in ``input(type="datetime-local")``. A
    ``CodeWarning`` reports a value in JavaScript or CSS that looks like code, but is
    written as a value. A ``MissingFieldWarning`` reports that ``create_fields`` left
    out a field, and a ``FormEncodingWarning`` that a form sent only the name of a file.
    A ``PathValueWarning`` reports ``None`` or a query in a parameter of
    ``url_path_for``. A ``StyleWarning`` reports styles that do something else than
    expected, for example ``:hover`` instead of ``&:hover`` in a nested rule, or that
    browsers skip, for example a number without a unit.

    About handlers, an ``UnfilledParameterWarning`` reports a query parameter that the
    handler does not get, and a ``PathParameterWarning`` a parameter of the path that
    is a text, although the handler declares another type.

    ``LudicApp(debug=True)``, pytest and the development mode of Python (``python -X
    dev`` or ``PYTHONDEVMODE=1``) turn it on for the whole program. Call it to do the
    same elsewhere, for example in the settings of Django if ``DEBUG`` is on.
    """
    method = _init_checked if enabled else _init_element
    BaseElement._init_element = method  # type: ignore[method-assign]
    if enabled or "ludic.page_checks" in sys.modules:
        from .child_checks import remember_html
        from .page_checks import check_pages

        check_pages(enabled)
        remember_html(enabled)
    while enabled and _pending:
        _warn(*_pending.pop(0))
