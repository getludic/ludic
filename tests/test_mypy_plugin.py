"""What mypy reports for a mapping unpacked with ``**`` into an element.

The expected errors are in a comment at the end of each line, separated by ``&&`` and
without the common beginning ``Argument N to "x" has incompatible type``.
"""

import re
from pathlib import Path

from mypy import api

CODE = """\
from collections.abc import Mapping
from typing import Any, Self, override

from ludic.attrs import Attrs, GlobalAttrs, InputAttrs
from ludic.catalog.forms import InputField
from ludic.catalog.typography import Link
from ludic.components import Component, ComponentStrict
from ludic.html import div, input, style
from ludic.web import Endpoint

strings: dict[str, str] = {}
integers: dict[str, int] = {}
anything: dict[str, Any] = {}
mapping: Mapping[str, str] = {}
attrs: GlobalAttrs = {}
words = ("a", "b")


class CardAttrs(Attrs, total=False):
    heading: str
    text: str


class Card(Component[str, CardAttrs]):
    @override
    def render(self) -> div:
        return div()


class ItemAttrs(Attrs):
    id: str
    count: int


class Item(Endpoint[ItemAttrs]):
    @classmethod
    def get(cls) -> Self:
        return cls(**anything)

    @override
    def render(self) -> div:
        return div()


class Pair(ComponentStrict[str, str, InputAttrs]):
    @override
    def render(self) -> div:
        return div()


# Valid code
input(**anything)
input(**{})
div(*words, style={"color": "red"}, attrs={"x": "y"}, **anything)
InputField(name="x", **attrs, **anything)
Card(**strings)
Card("x", heading="x", **mapping)

# One error for each mapping
input(**strings)  # "**dict[str, str]"; declare it as "InputAttrs", or as "GlobalAttrs" if all its attributes are global
div(*words, **mapping)  # "**Mapping[str, str]"; declare it as "GlobalAttrs"
input(**({"aria_invalid": "true"} if words else {}))  # "**dict[str, str]"; declare it as "InputAttrs", or as "GlobalAttrs" if all its attributes are global, or leave an attribute out with None: aria_invalid="true" if ... else None
div(**(words and {"hx-x": "a", "title": "a b"} or {}))  # "**dict[str, str]"; declare it as "GlobalAttrs", or leave an attribute out with None: title=... if ... else None
Item(**({"id": "x"} if words else {}))  # "**dict[str, str]"; declare it as "ItemAttrs"
Card(**integers)  # "**dict[str, int]"; declare it as "CardAttrs"
Pair("a", "b", **strings)  # "**dict[str, str]"; declare it as "InputAttrs", or as "GlobalAttrs" if all its attributes are global
Item(**strings)  # "**dict[str, str]"; declare it as "ItemAttrs"
Link("x", **integers)  # "**dict[str, int]"; declare it as "LinkAttrs", or as "GlobalAttrs" if all its attributes are global
input(**attrs, **integers)  # "**dict[str, int]"; declare it as "InputAttrs", or as "GlobalAttrs" if all its attributes are global
input(
    name="x",
    **strings,  # type: ignore[arg-type]
)

# Names with data_ have the values of dataset
div(data_id=1, data_name="x", data_none=None)
input(data_id=1, **attrs)
div(data_id=[1])  # "list[int]"; expected "str | Template | int | bool | float | None"
div(hx_on_click="x", hx_on__load=t"{1}", hx_on_blur=None)
div(hx_on_click=1)  # "int"; expected "str | Template | None"
input(data_id=1, id=1)  # "int"; expected "str | Template | None"
div(data_id=1, **integers)  # "**dict[str, int]"; declare it as "GlobalAttrs"

# The rest of the call is still checked
div(id=1, **strings)  # "int"; expected "str | Template | None" && "**dict[str, str]"; declare it as "GlobalAttrs"
div(style={"color": "red"}, **strings, **integers)  # "**dict[str, str]"; declare it as "GlobalAttrs" && "**dict[str, int]"; declare it as "GlobalAttrs"
# The type of the theme is a type variable, so mypy reports it itself
style({}, **strings)  # "**dict[str, str]"; expected "Theme | None" && "**dict[str, str]"; declare it as "StyleAttrs"


def function() -> None:
    class Local(Component[str, ItemAttrs]):
        @override
        def render(self) -> div:
            return div()

    Local(**strings)  # "**dict[str, str]"; declare it as "ItemAttrs"
"""  # noqa: E501

ERROR = re.compile(
    r":(\d+): error: Argument \S+ to \"\w+\" has incompatible type (.+)  \[arg-type\]$"
)


def test_unpacked_mapping_is_reported_once(tmp_path: Path) -> None:
    config = tmp_path / "mypy.ini"
    config.write_text("[mypy]\nstrict = True\nplugins = ludic.mypy_plugin\n")
    module = tmp_path / "example.py"
    module.write_text(CODE, "utf-8")

    expected = [
        (number, error)
        for number, line in enumerate(CODE.splitlines(), 1)
        if '  # "' in line
        for error in line.split("  # ", 1)[1].split(" && ")
    ]

    output, errors, _ = api.run(
        [
            *("--config-file", str(config), "--cache-dir", str(tmp_path / "cache")),
            str(module),
        ]
    )
    assert not errors
    *lines, _summary = output.splitlines()
    matches = [ERROR.search(line) for line in lines]
    assert all(matches), output
    found = [(int(match[1]), match[2]) for match in matches if match]
    assert sorted(found) == sorted(expected)
