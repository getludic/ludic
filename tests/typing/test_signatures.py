"""The typed ``__init__`` methods must match the declared children and attributes.

Type checkers without plugins, such as ty and pyright, check only what ``__init__``
says, so a wrong or a missing signature would hide mistakes from them.
"""

import inspect
import pkgutil
from collections.abc import Iterator
from importlib import import_module
from typing import Any, TypeVar, Unpack, get_args, get_origin

import pytest

import ludic.catalog
from ludic.attrs import AttrText
from ludic.base import BaseElement
from ludic.elements import ElementStrict
from ludic.types import Nested, NoChildren

MODULES = [
    "ludic.components",
    "ludic.html",
    *(
        f"ludic.catalog.{module.name}"
        for module in pkgutil.iter_modules(ludic.catalog.__path__)
    ),
]


def typed_elements() -> Iterator[tuple[type[BaseElement], type, tuple[object, ...]]]:
    """Find the classes which say what their children and attributes are."""
    for name in MODULES:
        for cls in vars(import_module(name)).values():
            if not inspect.isclass(cls) or cls.__module__ != name:
                continue
            for generic in vars(cls).get("__orig_bases__", ()):
                base, args = get_origin(generic), get_args(generic)
                if (
                    issubclass(cls, BaseElement)
                    and inspect.isclass(base)
                    and issubclass(base, BaseElement)
                    and not isinstance(args[-1], TypeVar)
                ):
                    yield cls, base, args


@pytest.mark.parametrize(
    ("cls", "base", "args"),
    [pytest.param(*item, id=item[0].__qualname__) for item in typed_elements()],
)
def test_init_matches_declaration(
    cls: type[BaseElement], base: type, args: tuple[object, ...]
) -> None:
    assert "__init__" in vars(cls), "add a typed __init__, see ludic.html.div"

    *children, attrs = args
    parameters = inspect.signature(cls.__init__).parameters
    assert list(parameters) == ["self", "children", "attrs"]

    annotation = parameters["children"].annotation
    if issubclass(base, ElementStrict):  # *children: *tuple[...]
        assert annotation.__unpacked__
        assert get_args(annotation) == tuple(children)
    else:
        (child,) = children
        nested: Any = Nested
        assert annotation == (child if child is NoChildren else nested[child])

    annotation = parameters["attrs"].annotation
    assert get_origin(annotation) is Unpack
    # The generic form of the same TypedDict also accepts t-strings.
    module = import_module(getattr(attrs, "__module__", "ludic.attrs"))
    generic = getattr(module, f"{getattr(attrs, '__name__', '')}Of", None)
    expected = generic[AttrText] if generic else attrs
    assert get_args(annotation) == (expected,)


def test_signatures_are_found() -> None:
    names = {cls.__name__ for cls, _, _ in typed_elements()}
    assert {"div", "html", "Block", "Link", "InputField", "Table"} <= names
