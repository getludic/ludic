import html
import inspect
import itertools
import re
from collections.abc import Mapping
from functools import lru_cache
from string.templatelib import Interpolation
from string.templatelib import Template as Template
from typing import Any, Final, get_type_hints

# Characters that end an attribute name or are not allowed in one.
_INVALID_ATTR_NAME_RE: Final[re.Pattern[str]] = re.compile(r"[\s\x00-\x1f\x7f\"'<>/=]")

# Attributes that take a keyword but have a default state when written without a value.
# Their own name is not a valid keyword, so True renders the keyword of that state.
_TRUE_KEYWORDS: Final[Mapping[str, str]] = {"popover": "auto"}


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


def format_attr_value(key: str, value: Any, is_html: bool = False) -> str:
    """Format an HTML attribute with the given key and value.

    Args:
        key (str): The key of the attribute.
        value (Any): The value of the attribute, can be a string or a dictionary.
    Returns:
        str: The formatted HTML attribute.
    """

    def _html_escape(value: Any) -> str:
        if is_html and getattr(value, "escape", True):
            return html.escape(str(value), False)
        return str(value)

    if isinstance(value, dict):
        formatted_value = ";".join(
            f"{dict_key}:{_html_escape(dict_value)}"
            for dict_key, dict_value in value.items()
        )
    elif isinstance(value, list):
        formatted_value = " ".join(map(_html_escape, value))
    elif isinstance(value, bool):
        if is_html and not key.startswith("hx"):
            keyword = _TRUE_KEYWORDS.get(key, key)
            formatted_value = html.escape(keyword, False) if value else ""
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
        ValueError: If the name contains a character not allowed in a name.
    """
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


def format_attrs(attrs: Mapping[str, Any], is_html: bool = False) -> dict[str, Any]:
    """Format the given attributes.

        attrs = {"name": "John", "class_": "person", "is_adult": True}

    The result will be:

        >>> format_attrs(attrs)
        >>> {"name": "John", "class": "person"}

    Args:
        attrs (Mapping[str, Any]): The attributes to format.

    Returns:
        Mapping[str, Any]: The formatted attributes.
    """
    aliases = _load_attrs_aliases()
    result: dict[str, str] = {}
    dataset_attrs = extract_dataset_attrs(attrs)
    raw_attrs = extract_raw_attrs(attrs)

    for key, value in itertools.chain(attrs.items(), dataset_attrs.items()):
        if key in ("dataset", "attrs"):
            continue
        if key in aliases:
            alias = aliases[key]
        else:
            alias = key.strip("_").replace("_", "-")
        # The value of a boolean attribute is its name as it appears in the HTML,
        # except for the ones in _TRUE_KEYWORDS.
        if formatted_value := format_attr_value(alias, value, is_html=is_html):
            check_attr_name(alias)

            if alias in result:
                result[alias] += " " + formatted_value
            else:
                result[alias] = formatted_value

    # Add raw attributes without underscore-to-dash conversion
    for key, value in raw_attrs.items():
        if formatted_value := format_attr_value(key, value, is_html=is_html):
            check_attr_name(key)
            if key in result:
                result[key] += " " + formatted_value
            else:
                result[key] = formatted_value

    return result


def format_element(child: Any) -> str:
    """Default HTML formatter.

    Elements are rendered. Objects implementing the ``__html__`` protocol, such
    as ``markupsafe.Markup``, are trusted markup and written as they are.
    Everything else is escaped.

    Args:
        child (AnyChild): The HTML element or text to format.
    """
    if hasattr(child, "to_html"):
        return child.to_html()  # type: ignore[no-any-return]
    elif hasattr(child, "__html__"):
        return str(child.__html__())
    elif getattr(child, "escape", True):
        return html.escape(str(child), False)
    else:
        return str(child)


def process_template(template: Any, wrap_in: type | None = None) -> tuple[Any, ...]:
    """Process a t-string template into a tuple of children.

    This function processes Python 3.14 t-string Template objects, extracting
    both static string parts and dynamic interpolated values. This replaces the
    old FormatContext system.

    Example usage:

        dom = div(t"test {b('foo')} {i('bar')}")
        # Internally processes to: div("test ", b('foo'), " ", i('bar'))

    Args:
        template: The Template object from a t-string literal.
        wrap_in: Optional element type to wrap the processed parts in.

    Returns:
        tuple[Any, ...]: A tuple of children elements and strings.
    """
    # Template objects are iterable, yielding str or Interpolation objects
    parts: list[Any] = []
    for part in template:
        if isinstance(part, str):
            # Static string part
            if part:  # Only add non-empty strings
                parts.append(part)
        elif isinstance(part, Interpolation):
            # Dynamic interpolated value
            value = part.value
            parts.append(value)
        else:
            # Fallback for unexpected types
            parts.append(part)

    if wrap_in is not None:
        return (wrap_in(*parts),)

    return tuple(parts)
