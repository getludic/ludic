"""The values of a theme as CSS variables.

The styles are the same for all themes, and a theme is a short list of values. The name
of a value is its path in the theme: ``theme.colors.primary`` is
``--ludic-colors-primary``, and ``theme.colors.primary.darken(1)`` is
``--ludic-colors-primary-darken-1``. The styles of an application can use these names
too, so they must not change.

The functions in ``styles`` get a copy of the theme. For Python, its values are the real
ones: they can be compared, cut or computed with. Only an f-string writes the name, and
so does the value of a property. :func:`write_styles` puts the real value back where a
variable does not work in CSS, so a mistake is not silent there.
"""

import re
from collections.abc import Mapping
from copy import copy
from dataclasses import fields, is_dataclass
from functools import lru_cache
from string.templatelib import Interpolation, Template
from typing import TYPE_CHECKING, Any, Final, Self, cast

from ludic.contexts import format_css_value

from .types import BaseSize, Color, Length, Size, SizeClamp

if TYPE_CHECKING:
    from .themes import Theme

PREFIX: Final = "--ludic-"
_START: Final = f"var({PREFIX}"
_NAME: Final = re.compile(
    rf"(?:calc\(var\({PREFIX}[\w-]+\) \* [\d.e+-]+\)|var\({PREFIX}[\w-]+\))"
)
# A variable is a whole value, so ``{color}80`` and ``-{size}`` would mean nothing. In a
# string or an address, it would be only a text.
_IS_PART: Final = re.compile(
    rf"[\w#%.-]{_NAME.pattern}|{_NAME.pattern}[\w%.-]|[\"'\\]|url\(", re.IGNORECASE
)
# They would be for the variable itself and not for the property
_KEYWORDS: Final = ("initial", "inherit", "unset", "revert", "revert-layer")
# There are no variables, because these are not styles of an element. Older browsers
# have none for the backdrop.
_WITHOUT_VARIABLES: Final = re.compile(
    r"@(?!media|supports|container|layer|scope|starting-style|(?:-webkit-)?keyframes)"
    r"|.*::backdrop",
    re.DOTALL,
)


def _get_parts(value: Any) -> Mapping[Any, Any] | None:
    """Get the values inside of a dataclass or a collection, None for other types."""
    if is_dataclass(value):
        parts = {x.name: getattr(value, x.name, None) for x in fields(value)}
        return parts | getattr(value, "__dict__", {})  # Also what is not a field
    if type(value) in (list, tuple):
        return dict(enumerate(value))
    return value if type(value) is dict else None


def get_key(value: Any) -> Any:
    """Get what makes a theme or its part different from others.

    The operator ``==`` is not enough: themes can be equal when only their names are,
    and a ``ColorRange`` is equal to another one with different variants. The key does
    not change with the theme.
    """
    if (parts := _get_parts(value)) is not None:
        return type(value), [(name, get_key(part)) for name, part in parts.items()]
    return type(value), value, getattr(value, "__dict__", None)


class Variables(dict[str, str]):
    """The texts of the values of a theme by their names."""

    def __init__(self) -> None:
        super().__init__()
        self.texts: dict[str, str] = {}
        """What to write instead of a variable where it does not work."""

    def add(self, name: str, value: Any) -> Any:
        """Give the value a name, or return it as it is if it cannot have one."""
        text = str.__str__(value) if isinstance(value, str) else str(value)
        text = self.write_values(text)
        if (
            not text.strip()
            or "!" in text
            or text.strip().lower() in _KEYWORDS
            or format_css_value(PREFIX, text) != text
            # Two values can have the same name, as ``a_b`` and ``a.b``
            or self.setdefault(name, text) != text
        ):
            return value
        css = f"{_START}{name})"
        self.texts[css] = text
        return _name_value(value, name, css, self)

    def write_values(self, text: str) -> str:
        """Write the values instead of the names in a text."""
        if _START not in text:
            return text
        css = _NAME.sub(lambda match: self.texts.get(match[0], match[0]), text)
        return css if type(text) is str else cast(Any, type(text))(css)


class _Variable:
    """A value of a theme with a name, which it has only in CSS."""

    _name: str
    _css: str | None = None
    """What to write. A value that was computed from another one has nothing."""
    _variables: Variables

    def __format__(self, spec: str) -> str:
        return super().__format__(spec) if spec or self._css is None else self._css

    def __str__(self) -> str:
        # Python can still compute with the text, and an f-string writes the name
        return self if isinstance(self, str) else super().__str__()

    def _derive(self, name: str, value: Any) -> Any:
        if self._css is None:
            return value
        return self._variables.add(f"{self._name}-{_get_slug(name)}", value)


class _ColorVariable(_Variable, Color):
    def darken(self, shift: int = 1) -> Self:
        return cast(Self, self._derive(f"darken-{shift}", super().darken(shift)))

    def lighten(self, shift: int = 1) -> Self:
        return cast(Self, self._derive(f"lighten-{shift}", super().lighten(shift)))

    def readable(self) -> Self:
        return cast(Self, self._derive("readable", super().readable()))

    @property
    def text(self) -> Color:
        return cast(Color, self._derive("text", super().text))


class _SizeVariable(_Variable, BaseSize):
    _factor: float = 1

    def _is_exact(self) -> bool:
        """Check that CSS has the same number as Python, where it is not rounded."""
        if isinstance(self, Length):
            return self._css is not None
        values = vars(self)
        digits = 0 if {"px", "ch"} & {str(x) for x in values.values()} else 2
        numbers = (x for x in values.values() if isinstance(x, float))
        return self._css is not None and all(round(x, digits) == x for x in numbers)

    def __mul__(self, factor: Any) -> Self:
        size: Any = super().__mul__(factor)
        if not self._is_exact() or not isinstance(factor, int | float):
            return cast(Self, size)
        factor *= self._factor
        # Not a variable of its own, so that a part of a page can change the size with
        # ``--ludic-sizes-m``, as ``compact=True`` does
        css = f"calc({_START}{self._name}) * {factor:.6g})"
        self._variables.texts[css] = str.__str__(size)
        size = _name_value(size, self._name, css, self._variables)
        size._factor = factor
        return cast(Self, size)


@lru_cache
def _get_class(cls: Any) -> type | None:
    """Get the class for values of this class, which is a subclass of it."""
    if issubclass(cls, _Variable):
        return cast(type, cls)
    mixin: type[_Variable] | None = None
    if issubclass(cls, Color):
        mixin = _ColorVariable
    elif cls in (Size, SizeClamp, Length):
        mixin = _SizeVariable
    elif cls in (str, int, float) or issubclass(cls, BaseSize):
        mixin = _Variable
    return mixin and type(cls.__name__, (mixin, cls), {})


def _name_value(value: Any, name: str, css: str, variables: Variables) -> Any:
    cls: Any = type(value)
    cls = _get_class(cls)
    base: Any = next(base for base in (str, int, float) if isinstance(value, base))
    result = base.__new__(cls, value)
    vars(result).update(
        vars(value) if hasattr(value, "__dict__") else {},
        _name=name,
        _css=css,
        _variables=variables,
    )
    return result


def _get_slug(name: Any) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "-", str(name)).strip("-")


def _name_parts(value: Any, path: str, variables: Variables) -> Any:
    """Copy the theme or its part with values that have names."""
    cls: Any = type(value)
    if (parts := _get_parts(value)) is None:
        return value if _get_class(cls) is None else variables.add(path, value)
    result = copy(value)
    for key, part in parts.items():
        name = _get_slug(key)
        if not path and key in ("name", "look", "styles", "_light_styles"):
            continue
        new = _name_parts(part, f"{path}-{name}" if path else name, variables)
        if isinstance(result, dict | list):
            result[key] = new
        elif not isinstance(result, tuple):
            try:
                object.__setattr__(result, key, new)
            except AttributeError:  # A property that computes it
                pass
            if hasattr(result, "__dict__"):  # Also if it comes from another value
                vars(result)[key] = new
    return result


def name_values(theme: Theme) -> tuple[Theme, Variables]:
    """Get a copy of the theme for the functions in ``styles``, and its variables."""
    variables = Variables()
    result = _name_parts(theme, "", variables)
    vars(result)["_variables"] = variables
    return result, variables


def name_value(theme: Theme, name: str, value: Any) -> Any:
    """Give a name to a value that a function in ``styles`` chose with an ``if``.

    The rule is the same for all themes then.
    """
    variables: Variables | None = vars(theme).get("_variables")
    return value if variables is None else variables.add(name, value)


class _CSS(str):
    """The CSS of a t-string, which is formatted already."""

    escape = False


def _write_names(template: Template) -> Template:
    """Write the names into a t-string."""
    parts: list[Any] = []
    for part in template:
        if isinstance(part, Interpolation) and not part.format_spec:
            value = part.value
            if isinstance(value, Template):
                part = Interpolation(_write_names(value), "", part.conversion)
            elif isinstance(value, _Variable) and value._css and not part.conversion:
                part = Interpolation(value._css)
        parts.append(part)
    return Template(*parts)


def _write_value(name: Any, value: Any, has_variables: bool) -> Any:
    if isinstance(value, _Variable):
        if has_variables and value._css:
            return value._css
        return str.__str__(value) if isinstance(value, str) else str(value)
    if isinstance(value, Template):
        return _CSS(format_css_value(name, _write_names(value)))
    return value


def write_styles(
    styles: Mapping[Any, Any],
    variables: Variables,
    has_variables: bool = True,
) -> dict[Any, Any]:
    """Write the values of the copied theme into the styles of a component.

    Args:
        styles: The styles or a part of them.
        variables: The variables of the theme.
        has_variables: Whether variables work in this part.
    """
    result: dict[Any, Any] = {}
    for key, value in styles.items():
        name = key
        if type(key) is tuple:
            name = tuple(variables.write_values(part) for part in key)
        elif isinstance(key, str):
            name = variables.write_values(key)
        if isinstance(value, Mapping):
            names = [*map(str, name if type(name) is tuple else (name,))]
            result[name] = write_styles(
                value,
                variables,
                has_variables and not any(map(_WITHOUT_VARIABLES.match, names)),
            )
        else:
            css = _write_value(name, value, has_variables)
            if isinstance(css, str) and _START in css:
                if not has_variables or _IS_PART.search(css):
                    css = variables.write_values(css)
            result[name] = css
    return result
