"""Functions which run once and keep the static parts of their HTML.

The function runs with slots instead of the values and the renderer writes the tree
to a list. What is between the slots never changes, so later calls only fill them.

A wrong guess would be wrong HTML, so nothing is guessed: the HTML is kept separately
for each combination of types of the values, a slot raises an error when the function
does more than place it, and everything unclear is rendered the normal way.
"""

import dis
import gc
import inspect
import os
import sys
from collections.abc import Callable, Iterator, Sequence
from contextvars import ContextVar
from datetime import date
from functools import lru_cache, wraps
from operator import itemgetter
from string.templatelib import Template
from types import CodeType, FrameType, FunctionType, ModuleType, NoneType
from typing import Any, Final, NoReturn, Self, cast

from . import base, format
from .base import WRITERS, BaseElement, Context, write_element
from .components import BaseComponent
from .format import escape
from .styles.themes import get_default_theme
from .types import JavaScript, Safe

MAX_PLANS: Final = 128
"""How many variants of its HTML a function keeps, the others are rendered normally."""

_TEXT_TYPES: Final = frozenset({str, Safe, JavaScript})
_SCALAR_TYPES: Final = _TEXT_TYPES | {int, float, bool, NoneType}

_SPECIAL_METHODS: Final = [
    f"__{name}__"
    for name in (
        "add radd sub rsub mul rmul truediv rtruediv floordiv rfloordiv mod rmod "
        "divmod rdivmod pow rpow and rand or ror xor rxor lshift rlshift rshift "
        "rrshift neg pos abs invert int float index round trunc floor ceil len iter "
        "contains getitem eq ne lt le gt ge hash repr format bytes html dir reduce "
        "reduce_ex"
    ).split()
]

# Marks a slot in an attribute, whose text the renderer joins with other text. It is
# searched only in static HTML, and it is random, so nobody else can write it there.
_TOKEN: Final = os.urandom(16).hex()

_SLOT_NAME: Final = "slot of the parameter "

# These functions tell a slot from a value, and a slot cannot raise an error in them.
_UNSAFE_FUNCTIONS: Final = frozenset({"type", "id", "issubclass"})

# Reading the context there is a part of rendering and does not depend on its content.
_CONTEXT_MODULES: Final = frozenset(
    {"ludic.base", "ludic.components", "ludic.styles.themes", __name__}
)
# The code there was checked to treat slots like values, see ``_find_unsafe``.
_CHECKED_MODULES: Final = _CONTEXT_MODULES | {
    "ludic.elements",
    "ludic.format",
    "ludic.html",
}

type _Segment = tuple[_Text, int | None, Context]
"""Text, the index of the element which goes after it, and its context."""


def _quote(text: str) -> str:
    return escape(text).replace('"', "&quot;")


def _quote_safe(text: str) -> str:
    return str(text).replace('"', "&quot;")


class _Trace(list[Any]):
    """The list that the renderer writes to while a function runs with slots."""

    def __init__(self, function: _Function) -> None:
        super().__init__()
        self.function = function
        self.error: TypeError | None = None
        self.uses_theme = False
        self.is_exact = True
        self.element_count = 0

    def refuse(self, problem: str, advice: str) -> TypeError:
        """Remember the first error, so that the function cannot hide it."""
        error = TypeError(
            f"{self.function.name}() is pre-rendered, {problem}. {advice}"
        )
        self.error = self.error or error
        return error

    def watch(self, frame: FrameType, event: str, arg: Any) -> None:
        """Find what a slot cannot, called by Python for every call of a function."""
        if self.error:
            return
        if event == "c_call":
            if _is_changing(arg):
                self.refuse(
                    f"but it calls {arg.__qualname__}(), "
                    "and the result would never change again",
                    "Call it outside and pass the result as a parameter.",
                )
        elif event == "call":
            self._watch_call(frame)

    def _watch_call(self, frame: FrameType) -> None:
        code = frame.f_code
        module = frame.f_globals.get("__name__")
        if code in _THEME_CODES:
            self.uses_theme = True
        elif code is _CONTEXT_CODE:
            caller = frame.f_back
            if caller and caller.f_globals.get("__name__") not in _CONTEXT_MODULES:
                self.refuse(
                    f"but {caller.f_code.co_qualname}() reads the context, "
                    "which can be different for every page",
                    "Pass what it needs as a parameter.",
                )
        elif module == "ludic.styles.collect":
            self.refuse(
                "but it contains the styles of the loaded components, "
                "which change when another one is imported",
                "Put the head of the page outside of it.",
            )
        elif module not in _CHECKED_MODULES and (unsafe := _find_unsafe(code)):
            # ".0" is the iterator of a generator expression, which was checked together
            # with the function around it.
            variables = [value for key, value in frame.f_locals.items() if key != ".0"]
            if _reaches_slot(variables):
                self.refuse(
                    f"but {code.co_qualname}() uses {unsafe}, "
                    "which could treat a parameter differently than its value",
                    "Do this outside and pass the result as a parameter.",
                )


_THEME_CODES: Final = {
    cast(Any, BaseComponent.theme).fget.__code__,
    get_default_theme.__code__,
}
_CONTEXT_CODE: Final = cast(Any, BaseElement.context).fget.__code__


def _is_changing(function: Any) -> bool:
    """Check if the built-in function gives a different result every time."""
    owner = getattr(function, "__self__", None)
    if isinstance(owner, ModuleType):
        return owner.__name__ == "time" or function.__name__ == "urandom"
    if isinstance(owner, type):
        return issubclass(owner, date) and function.__name__ in _CLOCK_METHODS
    # Every random generator has getrandbits. Importing a module can call seed.
    return isinstance(owner, ContextVar) or (
        hasattr(type(owner), "getrandbits") and function.__name__ != "seed"
    )


_CLOCK_METHODS: Final = frozenset({"now", "today", "utcnow"})


@lru_cache(maxsize=1024)
def _find_unsafe(code: CodeType) -> str | None:
    """Find an operation which cannot be caught by the methods of a slot.

    ``is`` with None, True or False is fine, because these are never in a slot. An
    ``except`` could catch an error which a slot causes and a value does not.
    """
    previous: Any = None
    for instruction in dis.get_instructions(code):
        name, line = instruction.opname, instruction.line_number
        if name == "IS_OP":
            is_constant = previous.opname.startswith("LOAD_CONST")
            if not is_constant or not isinstance(previous.argval, bool | NoneType):
                return f"'is' on line {line}"
        elif name == "PUSH_EXC_INFO":
            return f"'try' or 'with' on line {line}"
        elif name in ("LOAD_GLOBAL", "LOAD_NAME"):
            if instruction.argval in _UNSAFE_FUNCTIONS:
                return f"{instruction.argval}() on line {line}"
        previous = instruction
    for constant in code.co_consts:
        if isinstance(constant, CodeType) and (unsafe := _find_unsafe(constant)):
            return unsafe
    return None


def _reaches_slot(values: list[Any]) -> bool:
    """Check if a slot can be reached from the values, ``True`` if it is not clear."""
    stack = values
    seen: set[int] = set()
    while stack:
        value = stack.pop()
        cls = type(value)  # isinstance would ask a slot for the type of its value
        if cls in _SCALAR_TYPES or id(value) in seen:
            continue
        seen.add(id(value))
        if issubclass(cls, _Slot) or len(seen) > 100_000:
            return True
        if cls is FunctionType:  # Its global variables are not of interest
            stack += [value.__closure__, value.__defaults__, value.__kwdefaults__]
        elif not issubclass(cls, type | ModuleType | CodeType):
            stack += gc.get_referents(value)
    return False


class _Slot:
    """Stands for the value of a parameter while the function runs.

    It tells the type and the truth of the value, because the HTML is kept separately
    for each of them. Anything else that looks at the value raises an error.
    """

    __slots__ = ("_slot",)
    _slot: tuple[_Trace, int, type[Any], bool]

    def __init__(
        self, trace: _Trace, index: int, cls: type[Any], is_true: bool
    ) -> None:
        object.__setattr__(self, "_slot", (trace, index, cls, is_true))

    def __getattribute__(self, name: str) -> Any:
        cls = _get_slot(self)[2]
        if name == "__class__" and cls is not _Prerendered:
            return cls
        # Elements have attributes which only their instances know about.
        if name == "escape" or cls in _SCALAR_TYPES and not hasattr(cls, name):
            return getattr(cls, name)
        _refuse_slot(self, name)

    def __setattr__(self, name: str, value: Any) -> None:
        _refuse_slot(self, name)

    def __bool__(self) -> bool:
        _, _, cls, is_true = _get_slot(self)
        if cls not in _SCALAR_TYPES:
            _refuse_slot(self, "__bool__")
        return is_true

    def __str__(self) -> str:
        trace, index, cls, _ = _get_slot(self)
        if cls not in _SCALAR_TYPES or not _is_written_attribute(trace):
            _refuse_slot(self, "__str__")
        return f"{_TOKEN}{index};"

    def to_html(self) -> str:
        raise NotImplementedError  # Only the key of the writer


def _get_slot(slot: _Slot) -> tuple[_Trace, int, type[Any], bool]:
    return cast(
        tuple[_Trace, int, type[Any], bool], object.__getattribute__(slot, "_slot")
    )


def _refuse_slot(slot: _Slot, operation: str) -> NoReturn:
    trace, index, cls, _ = _get_slot(slot)
    if operation in ("__str__", "__format__", "__repr__"):
        advice = (
            'Place it alone or in a t-string without a format, t"/people/{id}", or '
            "format it outside and pass the text."
        )
    else:
        advice = "Do this outside and pass the result as a parameter."
    raise trace.refuse(
        f"so it can only place the value of {trace.function.names[index]!r} "
        f"in the HTML, but it uses {operation} of the {cls.__name__}",
        advice,
    )


def _is_written_attribute(trace: _Trace) -> bool:
    """Check that the caller of ``str()`` writes an attribute to the list of the trace.

    Only then the text of a slot ends up in the HTML without any change. In all other
    cases, also after a change of the renderer, the slot raises an error.
    """
    frame = sys._getframe(2)
    if frame.f_code is not format._format_attr_text.__code__:
        return False
    name = None
    while frame.f_code is not base._write_base_element.__code__:
        if frame.f_code is format.format_attr_value.__code__:
            name = frame.f_locals["key"]
        if frame.f_globals["__name__"] not in _CHECKED_MODULES or not frame.f_back:
            return False
        frame = frame.f_back

    element = frame.f_locals["element"]
    if element.html_name == "input" and name == "type":
        # An empty value is kept only for some types, so they need different HTML.
        names = {format._to_attr_name(key) for key in element.attrs}
        value = element.attrs.get("value")
        is_text = type(value) in _SCALAR_TYPES or issubclass(type(value), _Slot)
        if "attrs" in names or "value" in names and not (is_text and value):
            trace.is_exact = False
    return frame.f_locals["out"] is trace


@lru_cache(maxsize=1024)
def _get_slot_class(cls: Any, name: str) -> type[_Slot]:
    """Create a slot with only those special methods that the values have.

    Everything else has to fail in the same way as it does with the values. The name
    of the class is in the errors of built-in functions.
    """

    def get_method(name: str) -> Callable[..., Any]:
        return lambda self, *args: _refuse_slot(self, name)

    methods = {
        name: get_method(name) for name in _SPECIAL_METHODS if hasattr(cls, name)
    }
    if "__add__" in methods:  # A text has only the first one
        methods["__radd__"] = get_method("__radd__")
    return type(f"{_SLOT_NAME}{name}", (_Slot,), {"__slots__": (), **methods})


def _write_slot(slot: _Slot, out: list[Any], context: Context) -> None:
    trace, index, cls, _ = _get_slot(slot)
    if out is not trace:
        raise trace.refuse(
            f"but {trace.function.names[index]!r} is inside of an element which is "
            "turned into text while the function runs",
            "Place the element itself.",
        )
    trace.element_count += cls not in _SCALAR_TYPES
    out.append((index, dict(context) if context else None))


WRITERS[_Slot.to_html] = _write_slot


class _Text:
    """Static HTML with ``%s`` in the place of the values."""

    def __init__(self) -> None:
        self.html = ""
        self.slots: list[tuple[Callable[[Any], str], int]] = []

    def add_static(self, html: str) -> None:
        self.html += html.replace("%", "%%")

    def add_value(self, index: int, value: Any, is_attribute: bool) -> None:
        convert: Callable[[Any], str] = str
        if type(value) is str:
            convert = _quote if is_attribute else escape
        elif type(value) in _TEXT_TYPES and is_attribute:
            convert = _quote_safe
        self.html += "%s"
        self.slots.append((convert, index))

    def prepare(self, values: Sequence[Any]) -> Self:
        """Find out in advance how to get the values and which of them are texts."""
        indexes = [index for _, index in self.slots]
        texts = {index for index in indexes if type(values[index]) in _TEXT_TYPES}
        self.get_values = itemgetter(*indexes) if indexes else None
        # With one index, itemgetter would return the text and not a tuple.
        self.get_texts = (
            itemgetter(*texts)
            if len(texts) > 1
            else lambda values: [values[index] for index in texts]
        )
        return self

    def fill(self, values: Sequence[Any]) -> str:
        if not self.get_values:
            return self.html % ()
        # Most texts have nothing to escape, and one search in all of them is faster.
        text = "".join(self.get_texts(values))
        if "&" in text or "<" in text or ">" in text or '"' in text:
            return self.html % tuple([convert(values[i]) for convert, i in self.slots])
        html: str = self.html % self.get_values(values)
        return html


class _Plan:
    """The static HTML of a function for one combination of types of the values."""

    def __init__(
        self,
        cls: type[Any],
        context: Context,
        themes: tuple[Any, Any] | None,
        segments: list[_Segment] | None,
    ) -> None:
        self.cls = cls
        self.context = context
        self.themes = themes
        self.segments = segments  # ``None`` if it has to be rendered normally

    def write(self, values: Sequence[Any], out: list[str], context: Context) -> None:
        for text, element, own_context in self.segments or ():
            out.append(text.fill(values))
            if element is not None:
                if own_context:
                    # The outer context wins, as when it is passed down a tree.
                    context_ = {**own_context, **(context or {})}
                    write_element(values[element], out, context_)
                else:
                    write_element(values[element], out, context)


class _Signature:
    """The plans for one combination of types of the values."""

    def __init__(self, types: tuple[type[Any], ...]) -> None:
        self.has_slots = any(issubclass(cls, _Slot) for cls in types)
        # The truth of an element is not needed, and it could build the whole tree.
        self.scalars = [i for i, cls in enumerate(types) if cls in _SCALAR_TYPES]
        self.has_only_scalars = len(self.scalars) == len(types)
        self.plans: dict[bool | tuple[bool, ...], list[_Plan]] = {}


class _Function:
    """A function with the plans of its HTML."""

    def __init__(self, function: Callable[..., Any]) -> None:
        self.name = getattr(function, "__qualname__", repr(function))
        if not callable(function) or isinstance(function, type):
            raise TypeError(
                f"{self.name} cannot be pre-rendered, because it is not a function. "
                "Write a function that returns the component."
            )
        if (
            inspect.iscoroutinefunction(function)
            or inspect.isgeneratorfunction(function)
            or inspect.isasyncgenfunction(function)
        ):
            raise TypeError(
                f"{self.name}() cannot be pre-rendered, because it is async or "
                "a generator. Get the data outside and pass them as parameters."
            )

        self.function = function
        self.signature = inspect.signature(function)
        parameters = self.signature.parameters.values()
        for parameter in parameters:
            if parameter.kind in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD):
                raise TypeError(
                    f"{self.name}() cannot be pre-rendered with {str(parameter)!r}, "
                    "because the number of values changes the HTML. Use one parameter "
                    "and pass more elements as Blank(*elements)."
                )
        self.names = [parameter.name for parameter in parameters]
        self.keywords = [p.name for p in parameters if p.kind is p.KEYWORD_ONLY]
        self.positional = len(self.names) - len(self.keywords)
        self.defaults = {
            parameter.name: parameter.default
            for parameter in parameters
            if parameter.default is not parameter.empty
        }
        self.has_positional_only = any(
            parameter.kind is parameter.POSITIONAL_ONLY for parameter in parameters
        )
        self.signatures: dict[tuple[type[Any], ...], _Signature] = {}
        self.count = 0

    def bind(self, args: tuple[Any, ...], kwargs: dict[str, Any]) -> tuple[Any, ...]:
        """Get the values in the order of the parameters."""
        if len(args) <= self.positional and not self.has_positional_only:
            values = {**self.defaults, **dict(zip(self.names, args, strict=False))}
            if kwargs.keys().isdisjoint(self.names[: len(args)]):
                values.update(kwargs)
                if len(values) == len(self.names):
                    try:
                        return tuple([values[name] for name in self.names])
                    except KeyError:  # Both an unknown and a missing name
                        pass
        bound = self.signature.bind(*args, **kwargs)  # Raises the usual error
        bound.apply_defaults()
        return tuple(bound.arguments.values())

    def call(self, values: Sequence[Any]) -> Any:
        """Run the function and get its tree."""
        keywords = dict(zip(self.keywords, values[self.positional :], strict=True))
        tree = self.function(*values[: self.positional], **keywords)
        if not isinstance(tree, BaseElement):
            raise TypeError(
                f"{self.name}() is pre-rendered, so it has to return an element and "
                f"not {type(tree).__name__}. Text can be returned as Blank(text)."
            )
        return tree

    def add_signature(self, types: tuple[type[Any], ...]) -> _Signature:
        """Check the types of the values and remember them."""
        for name, cls in zip(self.names, types, strict=True):
            if cls in _SCALAR_TYPES or cls is _Prerendered:
                continue
            if issubclass(cls, BaseElement | _Slot):
                continue
            advice = f"Pass str({name}) or another text."
            if cls is Template:
                advice = f"Pass an element, for example Blank({name})."
            elif issubclass(cls, list | tuple | Iterator):
                advice = f"Pass more elements as Blank(*{name})."
            raise TypeError(
                f"{self.name}() is pre-rendered, so {name!r} has to be str, int, "
                f"float, bool, None, Safe or an element and not {cls.__name__}. "
                f"{advice}"
            )
        signature = _Signature(types)
        if len(self.signatures) < MAX_PLANS and not signature.has_slots:
            self.signatures[types] = signature
        return signature

    def get_plan(
        self, signature: _Signature, values: tuple[Any, ...], context: Context
    ) -> _Plan | None:
        """Get the plan for the values, ``None`` to render them normally."""
        if signature.has_slots:
            return None  # Another function runs for the first time around it
        truths: bool | tuple[bool, ...]
        if signature.has_only_scalars:
            # Most values are true, and a tuple would be slower.
            truths = all(values) or tuple(map(bool, values))
        else:
            truths = tuple([bool(values[index]) for index in signature.scalars])

        for plan in signature.plans.get(truths, ()):
            if plan.themes is not None:
                theme, default = plan.themes
                if (context or {}).get("theme") is not theme:
                    continue
                if get_default_theme() is not default:
                    continue
            return plan if plan.segments is not None else None

        if self.count >= MAX_PLANS:
            return None
        plan = self.create_plan(values, context)
        self.count += 1
        signature.plans.setdefault(truths, []).append(plan)
        return plan if plan.segments is not None else None

    def create_plan(self, values: tuple[Any, ...], context: Context) -> _Plan:
        themes = None
        outer: Context = None
        trace, cls, own_context = self.run(values, outer)
        if trace.uses_theme:
            theme = (context or {}).get("theme")
            themes = (theme, get_default_theme())
            if theme is not None:
                outer = {"theme": theme}
                trace, cls, own_context = self.run(values, outer)

        segments = self.get_segments(trace, values)
        # An element without children renders them too, which can change them.
        if not trace.is_exact or len(segments) - 1 != trace.element_count:
            return _Plan(cls, own_context, themes, None)
        plan = _Plan(cls, own_context, themes, segments)

        # The tree with the real values has to be the same. It shows for example that
        # the function depends on something else than on its parameters.
        expected, _, _ = self.run(values, outer, only_elements=True)
        texts: list[Any] = []
        for text, element, _ in segments:
            texts += [text.fill(values), *([] if element is None else [element])]
        if _join(texts) != _join(
            [item if type(item) is str else item[0] for item in expected]
        ):
            raise TypeError(
                f"{self.name}() is pre-rendered, but it returns something else when it "
                "runs again with the same values. Everything that changes the HTML "
                "has to be a parameter."
            )
        return plan

    def run(
        self, values: Sequence[Any], context: Context, only_elements: bool = False
    ) -> tuple[_Trace, type[Any], Context]:
        """Run the function with slots and write its HTML to a list.

        Args:
            values: The values to create the slots for.
            context: The theme of the parent.
            only_elements: Use the real values except for the elements, because
                rendering an element can change it.
        """
        trace = _Trace(self)
        arguments = []
        for index, value in enumerate(values):
            cls: Any = type(value)
            is_scalar = cls in _SCALAR_TYPES
            is_constant = cls in (bool, NoneType) or cls in _TEXT_TYPES and not value
            if is_constant or is_scalar and only_elements:
                arguments.append(value)
            else:
                is_true = is_scalar and bool(value)
                arguments.append(
                    _get_slot_class(cls, self.names[index])(trace, index, cls, is_true)
                )

        previous = sys.getprofile()
        sys.setprofile(trace.watch)
        try:
            tree = self.call(arguments)
            cls = tree.__class__
            own_context = dict(tree.context)
            write_element(tree, trace, context)
        except Exception as error:
            if not trace.error and _SLOT_NAME in str(error):
                trace.refuse(
                    f"so a built-in function cannot use the value of a parameter: "
                    f"{error}",
                    "Do this outside and pass the result as a parameter.",
                )
            if trace.error and trace.error is not error:
                raise trace.error from error
            raise
        finally:
            sys.setprofile(previous)
        if trace.error:
            raise trace.error
        return trace, cls, own_context

    def get_segments(self, trace: _Trace, values: Sequence[Any]) -> list[_Segment]:
        """Split the HTML to the texts between the elements passed as values."""
        segments: list[_Segment] = []
        text = _Text()
        for item in trace:
            if type(item) is str:
                static, *others = item.split(_TOKEN)
                text.add_static(static)
                for other in others:
                    index, static = other.split(";", 1)
                    text.add_value(int(index), values[int(index)], True)
                    text.add_static(static)
                continue
            index, context = item
            if type(values[index]) in _SCALAR_TYPES:
                text.add_value(index, values[index], False)
            else:
                segments.append((text.prepare(values), index, context))
                text = _Text()
        segments.append((text.prepare(values), None, None))
        return segments


def _join(items: list[Any]) -> list[Any]:
    """Join the texts next to each other."""
    result: list[Any] = [""]
    for item in items:
        if type(item) is str and type(result[-1]) is str:
            result[-1] += item
        else:
            result.append(item)
    return [item for item in result if item != ""]


class _Prerendered:
    """The result of a pre-rendered function.

    It behaves like the tree which the function returns, and builds it when somebody
    needs more than the HTML.
    """

    _tree: Any = None
    _context: dict[str, Any] | None = None

    def __init__(self, function: _Function, values: tuple[Any, ...]) -> None:
        self._function = function
        self._values = values
        types = tuple(map(type, values))
        self._signature = function.signatures.get(types) or function.add_signature(
            types
        )

    def _get_plan(self) -> _Plan | None:
        if self._tree is not None:
            return None
        return self._function.get_plan(self._signature, self._values, self._context)

    def _get_tree(self) -> Any:
        if self._tree is None:
            tree = self._function.call(self._values)
            if self._context:
                tree.context.update(self._context)
            self._tree = tree
        return self._tree

    @property  # type: ignore[misc]
    def __class__(self) -> Any:
        """The class of the tree, so that ``isinstance`` works."""
        plan = self._get_plan()
        return plan.cls if plan else self._get_tree().__class__

    @property
    def _is_component(self) -> bool:
        return bool(self.__class__._is_component)

    @property
    def context(self) -> dict[str, Any]:
        if plan := self._get_plan():
            if self._context is None:
                self._context = dict(plan.context or {})
            return self._context
        return cast(dict[str, Any], self._get_tree().context)

    @context.setter
    def context(self, value: dict[str, Any]) -> None:
        self._get_tree().context = value

    @property
    def children(self) -> Any:
        return self._get_tree().children

    @children.setter
    def children(self, value: Any) -> None:
        self._get_tree().children = value

    @property
    def attrs(self) -> Any:
        return self._get_tree().attrs

    @attrs.setter
    def attrs(self, value: Any) -> None:
        self._get_tree().attrs = value

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__") or name in ("_function", "_values"):
            raise AttributeError(name)
        return getattr(self._get_tree(), name)

    def __eq__(self, other: Any) -> bool:
        if type(other) is _Prerendered:
            other = other._get_tree()
        return bool(self._get_tree() == other)

    def __len__(self) -> int:
        return len(self._get_tree())

    def __iter__(self) -> Iterator[Any]:
        iterator: Iterator[Any] = iter(self._get_tree())
        return iterator

    def __repr__(self) -> str:
        return repr(self._get_tree())

    def __str__(self) -> str:
        return self.to_html()

    def __bytes__(self) -> bytes:
        return self.to_html().encode("utf-8")

    def __html__(self) -> str:
        return self.to_html()

    def _repr_html_(self) -> str:
        return self.to_html()

    def to_html(self) -> str:
        out: list[str] = []
        _write_prerendered(self, out, None)
        return "".join(out)


def _write_prerendered(element: _Prerendered, out: list[str], context: Context) -> None:
    if element._tree is None:
        if element._context:
            context = {**element._context, **(context or {})}
        plan = element._function.get_plan(element._signature, element._values, context)
        if plan:
            plan.write(element._values, out, context)
            return
    write_element(element._get_tree(), out, context)


WRITERS[_Prerendered.to_html] = _write_prerendered


def prerender[**P, T: BaseElement](function: Callable[P, T]) -> Callable[P, T]:
    """Keep the static HTML of a function and only fill in the values.

    Example usage:

        @prerender
        def PersonRow(id: int, name: str, active: bool) -> tr:
            return tr(
                td(name),
                td("Yes" if active else "No"),
                id=t"person-{id}",
            )

        table(*(PersonRow(p.id, p.name, active=p.active) for p in people))

    The function runs only for the first values of each combination of types. It can
    place them as children and attributes, also inside of t-strings, and pass them to
    components. The HTML is the same as without the decorator.

    The values can be ``str``, ``int``, ``float``, ``bool``, ``None``, ``Safe`` and
    elements. The function can decide by ``if`` on a value and by ``is None``. It cannot
    compare, change or format the values, which raises a ``TypeError``.

    Do not read anything that changes and is not a parameter, such as a setting or
    a global variable, because the function does not run again. Clocks, random numbers,
    context variables and the context of components raise an error, but others cannot
    be found.
    """
    prerendered = _Function(function)

    @wraps(function)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        if kwargs or len(args) != prerendered.positional or prerendered.keywords:
            args = prerendered.bind(args, kwargs)
        return _Prerendered(prerendered, args)

    return cast(Callable[P, T], wrapper)
