"""The typed ``__init__`` methods must match the declared children and attributes.

Type checkers without plugins, such as ty and pyright, check only what ``__init__``
says, so a wrong or a missing signature would hide mistakes from them.
"""

import inspect
import pkgutil
from collections.abc import Iterator
from importlib import import_module
from typing import Any, TypeVar, Unpack, get_args, get_origin, get_type_hints

import pytest

import ludic.catalog
from ludic.attrs import AttrText
from ludic.base import BaseElement
from ludic.catalog.tables import TableHead, TableRow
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
        child: Any = children[0]
        nested: Any = Nested
        # An empty cell keeps the others in their columns, so None is not left out.
        is_row = cls in (TableRow, TableHead)
        expected = child if child is NoChildren else nested[child | None]
        assert annotation == (nested[child] if is_row else expected)

    annotation = parameters["attrs"].annotation
    assert get_origin(annotation) is Unpack
    # The generic form of the same TypedDict also accepts t-strings and None.
    module = import_module(getattr(attrs, "__module__", "ludic.attrs"))
    generic = getattr(module, f"_{getattr(attrs, '__name__', '')}", None)
    if generic is None:
        assert not getattr(attrs, "__optional_keys__", ()), (
            "None has to leave an attribute out"
        )
        assert get_args(annotation) == (attrs,)
    else:
        args = (AttrText, None)[-len(generic.__type_params__) :]
        assert get_args(annotation) == (generic[*args],)


def test_every_optional_attribute_accepts_none() -> None:
    specs: set[Any] = {
        get_args(inspect.signature(cls.__init__).parameters["attrs"].annotation)[0]
        for cls, _, _ in typed_elements()
    }
    for spec in specs:
        origin = get_origin(spec) or spec
        for key, hint in get_type_hints(origin).items():
            names = [getattr(arg, "__name__", "") for arg in get_args(hint)]
            is_optional = key in origin.__optional_keys__
            assert ("N" in names) is is_optional, f"{origin.__name__}.{key}"


def test_signatures_are_found() -> None:
    names = {cls.__name__ for cls, _, _ in typed_elements()}
    assert {"div", "html", "Block", "Link", "InputField", "Table"} <= names
