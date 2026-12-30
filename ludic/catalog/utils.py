import re
import sys
from collections.abc import (
    Callable,
    ItemsView,
    Iterable,
    Iterator,
    Mapping,
    Sequence,
)
from string.templatelib import Template
from typing import Any
from urllib.parse import parse_qsl, quote, urlencode

from ludic.base import BaseElement

type NodesOrData[T, V] = (
    T
    | None
    | Mapping[str, V]
    | ItemsView[str, V]
    | Sequence[T | tuple[str, V] | None]
    | Iterator[T | tuple[str, V] | None]
)
"""Children of the type ``T``, a dictionary with values ``V``, or a list of pairs.

The list is here only once, because mypy cannot choose from two of them.
"""


def _is_node(item: Any) -> bool:
    if isinstance(item, list | tuple) and item:
        item = item[0]
    return item is None or isinstance(item, BaseElement | Template)


def read_pairs(
    children: Iterable[Any],
    create: Callable[[Any, Any], Iterable[Any]],
    example: str,
    takes_text: bool = False,
) -> tuple[Any, ...]:
    """Replace dictionaries and lists of pairs among the children with elements.

    Elements, also the ones in lists, stay as they are.
    """
    name = example.partition("(")[0]
    needed = f"{name}() needs a dictionary or a list of pairs, such as {example}"
    nodes: list[Any] = []
    for child in children:
        if type(child) is str and child.strip() and not takes_text:  # Not ``Safe``
            raise TypeError(f"{needed}, but it got the text {child!r}.")
        if isinstance(child, str | BaseElement | Template) or not isinstance(
            child, Iterable
        ):
            nodes.append(child)
            continue
        items = list(child.items() if isinstance(child, Mapping) else child)
        for item in items:
            if _is_node(item):
                nodes.append(item)
                continue
            if not isinstance(item, list | tuple) or len(item) != 2:
                what = type(item).__name__
                if isinstance(item, list | tuple):
                    what = f"{what} with {len(item)} items"
                raise TypeError(f"{needed}, but there is one {what} in the list.")
            nodes += create(*item)
    return tuple(nodes)


def attr_to_camel(name: str) -> str:
    """Convert an attribute name to camel case.

    Args:
        name (str): The attribute name.

    Returns:
        str: The attribute name in camel case.
    """
    return " ".join(value.title() for value in name.split("_"))


def get_heading(key: object) -> str:
    """Get the heading for a key of a dictionary: "First Name" for ``first_name``.

    A key that is not like a name in Python, such as "E-mail" or "VAT", stays as it is.
    """
    key = "" if key is None else str(key)  # Also a number from JSON or a database
    return attr_to_camel(key) if key.isidentifier() and key.islower() else key


def get_text(key: object) -> str:
    """Get the text for a name in Python: "First name" for ``first_name``."""
    text = get_heading(key)
    return text if text == key else text.capitalize()


def text_to_kebab(name: str) -> str:
    """Convert a text to kebab case.

    Args:
        name (str): The text.

    Returns:
        str: The text in kebab case.
    """
    return "-".join(value.lower() for value in name.split())


def remove_whitespaces(text: str) -> str:
    """Remove leading whitespaces from a text.

    Args:
        text (str): The text.

    Returns:
        str: The text without leading whitespaces.
    """
    if not text:
        return text

    by_line = text.splitlines()
    min_whitespaces = min(len(line) - len(line.lstrip()) for line in by_line if line)
    return "\n".join(line[min_whitespaces:].rstrip() for line in by_line).strip()


def add_line_numbers(text: str, apply_fun: Callable[[str], str] = str) -> str:
    """Add line number at the beginning of each line.

    Args:
        text (str): Content to append line number.
        apply_fun (Callable[[int], str]): Call this function on each number.

    Returns:
        str: Text with number appended to each line.
    """
    lines = text.splitlines()
    max_digits = len(str(len(lines)))

    return "\n".join(
        f"{apply_fun(f'{number + 1:>{max_digits}}   ')}{line}"
        for number, line in enumerate(lines)
    )


def get_query(url: object) -> list[tuple[str, str]]:
    """Get the parameters of an address, also the empty and the repeated ones."""
    query = str(url).partition("#")[0].partition("?")[2]
    return parse_qsl(query, keep_blank_values=True)


def change_query(url: object, **changes: str | int | None) -> str:
    """Get the address with other values of some parameters. ``None`` leaves one out.

    The result has no host, because the one in ``request.url`` comes from the client.
    """
    # Browsers leave these characters out, so "/<tab>/a.b" would be the host "a.b"
    text = re.sub(r"[\t\r\n]", "", str(url)).partition("#")[0].partition("?")[0]
    path = re.sub(r"^[\0- ]*([a-zA-Z][\w+.-]*:[/\\]*[^/\\]*)?", "", text)
    path = re.sub(r"^[/\\]+", "/", path)  # Two slashes would start another host
    path = re.sub(r"[^\w!$&'()*+,./:;=@~%-]", lambda x: quote(x[0]), path)
    query = [(key, value) for key, value in get_query(url) if key not in changes]
    query += [(key, str(x)) for key, x in changes.items() if x is not None]
    return f"{path}?{urlencode(query)}"


_checked_modules = 0


def load_used_components() -> None:
    """Load the whole catalog if the application has it under one name, before a page.

    Otherwise, the first page would be without the styles of components that are used
    only while it is rendered, and also without those that htmx adds to it later.
    """
    global _checked_modules
    if _checked_modules == len(sys.modules):
        return

    from ludic import catalog

    for module in list(sys.modules.values()):
        values = list(getattr(module, "__dict__", {}).values())
        if getattr(module, "__name__", "") != "ludic" and any(
            value is catalog for value in values
        ):
            from ludic.catalog import _names  # noqa: F401

            break
    _checked_modules = len(sys.modules)
