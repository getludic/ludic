import html
import inspect
import json
import re
from bisect import bisect_right
from collections import deque
from collections.abc import Iterable, Mapping
from functools import lru_cache
from itertools import count, cycle, repeat
from string.templatelib import Template as Template
from string.templatelib import convert
from typing import Any, Final, Literal

# Characters that end an attribute name or are not allowed in one.
_INVALID_ATTR_NAME_RE: Final[re.Pattern[str]] = re.compile(r"[\s\x00-\x1f\x7f\"'<>/=]")

# Attributes that take a keyword but have a default state when written without a value.
# Their own name is not a valid keyword, so True renders the keyword of that state.
_TRUE_KEYWORDS: Final[Mapping[str, str]] = {"popover": "auto"}

# These take the keywords "true" and "false", and leaving them out means something else.
# Without ``aria-expanded="false"``, a screen reader does not say that a menu is
# collapsed. Other names stay out: ``aria_label=text or False`` leaves the label out.
_BOOL_KEYWORD_ATTRS: Final = frozenset(
    {
        *("contenteditable", "draggable", "spellcheck"),
        *("aria-checked", "aria-expanded", "aria-pressed", "aria-selected"),
        # htmx would read "false" in others as a value: ``hx-get="false"`` asks for
        # the page "/false". The last one is only known to htmx 4.
        *("hx-boost", "hx-history", "hx-push-url", "hx-replace-url", "hx-validate"),
    }
)

# htmx reads the values of these as JSON.
_JSON_ATTRS: Final = frozenset({"hx-vals", "hx-headers"})

# Children of these types are replaced with their items, and so is every iterator, see
# ``is_expanded``. The types are exact, because a subclass, such as a named tuple, can
# have a text of its own. Sets have no order, and iterating over a dictionary would lose
# its values, so they are not here.
_MANY: Final = frozenset(
    {list, tuple, range, deque, type({}.keys()), type({}.values()), Template}
)
# These never end, so a page with them would never be finished.
ENDLESS: Final = (count, cycle, repeat)
# Types of children that stay as they are. Others are added when they are first used, so
# nearly every child needs only one search in the set.
PLAIN: Final[set[type]] = {str, int, float, bool, type(None)}
_MAX_PLAIN: Final = 10_000  # Classes can also be created again and again

# Empty attributes are not rendered, so that `class_="x" if cond else ""` works. These
# are the exceptions: the HTML Standard allows them to be empty and an empty value means
# something that neither a missing attribute nor any other value does.
_EMPTY_GLOBAL_ATTRS: Final = frozenset({"lang", "title"})
_EMPTY_ELEMENT_ATTRS: Final = frozenset(
    {
        ("a", "download"),
        ("area", "alt"),
        ("area", "download"),
        ("iframe", "sandbox"),
        ("img", "alt"),
        ("input", "value"),  # only for the types below
        ("option", "value"),
    }
)
# Without a value, these submit "on" or have a default label. For the other types,
# an empty value is the same as a missing one.
_EMPTY_VALUE_INPUT_TYPES: Final = frozenset({"checkbox", "radio", "reset", "submit"})


@lru_cache
def _load_attrs_names() -> Mapping[str, str]:
    """Get the names in HTML of all attributes declared in :mod:`ludic.attrs`.

    Other attributes are not cached, because their names can come from user data.
    """
    from ludic import attrs

    names: dict[str, str] = {}
    for class_name, cls in inspect.getmembers(attrs, inspect.isclass):
        # The fields are in the private classes, the others only inherit from them.
        if not (class_name.startswith("_") and class_name.endswith("Attrs")):
            continue
        for key, annotation in cls.__annotations__.items():
            names.setdefault(key, _to_attr_name(key))
            for metadata in getattr(annotation, "__metadata__", ()):
                if isinstance(metadata, attrs.Alias):
                    names[key] = str(metadata)

    # These two are not written as attributes, see ``format_attrs``.
    del names["dataset"], names["attrs"]
    for name in names.values():
        check_attr_name(name)
    return names


def _to_attr_name(key: str) -> str:
    """Convert the name of an attribute which has no alias."""
    # A name with nothing else is not empty, "_" is what hyperscript uses.
    return key.strip("_").replace("_", "-") or key


def to_css_property(name: Any) -> Any:
    """Get the name of a CSS property that can be written with underscores.

    No property of CSS has an underscore. Only custom ones can, as in ``--gap_x``.
    """
    if isinstance(name, str) and "_" in name and not name.startswith("--"):
        return name.replace("_", "-")
    return name


def escape(text: str) -> str:
    """Escape text like ``html.escape(text, quote=False)``.

    Most texts have nothing to escape, and looking for a character is faster than
    replacing it.
    """
    if "&" in text:  # Must be done first
        text = text.replace("&", "&amp;")
    if "<" in text:
        text = text.replace("<", "&lt;")
    if ">" in text:
        text = text.replace(">", "&gt;")
    return text


def is_escaped(value: Any) -> bool:
    """Check if the value is a text to escape, so it is not marked as ``Safe``.

    Only the class can say that. A field ``escape`` of an object, such as a row of
    a database or a dictionary with attributes, is data.
    """
    return bool(getattr(type(value), "escape", True))


def _format_attr_text(value: Any, is_html: bool) -> str:
    if type(value) is str:  # The most common type, so it goes first
        return escape(value) if is_html else value
    if isinstance(value, Template):
        return "".join(
            _format_attr_text(part, is_html) for part in process_template(value)
        )
    if is_html and is_escaped(value):
        return html.escape(str(value), False)
    return str(value)


def _format_json(key: str, value: Mapping[Any, Any]) -> str:
    """Format the value of an htmx attribute, in which t-strings are texts."""

    def convert_value(item: Any) -> str:
        if isinstance(item, Template):
            return _format_attr_text(item, is_html=False)
        raise TypeError(f"{type(item).__name__} is not a type that JSON knows")

    try:
        # NaN and Infinity are not valid in JSON, so the browser could not read them.
        return json.dumps({**value}, default=convert_value, allow_nan=False)
    except (TypeError, ValueError) as error:
        message = f"The value of {key!r} cannot be written as JSON: {error}"
        raise type(error)(message) from error


def _format_dict(key: str, value: dict[Any, Any], is_html: bool) -> str:
    if key == "style":
        value = {to_css_property(name): item for name, item in value.items()}
    return ";".join(
        f"{dict_key}:{_format_attr_text(dict_value, is_html)}"
        for dict_key, dict_value in value.items()
        if dict_value is not None
    )


def _format_list(key: str, value: list[Any], is_html: bool) -> str:
    if key == "class":
        value = [item for item in value if item is not False]
    texts = [
        (escape(item) if is_html else item)
        if type(item) is str
        else _format_attr_text(item, is_html)
        for item in value
        if item is not None
    ]
    return " ".join(filter(None, texts) if key == "class" else texts)


def _format_bool(key: str, value: bool, is_html: bool) -> str:
    # htmx 4 has modifiers, such as ``hx-boost:inherited``.
    if not is_html or key.partition(":")[0] in _BOOL_KEYWORD_ATTRS:
        return "true" if value else "false"
    if not value:
        return ""
    # The attributes of ARIA and htmx are not boolean, so True is the keyword "true".
    if key.startswith(("aria-", "aria_", "hx")):
        return "true"
    return html.escape(_TRUE_KEYWORDS.get(key, key), False)


def format_attr_value(key: str, value: Any, is_html: bool = False) -> str:
    """Format an HTML attribute with the given key and value.

    None has no text of its own, so it is left out, also inside of lists and
    dictionaries. False and empty texts are left out in the list of classes, so that
    ``classes=["btn", active and "active"]`` works.

    A dictionary has CSS properties, or the data of ``hx-vals`` and ``hx-headers``,
    which are written as JSON.

    A t-string is formatted to text, also inside of lists and dictionaries. Its parts
    are escaped one by one, so only the ones marked as safe are written as they are.

    Args:
        key (str): The key of the attribute.
        value (Any): The value of the attribute, can be a string or a dictionary.
    Returns:
        str: The formatted HTML attribute.
    """
    if type(value) is str:  # The most common type, so it goes first
        formatted_value = escape(value) if is_html else value
    elif value is None:
        formatted_value = ""
    elif isinstance(value, Mapping) and key.partition(":")[0] in _JSON_ATTRS:
        formatted_value = _format_json(key, value) if value else ""
        if is_html:
            formatted_value = escape(formatted_value)
    elif isinstance(value, dict):
        formatted_value = _format_dict(key, value, is_html)
    elif isinstance(value, list):
        formatted_value = _format_list(key, value, is_html)
    elif isinstance(value, bool):
        formatted_value = _format_bool(key, value, is_html)
    else:
        formatted_value = _format_attr_text(value, is_html)

    return formatted_value


def check_attr_name(name: str) -> None:
    """Check that the attribute name cannot change the structure of a tag.

    Attribute names are written to the HTML as they are, so a name containing
    a space, a quote, `>`, `/` or `=` would add markup of its own.

    Args:
        name (str): The name of the attribute as it appears in the HTML.

    Raises:
        ValueError: If the name is empty or contains a character not allowed in a name.
    """
    if not name:  # Browsers would read the value as names of other attributes
        raise ValueError("The name of an attribute is empty")
    if match := _INVALID_ATTR_NAME_RE.search(str(name)):
        raise ValueError(
            f"Invalid character {match.group()!r} in attribute name {name!r}"
        )


def extract_dataset_attrs(attrs: Mapping[str, Any]) -> Mapping[str, Any]:
    """Converts "dataset" attributes to "data-*" attributes names.

    Args:
        attrs (Mapping[str, Any]): A dictionary containing HTML attributes.

    Returns:
        Mapping[str, Any]: A dictionary containing extracted data-* attributes.

    Raises:
        TypeError: If the 'dataset' parameter is not a dict.
    """
    extracted_attrs = {}
    if dataset_attrs := attrs.get("dataset"):
        if not isinstance(dataset_attrs, dict):
            raise TypeError(
                f"The 'dataset' parameter must be a dict, "
                f"got {type(dataset_attrs).__name__}"
            )
        for key, value in dataset_attrs.items():
            extracted_attrs[f"data-{key}"] = value
    return extracted_attrs


def extract_raw_attrs(attrs: Mapping[str, Any]) -> Mapping[str, Any]:
    """Extracts raw attributes that bypass underscore-to-dash conversion.

    This is useful for libraries like Datastar that use underscores in their DSL.

    Args:
        attrs (Mapping[str, Any]): A dictionary containing HTML attributes.

    Returns:
        Mapping[str, Any]: A dictionary containing raw attributes with keys as-is.

    Raises:
        TypeError: If the 'attrs' parameter is not a dict.
    """
    extracted_attrs = {}
    if raw_attrs := attrs.get("attrs"):
        if not isinstance(raw_attrs, dict):
            raise TypeError(
                f"The 'attrs' parameter must be a dict, got {type(raw_attrs).__name__}"
            )
        extracted_attrs.update(raw_attrs)
    return extracted_attrs


def _add_attr(
    result: dict[str, str],
    name: str,
    value: Any,
    is_html: bool,
    html_name: str | None,
    check_name: bool = False,
) -> None:
    """Format an attribute and add it to the result, if it should be rendered.

    ``check_name`` can be False only for the names of declared attributes.
    """
    # The value of a boolean attribute is its name as it appears in the HTML,
    # except for the ones in _TRUE_KEYWORDS.
    formatted_value = format_attr_value(name, value, is_html=is_html)
    if not formatted_value and (
        value is None
        or value is False
        or name not in _EMPTY_GLOBAL_ATTRS
        and (html_name, name) not in _EMPTY_ELEMENT_ATTRS
    ):
        return
    if check_name:
        check_attr_name(name)
    if current := result.get(name):
        formatted_value = f"{current} {formatted_value}" if formatted_value else current
    result[name] = formatted_value


def format_attrs(
    attrs: Mapping[str, Any], is_html: bool = False, html_name: str | None = None
) -> dict[str, Any]:
    """Format the given attributes.

        attrs = {"name": "John", "class_": "person", "is_adult": True}

    The result will be:

        >>> format_attrs(attrs)
        >>> {"name": "John", "class": "person"}

    Attributes set to None or False are left out, but ``contenteditable``,
    ``draggable``, ``spellcheck``, ``aria_checked``, ``aria_expanded``,
    ``aria_pressed``, ``aria_selected``, ``hx_boost``, ``hx_history``, ``hx_push_url``,
    ``hx_replace_url`` and ``hx_validate`` render False as ``false``.
    Attributes with an empty value are left out too, except for the few where the HTML
    Standard gives the empty value a meaning of its own, such as ``alt`` of ``img``.

    Args:
        attrs (Mapping[str, Any]): The attributes to format.
        is_html (bool): Whether to format the values for HTML.
        html_name (str | None): The name of the element the attributes belong to.

    Returns:
        Mapping[str, Any]: The formatted attributes.
    """
    names = _load_attrs_names()
    result: dict[str, str] = {}
    dataset_attrs = extract_dataset_attrs(attrs) if "dataset" in attrs else {}
    raw_attrs = extract_raw_attrs(attrs) if "attrs" in attrs else {}

    for key, value in attrs.items():
        name = names.get(key)
        if name is None:
            if key not in ("dataset", "attrs"):
                name = _to_attr_name(key)
                _add_attr(result, name, value, is_html, html_name, check_name=True)
        elif value and type(value) is str and name not in result:
            # Most attributes are declared and have a text, so nothing else is needed.
            result[name] = escape(value) if is_html else value
        else:
            _add_attr(result, name, value, is_html, html_name)
    for key, value in dataset_attrs.items():
        name = names.get(key) or _to_attr_name(key)
        _add_attr(result, name, value, is_html, html_name, check_name=True)
    # Add raw attributes without underscore-to-dash conversion
    for key, value in raw_attrs.items():
        _add_attr(result, key, value, is_html, html_name, check_name=True)

    if html_name == "input" and result.get("value") == "":
        if result.get("type", "").lower() not in _EMPTY_VALUE_INPUT_TYPES:
            del result["value"]

    return result


def format_html_attrs(attrs: Mapping[str, Any], html_name: str | None) -> str:
    """Format the attributes as they are written in a tag.

    Values are always double-quoted, so a double quote is the only character that could
    end the value early. Escaping it here covers every value type, including the ones
    marked as safe.

    Args:
        attrs (Mapping[str, Any]): The attributes to format.
        html_name (str | None): The name of the element the attributes belong to.
    """
    if "dataset" not in attrs and "attrs" not in attrs:
        names = _load_attrs_names()
        result: dict[str, str] = {}

        for key, value in attrs.items():
            name = names.get(key)
            if name is None or name in result:
                break
            if type(value) is str:
                text = escape(value)
            elif value is None or (value is False and name not in _BOOL_KEYWORD_ATTRS):
                continue
            else:
                text = format_attr_value(name, value, is_html=True)
            if not text:
                break
            if '"' in text:
                text = text.replace('"', "&quot;")
            result[name] = f'{name}="{text}"'
        else:
            return " ".join(result.values())

    # Attributes which are not declared, are given twice or are empty need more care.
    return " ".join(
        [
            f'{name}="{text.replace('"', "&quot;")}"'
            for name, text in format_attrs(attrs, True, html_name).items()
        ]
    )


class ElementHTML(str):
    """The HTML of an element converted by ``str()``, which is a string anywhere else.

    Django templates call ``str()`` on a value before they look for ``__html__``, so the
    result needs that method to keep the markup.

    This is not ``Safe``, because Ludic still escapes it, in children and in attributes.
    People show the source of an element in ``pre``, or put it into ``srcdoc`` or
    ``textarea``. A browser decodes the entities there, so if the HTML was written as it
    is, the escaped text of a user inside of it would become markup.

    Only this exact HTML is trusted. Every operation that changes it, such as adding or
    replacing text, returns a plain ``str``.
    """

    __slots__ = ()

    def __html__(self) -> str:
        return str(self)


def format_element(child: Any) -> str:
    """Default HTML formatter.

    Elements are rendered. Objects implementing the ``__html__`` protocol, such
    as ``markupsafe.Markup``, are trusted markup and written as they are.
    Everything else is escaped, including the result of ``str(element)``.

    Args:
        child (AnyChild): The HTML element or text to format.
    """
    if type(child) is str or type(child) is ElementHTML:
        return escape(child)
    elif hasattr(child, "to_html"):
        return child.to_html()  # type: ignore[no-any-return]
    elif hasattr(child, "__html__"):
        return str(child.__html__())
    elif is_escaped(child):
        return html.escape(str(child), False)
    else:
        return str(child)


def format_interpolation(
    value: Any, conversion: Literal["a", "r", "s"] | None, format_spec: str
) -> str:
    """Apply a conversion and a format spec of a t-string like an f-string does.

    The result is always a plain ``str``, so it is escaped when rendered, even if the
    value is an element or ``Safe``. Neither ``repr()`` nor padding and truncating
    keeps markup valid, and a custom ``__format__`` can return anything, including
    a subclass of ``str`` marked as safe.

    Args:
        value: The interpolated value.
        conversion: The conversion, ``None`` if there is none.
        format_spec: The format spec, empty if there is none.

    Raises:
        TypeError: If the value does not support the format spec, which is the case
            for elements and nested t-strings, or if a nested t-string is converted
            with ``!s``.
    """
    if conversion == "s" and isinstance(value, Template):
        raise TypeError(
            "A nested t-string cannot be converted with !s, "
            "remove the conversion to render its content"
        )
    # Calling str() is not enough, it can return a subclass of str.
    return str.__str__(format(convert(value, conversion), format_spec))


# A "<" that starts a tag, the end of one or a comment, with the backslashes before it
_CSS_TAG_RE: Final = re.compile(r"(?<!\\)(\\*)<(?=[a-zA-Z/!?])(!--)?")
# Strings and addresses without quotes in the first group. The others can have a quote
# that starts no string. A string which is not closed ends with the line.
_CSS_STRING_RE: Final = re.compile(
    r"""
    ( "(?:[^"\\\n\r\f]|\\(?:\r\n|.))*
    | '(?:[^'\\\n\r\f]|\\(?:\r\n|.))*
    | (?<![\w\x80-\U0010ffff-])url\(\s*(?!["'\s])(?:[^)\\]|\\.)* )["']?
    | /\*.*?(?:\*/|\Z)
    | \\.
    """,
    re.VERBOSE | re.DOTALL | re.IGNORECASE,
)


def escape_css(css: str) -> str:
    """Escape CSS for the ``style`` element, so that it stays inside of the element.

    Browsers do not decode HTML entities there, so escaping them would break
    selectors such as ``a > b``. Only ``</`` can end the element, but inside of ``svg``
    the content is read as HTML, so other tags must not be there either.

    Every ``<`` before a letter, ``/``, ``!`` or ``?`` is changed. Only the way depends
    on the CSS around it, so that the CSS means the same: strings and addresses get
    a CSS escape and other places a space, as in ``(400px< width)``.
    """
    # Looking for one character is much faster, and most CSS has none.
    if "<" not in css or not _CSS_TAG_RE.search(css):
        return css
    spans = [match.span(1) for match in _CSS_STRING_RE.finditer(css) if match[1]]
    starts = [start for start, _ in spans]

    def replace(match: re.Match[str]) -> str:
        slashes, comment = match[1], match[2] or ""
        position = match.end(1)
        if len(slashes) % 2:  # The character is escaped already, as in ``.\\<md``
            return f"{slashes[:-1]}\\3c {comment}"
        index = bisect_right(starts, position) - 1
        if index >= 0 and position < spans[index][1]:
            is_end = css.startswith("/", match.end())
            return f"{slashes}<\\" if is_end else f"{slashes}\\3c {comment}"
        # CSS ignores ``<!--`` in the same places as ``-->``, which is no HTML
        return f"{slashes} -->" if comment else f"{slashes}< "

    return _CSS_TAG_RE.sub(replace, css)


def format_css_template(template: Template) -> str:
    """Format a t-string used as CSS inside of the ``style`` element.

    Browsers do not decode HTML entities there, so escaping them would break
    selectors such as ``a > b``. Only ``</`` can end the element. It is written as
    ``<\\/``, which means the same in a CSS string.

    Args:
        template: The Template object from a t-string literal.
    """
    text = "".join(str(part) for part in process_template(template))
    return escape_css(text)


def is_expanded(cls: type) -> bool:
    """Check if a child of the type is replaced with its items or parts.

    An iterator is, unless it never ends or is something that has HTML or a text of its
    own.
    """
    if cls in _MANY:
        return True
    if (
        hasattr(cls, "__next__")
        and hasattr(cls, "__iter__")
        and not issubclass(cls, ENDLESS)
        and not hasattr(cls, "to_html")
        and not hasattr(cls, "__html__")
        and cls.__str__ is object.__str__
    ):
        return True
    if len(PLAIN) < _MAX_PLAIN:
        PLAIN.add(cls)
    return False


def expand(
    children: Iterable[Any], wrap_in: type | None = None, keeps_lists: bool = False
) -> list[Any]:
    """Replace t-strings and lists in the children with their parts and items.

    Args:
        children: The children, which can contain lists of any depth.
        wrap_in: Optional element type to wrap the parts of each t-string in.
        keeps_lists: Whether a list is one child, because its position has a meaning.
            What can be read only once is changed to a tuple, so that the element can
            be rendered again.
    """
    result: list[Any] = []
    for child in children:
        cls = type(child)
        if cls in PLAIN or not is_expanded(cls):
            result.append(child)
        elif cls is Template:
            result += process_template(child, wrap_in, True)
        elif not keeps_lists:
            result += expand(child, wrap_in)
        else:
            result.append(tuple(child) if hasattr(child, "__next__") else child)
    return result


def process_template(
    template: Template, wrap_in: type | None = None, expands_lists: bool = False
) -> tuple[Any, ...]:
    """Process a t-string template into a tuple of children.

    This function processes Python 3.14 t-string Template objects, extracting
    both static string parts and dynamic interpolated values. This replaces the
    old FormatContext system.

    Example usage:

        dom = div(t"test {b('foo')} {i('bar')}")
        # Internally processes to: div("test ", b('foo'), " ", i('bar'))

    Conversions and format specs are applied like in an f-string and result in plain
    text. The parts of nested t-strings become parts of the outer one.

    Args:
        template: The Template object from a t-string literal.
        wrap_in: Optional element type to wrap the processed parts in.
        expands_lists: Whether lists are replaced with their items, as in children.

    Returns:
        tuple[Any, ...]: A tuple of children elements and strings.
    """
    parts: list[Any] = []
    for part in template:  # Empty strings are left out
        if isinstance(part, str):
            parts.append(part)
            continue
        value = part.value
        if part.conversion or part.format_spec:
            parts.append(format_interpolation(value, part.conversion, part.format_spec))
        elif type(value) in PLAIN or not is_expanded(type(value)):
            parts.append(value)
        elif type(value) is Template:
            parts += process_template(value, None, expands_lists)
        elif expands_lists:
            parts += expand(value)
        else:
            parts.append(value)

    if wrap_in is not None:
        return (wrap_in(*parts),)

    return tuple(parts)
