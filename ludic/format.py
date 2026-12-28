import html
import inspect
import re
from bisect import bisect_right
from collections.abc import Mapping
from functools import lru_cache
from string.templatelib import Template as Template
from string.templatelib import convert
from typing import Any, Final, Literal

# Characters that end an attribute name or are not allowed in one.
_INVALID_ATTR_NAME_RE: Final[re.Pattern[str]] = re.compile(r"[\s\x00-\x1f\x7f\"'<>/=]")

# Attributes that take a keyword but have a default state when written without a value.
# Their own name is not a valid keyword, so True renders the keyword of that state.
_TRUE_KEYWORDS: Final[Mapping[str, str]] = {"popover": "auto"}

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
        if not class_name.endswith("Attrs"):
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


def format_attr_value(key: str, value: Any, is_html: bool = False) -> str:
    """Format an HTML attribute with the given key and value.

    None has no text of its own, so it is left out, also inside of lists and
    dictionaries.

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
    elif isinstance(value, dict):
        formatted_value = ";".join(
            f"{dict_key}:{_format_attr_text(dict_value, is_html)}"
            for dict_key, dict_value in value.items()
            if dict_value is not None
        )
    elif isinstance(value, list):
        formatted_value = " ".join(
            [
                (escape(item) if is_html else item)
                if type(item) is str
                else _format_attr_text(item, is_html)
                for item in value
                if item is not None
            ]
        )
    elif isinstance(value, bool):
        if is_html and not key.startswith("hx"):
            # ARIA attributes are not boolean, so True is the keyword "true".
            if value and key.startswith(("aria-", "aria_")):
                formatted_value = "true"
            else:
                keyword = _TRUE_KEYWORDS.get(key, key)
                formatted_value = html.escape(keyword, False) if value else ""
        else:
            formatted_value = "true" if value else "false"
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

    Attributes set to None or False are left out, but ``hx_*`` attributes render False
    as ``false``. Attributes with an empty value are left out too, except for
    the few where the HTML Standard gives the empty value a meaning of its own, such as
    ``alt`` of ``img``.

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
            elif value is None or value is False and not name.startswith("hx"):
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


def process_template(
    template: Template, wrap_in: type | None = None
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
        elif type(value) is Template:
            parts.extend(process_template(value))
        else:
            parts.append(value)

    if wrap_in is not None:
        return (wrap_in(*parts),)

    return tuple(parts)
