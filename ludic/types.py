from collections.abc import Iterable, Iterator, Mapping, Sequence
from decimal import Decimal
from string.templatelib import Template
from typing import Never, Self, TypeAlias, TypedDict, TypeVar, TypeVarTuple

from .attrs import Attrs, NoAttrs, URLType
from .base import BaseElement
from .format import format_attr_value
from .styles import CSSProperties, GlobalStyles


class Safe(str):
    """Marker for a string that is safe to use as is without HTML escaping.

    That means the content of the string is not escaped when rendered.

    Usage:

        >>> div(Safe("Hello <b>World!</b>")).to_html()
        '<div>Hello <b>World!</b></div>'

    The string also implements the ``__html__`` protocol, so libraries such as
    Jinja2, Django and MarkupSafe treat it as trusted markup too.
    """

    escape = False

    def __new__(cls, text: object = "") -> Self:
        if isinstance(text, Template):
            # Its str() is not HTML and has the values as they are.
            raise TypeError(
                f"{cls.__name__} cannot have a t-string, because its values would not "
                "be escaped. Pass the t-string itself."
            )
        return super().__new__(cls, "" if text is None else text)

    def __html__(self) -> str:
        return str(self)


class JavaScript(Safe):
    """Marker for a JavaScript string.

    The content of this string is not escaped when rendered.

    Usage:

        js = JavaScript("alert('Hello World!')")

    Never put a value into it, only into a t-string, as in ``t"greet({name})"``.

    It takes the same as an event and writes it in the same way: a list has pieces of
    code, ``None`` is empty, and values in a t-string are data. So a component can mark
    the handler of its caller with ``JavaScript(self.attrs["on_click"])``.
    """

    is_javascript = True

    def __new__(cls, text: object = "") -> Self:
        return super().__new__(cls, format_attr_value("onclick", text))


JSONType = (
    Mapping[str, "JSONType"] | Iterable["JSONType"] | str | int | float | bool | None
)
Headers = Mapping[str, JSONType]
HXHeaders = TypedDict(
    "HXHeaders",
    {
        "HX-Location": JSONType,
        "HX-Push-Url": URLType | bool,
        "HX-Redirect": str,
        "HX-Refresh": bool,
        "HX-Replace-Url": URLType,
        "HX-Reswap": str,
        "HX-Retarget": str,
        "HX-Reselect": str,
        "HX-Trigger": JSONType,
        "HX-Trigger-After-Settle": JSONType,
        "HX-Trigger-After-Swap": JSONType,
    },
    total=False,
)

NoChildren: TypeAlias = Never
"""Type alias for elements that are not allowed to have children."""

PrimitiveChildren: TypeAlias = str | bool | int | float | Decimal
"""Type alias for elements that are allowed to have only primitive children.

Primitive children are ``str``, ``bool``, ``int``, ``float`` and ``Decimal``.
"""

ComplexChildren: TypeAlias = BaseElement
"""Type alias for elements that are allowed to have only non-primitive children."""

AnyChildren: TypeAlias = PrimitiveChildren | ComplexChildren | Safe | Template
"""Type alias for elements that are allowed to have any children.

A t-string (``Template``) is accepted because it can mix text with elements.
The element splits it into its parts when it is created, so ``children``
never contains the ``Template`` itself.
"""

type Nested[T] = (
    T
    | Sequence[T | Sequence[T] | Iterator[T]]
    | Iterator[T | Sequence[T] | Iterator[T]]
)
"""One child, or a list, a tuple, a generator or another iterator of them.

The items can be lists, tuples or generators too, such as pairs of ``dt`` and ``dd``.
It is not recursive, because a ``str`` is a sequence of ``str``, so ``ul("x")``
would be accepted.

The element replaces a list with its items when it is created. This is not ``Iterable``,
because every element is iterable, so ``title(b())`` would be accepted too.

Elements take ``Nested[AnyChildren | None]``, where ``None`` leaves a child out. It
stays in ``self.children``, so that the others keep their positions. That is why a
component of an application does not take ``None``, unless its ``__init__`` says so.
"""

TChildren = TypeVar("TChildren", bound=AnyChildren, covariant=True)
"""Type variable for elements representing type of children (the type of *args).

See also: :class:`ludic.types.Component`.
"""

TChildrenArgs = TypeVarTuple("TChildrenArgs")
"""Type variable for strict elements representing type of children (the type of *args).

See also: :class:`ludic.types.ComponentStrict`.
"""

TAttrs = TypeVar("TAttrs", bound=Attrs | NoAttrs, covariant=True)
"""Type variable for elements representing type of attributes (the type of **kwargs)."""


__all__ = (
    "AnyChildren",
    "ComplexChildren",
    "CSSProperties",
    "GlobalStyles",
    "Headers",
    "HXHeaders",
    "URLType",
    "JavaScript",
    "Nested",
    "NoChildren",
    "PrimitiveChildren",
    "Safe",
    "TAttrs",
    "TChildren",
    "TChildrenArgs",
)
