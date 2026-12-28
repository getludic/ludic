import html
import inspect
import itertools
import re
import secrets
from bisect import bisect_right
from collections.abc import Mapping
from contextvars import ContextVar
from functools import lru_cache
from typing import Any, Final, TypeVar, get_type_hints

T = TypeVar("T")

# An identifier has 256 bits. Python does not convert much longer numbers.
_EXTRACT_NUMBER_RE: Final[re.Pattern[str]] = re.compile(r"\{([0-9]{1,78}:id)\}")

_IDENTIFIER_RE: Final[re.Pattern[str]] = re.compile(r"[0-9]{1,78}:id")

# Characters that end an attribute name or are not allowed in one.
_INVALID_ATTR_NAME_RE: Final[re.Pattern[str]] = re.compile(r"[\s\x00-\x1f\x7f\"'<>/=]")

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
def _load_attrs_aliases() -> Mapping[str, str]:
    from ludic import attrs

    result = {}
    for name, cls in inspect.getmembers(attrs, inspect.isclass):
        if not name.endswith("Attrs"):
            continue

        hints = get_type_hints(cls, include_extras=True)
        for key, value in hints.items():
            if metadata := getattr(value, "__metadata__", None):
                for meta in metadata:
                    if isinstance(meta, attrs.Alias):
                        result[key] = str(meta)

    return result


def is_escaped(value: Any) -> bool:
    """Check if the value is a text to escape, so it is not marked as ``Safe``.

    Only the class can say that. A field ``escape`` of an object, such as a row of
    a database or a dictionary with attributes, is data.
    """
    return bool(getattr(type(value), "escape", True))


def format_attr_value(key: str, value: Any, is_html: bool = False) -> str:
    """Format an HTML attribute with the given key and value.

    None has no text of its own, so it is left out, also inside of lists and
    dictionaries.

    Args:
        key (str): The key of the attribute.
        value (Any): The value of the attribute, can be a string or a dictionary.
    Returns:
        str: The formatted HTML attribute.
    """

    def _html_escape(value: Any) -> str:
        if is_html and is_escaped(value):
            return html.escape(str(value), False)
        return str(value)

    if value is None:
        formatted_value = ""
    elif isinstance(value, dict):
        formatted_value = ";".join(
            f"{dict_key}:{_html_escape(dict_value)}"
            for dict_key, dict_value in value.items()
            if dict_value is not None
        )
    elif isinstance(value, list):
        formatted_value = " ".join(
            _html_escape(item) for item in value if item is not None
        )
    elif isinstance(value, bool):
        if is_html and not key.startswith("hx"):
            # ARIA attributes are not boolean, so True is the keyword "true".
            if value and key.startswith(("aria-", "aria_")):
                formatted_value = "true"
            else:
                formatted_value = html.escape(key, False) if value else ""
        else:
            formatted_value = "true" if value else "false"
    else:
        formatted_value = _html_escape(value)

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
    aliases = _load_attrs_aliases()
    result: dict[str, str] = {}
    dataset_attrs = extract_dataset_attrs(attrs)
    raw_attrs = extract_raw_attrs(attrs)

    def add(name: str, value: Any, formatted_value: str) -> None:
        if not formatted_value and (
            value is None
            or value is False
            or name not in _EMPTY_GLOBAL_ATTRS
            and (html_name, name) not in _EMPTY_ELEMENT_ATTRS
        ):
            return
        check_attr_name(name)
        result[name] = " ".join(filter(None, (result.get(name), formatted_value)))

    for key, value in itertools.chain(attrs.items(), dataset_attrs.items()):
        if key in ("dataset", "attrs"):
            continue
        if key in aliases:
            alias = aliases[key]
        else:
            # A name with nothing else is not empty, "_" is what hyperscript uses.
            alias = key.strip("_").replace("_", "-") or key
        add(alias, value, format_attr_value(key, value, is_html=is_html))

    # Add raw attributes without underscore-to-dash conversion
    for key, value in raw_attrs.items():
        add(key, value, format_attr_value(key, value, is_html=is_html))

    if html_name == "input" and result.get("value") == "":
        if result.get("type", "").lower() not in _EMPTY_VALUE_INPUT_TYPES:
            del result["value"]

    return result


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
    if type(child) is ElementHTML:
        return html.escape(child, False)
    elif hasattr(child, "to_html"):
        return child.to_html()  # type: ignore
    elif hasattr(child, "__html__"):
        return str(child.__html__())
    elif is_escaped(child):
        return html.escape(str(child), False)
    else:
        return str(child)


def _extract_match(text: str | Any) -> int | str:
    if _IDENTIFIER_RE.fullmatch(text):
        return int(text[:-3])
    return str(text)


def extract_identifiers(text: str) -> list[str | int]:
    """Extract numbers from a string.

    Args:
        text (str): The string to extract numbers from.

    Returns:
        Iterable[int]: The extracted numbers.
    """
    parts = [_extract_match(match) for match in _EXTRACT_NUMBER_RE.split(text) if match]
    if any(isinstance(part, int) for part in parts):
        return parts
    else:
        return []


class FormatContext:
    """Format context helper for using f-strings in elements.

    Facilitates dynamic content formatting within Ludic elements using f-strings.

    This class addresses potential memory leaks when using f-strings directly in
    element generation. Employing the 'with' statement ensures proper cleanup of
    formatting context.

    It is possible to use f-strings in elements without the contextmanager,
    however, the contextmanager clears the context (cache) at the end of the block.
    So without this manager, you can have memory leaks in your app.

    It is recommended to wrap, for example, request context with this manager.

    Example usage:

        with FormatContext():
            dom = div(f"test {b('foo')} {i('bar')}")

        assert dom.to_html() == "<div>test <b>foo</b> <i>bar</i></div>"
    """

    _context: ContextVar[dict[int, Any]]

    def __init__(self, name: str) -> None:
        self._context = ContextVar(name)

    def get(self) -> dict[int, Any]:
        try:
            return self._context.get()
        except LookupError:
            return {}

    def append(self, obj: Any) -> str:
        """Store the given object in context memory and return the identifier.

        Args:
            obj (Any): The object to store in context memory.

        Returns:
            str: The identifier of the stored object.
        """
        random_id = secrets.randbits(256)

        try:
            cache = self._context.get()
            cache[random_id] = obj
            self._context.set(cache)
        except LookupError:
            self._context.set({random_id: obj})

        return f"{{{random_id}:id}}"

    def extract(self, *args: Any, WrapIn: type | None = None) -> tuple[Any, ...]:
        """Extract identifiers from the given arguments.

        Example:

            with FormatContext() as ctx:
                first = ctx.append("foo")
                second = ctx.append({"bar": "baz"})
                print(ctx.extract(f"test {first} {second}"))

            ["test ", "foo", " ", {"bar": "baz"}]

        Args:
            WrapIn
            args (Any): The arguments to extract identifiers from.

        Returns:
            Any: The extracted arguments.
        """
        arguments: list[Any] = []
        for arg in args:
            if isinstance(arg, str) and (parts := extract_identifiers(arg)):
                cache = self.get()
                extracted_args = (
                    cache.pop(part) if isinstance(part, int) else part
                    for part in parts
                    if not isinstance(part, int) or part in cache
                )
                if WrapIn is not None:
                    arguments.append(WrapIn(*extracted_args))
                else:
                    arguments.extend(extracted_args)
                self._context.set(cache)
            else:
                arguments.append(arg)
        return tuple(arguments)

    def clear(self) -> None:
        """Clear the context memory."""
        self._context.set({})

    def __enter__(self) -> "FormatContext":
        # Requests start with the same context, so they would also share the elements
        # of an f-string from the import of a module, and add their own to them.
        self._context.set({**self.get()})
        return self

    def __exit__(self, *_: Any) -> None:
        self.clear()
