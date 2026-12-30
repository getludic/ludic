"""Reads what the annotations of a ``TypedDict`` say about its keys."""

from annotationlib import Format, ForwardRef
from collections import abc
from collections.abc import Callable, Collection, Mapping
from contextvars import ContextVar
from copy import replace
from dataclasses import dataclass
from functools import cached_property, lru_cache, partial, reduce
from inspect import Parameter, iscoroutinefunction, signature, unwrap
from operator import or_
from types import MappingProxyType, NoneType, UnionType, get_original_bases
from typing import (
    Annotated,
    Any,
    Final,
    Literal,
    NamedTuple,
    Never,
    NewType,
    NoReturn,
    NotRequired,
    ReadOnly,
    Required,
    TypeAliasType,
    TypeVar,
    get_args,
    get_origin,
    get_type_hints,
)

TRUE_TEXTS: Final = ("true", "1", "on", "yes", "y", "t")
FALSE_TEXTS: Final = ("false", "0", "off", "no", "n", "f")


# When a route is added, a name can still be defined later. So an unknown one is an
# error then, which stops the reading, and no guess about it is remembered.
is_starting: Final = ContextVar("is_starting", default=False)


def is_true(text: str) -> bool:
    """Read a text from a form as a ``bool``. An empty one is ``False``."""
    return text.strip().lower() not in ("", *FALSE_TEXTS)


class FunctionError(TypeError):
    """A function in an annotation would not run. The visitor cannot do anything."""


@dataclass
class Field:
    """What the annotation of one key says. It is read once for each class."""

    type: Any
    """The type without ``None``, or the whole annotation if it is something else."""

    metadata: tuple[Any, ...]
    is_optional: bool = False
    """The annotation is ``X | None``."""

    is_not_required: bool = False

    @cached_property
    def functions(self) -> list[Callable[[Any], Any]]:
        """All functions in the metadata, also those in ``FieldMeta``."""
        return [function for item in self.metadata for function in get_functions(item)]

    @cached_property
    def parameters(self) -> list[Field]:
        """What each of the functions takes, see :func:`_read_parameter`."""
        return [*map(_read_parameter, self.functions)]

    @cached_property
    def takes(self) -> Field:
        """What the first function takes, anything if there is none."""
        return self.parameters[0] if self.parameters else Field(Any, ())

    @cached_property
    def union(self) -> _Union | None:
        """The function of a union whose types have functions. It reads the value."""
        return next((item for item in self.metadata if isinstance(item, _Union)), None)

    @cached_property
    def origin(self) -> Any:
        """The class without the square brackets, a type variable is like a union."""
        if isinstance(self.type, TypeVar):
            return UnionType
        return NoneType if self.type is None else get_origin(self.type) or self.type

    @cached_property
    def args(self) -> tuple[Any, ...]:
        """The types of a union, of the items, or of the keys and the values."""
        if isinstance(item := self.type, TypeVar):
            return item.__constraints__ or (item.__bound__ or Any,)
        return get_args(item)

    @cached_property
    def parts(self) -> list[Field]:
        """What these types say."""
        return [*map(read_field, self.args)]

    @cached_property
    def collection(self) -> Any:
        """The class for all values with the same name, for example for ``Sequence``."""
        is_fixed = self.origin is tuple and self.args[-1:] != (...,)
        return _COLLECTIONS.get(self.origin) if self.args and not is_fixed else None

    @cached_property
    def item(self) -> Field:
        """What the type of a collection says about one value."""
        return self.parts[0] if self.collection else Field(str, ())

    @property
    def must_be_filled(self) -> bool:
        """One of the functions is ``not_empty`` from ``ludic.web.parsers``."""
        return any(getattr(x, "_is_not_empty", None) is True for x in self.functions)

    @property
    def can_be_empty(self) -> bool:
        """The key can be missing or ``None``."""
        return self.is_optional or self.is_not_required


# As what each collection is read. A text is a ``Sequence`` too, but not all values
_COLLECTIONS: Final[Mapping[Any, type]] = {
    **{item: item for item in (list, tuple, set, frozenset)},
    **dict.fromkeys((abc.Sequence, abc.MutableSequence, abc.Reversible), list),
    **dict.fromkeys((abc.Iterable, abc.Collection, abc.Container), list),
    **dict.fromkeys((abc.Set, abc.MutableSet), set),
}


def get_functions(item: Any) -> list[Callable[[Any], Any]]:
    """Get what runs for a value. ``FieldMeta`` and ``ColumnMeta`` only have functions.

    A subclass can have its own method, which decides alone.
    """
    cls: Any = type(item)
    if getattr(cls, "_is_ludic_meta", None) is not True:
        return [item] if callable(item) else []
    for name in ("__call__", "parse"):
        module = getattr(getattr(cls, name), "__module__", None)
        if not str(module).startswith("ludic.catalog."):
            return [getattr(item, name)]
    return [*get_functions(item.kind), *get_functions(item.parser)]


def _read_parameter(function: Any) -> Field:
    """Read the type of the first parameter, ``Any`` if nobody knows it.

    That is also a name which only type checkers import. A function that cannot be
    called with one value is a mistake of the developer and not of the visitor.
    """
    if any(map(iscoroutinefunction, (function, type(function).__call__))):
        raise FunctionError(f"{function!r} is asynchronous, so no form can wait for it")
    get_signature = partial(signature, annotation_format=Format.FORWARDREF)
    try:
        get_signature(function, follow_wrapped=False).bind(None)
    except ValueError:
        return Field(Any, ())  # Some functions of Python do not say it
    except TypeError as err:
        raise FunctionError(f"{function!r} cannot get the value of a field") from err
    try:
        (parameter, *_) = get_signature(function).parameters.values()
        field = read_field(evaluate(parameter.annotation, function))
    except Exception:
        if is_starting.get():
            raise
        return Field(Any, ())
    if (cls := field.origin) in _COLLECTIONS and not field.args:
        field = Field(cls[(Any, ...) if cls is tuple else Any], ())
    return field


def evaluate(annotation: Any, function: Any) -> Any:
    """Read a text, which ``from __future__ import annotations`` makes of all types."""
    if not isinstance(annotation, str):
        if is_starting.get() and _has_unknown(annotation):
            raise NameError(annotation)
        return Any if annotation is Parameter.empty else annotation
    while isinstance(function := unwrap(function), partial):
        function = function.func
    if not isinstance(function, type) and not hasattr(function, "__globals__"):
        function = type(function).__call__
    return ForwardRef(annotation).evaluate(owner=function)


def _has_unknown(annotation: Any) -> bool:
    items = annotation if isinstance(annotation, list) else get_args(annotation)
    return isinstance(annotation, ForwardRef) or any(map(_has_unknown, items))


class _Union(NamedTuple):
    """The function of a union whose types have functions."""

    fields: tuple[Field, ...]

    def __call__(self, value: Any) -> Any:
        from ludic.web.conversions import read_first  # Only for a parser

        return read_first(self.fields, value)


def _is_never(annotation: Any) -> bool:
    """Check if it is ``N`` of a class in ``ludic.attrs``.

    The attributes of a component have ``Never`` there. Only elements have ``None``.
    """
    is_never = annotation is Never
    return is_never or getattr(annotation, "__bound__", None) == Literal[None]


def _read_union(annotation: Any) -> Field:
    """Read ``X | None``, or a union whose types can have metadata."""
    args = get_args(annotation)
    types = [arg for arg in args if arg is not NoneType]
    if len(types) == 1 and len(args) == 2:
        field = read_field(types[0])
        if field.union:  # ``None`` is one more type of the union
            union = _Union((*field.union.fields, Field(NoneType, ())))
            known = [union if x is field.union else x for x in field.metadata]
            field = Field(field.type | None, (*known,))
        return Field(field.type, field.metadata, True)
    fields = [read_field(arg) for arg in args]
    if any(field.metadata for field in fields):
        # The type is a key of a cache, but FieldMeta has no hash
        types = [x.type | None if x.is_optional else x.type for x in fields]
        annotation = reduce(or_, types)
    metadata = (_Union((*fields,)),) if any(x.functions for x in fields) else ()
    is_optional = any(x.is_optional or x.type is NoneType for x in fields)
    return Field(annotation, metadata, is_optional)


def read_field(annotation: Any) -> Field:
    """Get the type and the metadata, in any order of the qualifiers around them."""
    metadata: tuple[Any, ...] = ()
    is_not_required = False
    while True:
        origin: Any = get_origin(annotation)
        if origin is Annotated:
            metadata = (*annotation.__metadata__, *metadata)
            annotation = annotation.__origin__
        elif origin in (NotRequired, Required, ReadOnly):
            is_not_required |= origin is NotRequired
            (annotation,) = get_args(annotation)
        elif isinstance(annotation, TypeAliasType | NewType):
            is_new = isinstance(annotation, NewType)
            annotation = getattr(annotation, "__supertype__" if is_new else "__value__")
        elif isinstance(origin, TypeAliasType):
            types = zip(origin.__type_params__, get_args(annotation), strict=False)
            annotation = _fill(origin.__value__, dict(types))
        elif origin is UnionType and any(map(_is_never, get_args(annotation))):
            known = [arg for arg in get_args(annotation) if not _is_never(arg)]
            annotation = reduce(or_, known)
        else:
            break

    field = Field(annotation, ())
    if origin is UnionType:
        field = _read_union(annotation)
    metadata = (*field.metadata, *metadata)
    return Field(field.type, metadata, field.is_optional, is_not_required)


def get_form_meta(field: Field) -> Any:
    """Get the ``FieldMeta`` of a field, also from its ``ColumnMeta``, or ``None``.

    The catalog is optional, so it is found by a mark and not by its class.
    """
    for item in field.metadata:
        for meta in (item, getattr(item, "kind", None)):
            if getattr(type(meta), "_is_ludic_field", None) is True:
                return meta
    return None


def get_options(field: Field) -> list[str]:
    """Get the values of the options if the field is a select."""
    meta = get_form_meta(field)
    if meta is None or meta.kind != "select":
        return []
    options = dict(meta.attrs or {}).get("options") or []
    return [str(option.get("value")) for option in options]


def _fill(annotation: Any, types: Mapping[Any, Any]) -> Any:
    """Write the types instead of the type variables."""
    if isinstance(annotation, TypeVar):
        return types.get(annotation, annotation)
    parameters = getattr(annotation, "__parameters__", ())
    if not parameters or isinstance(annotation, type):
        return annotation
    return annotation[tuple(types.get(item, item) for item in parameters)]


def _get_hints(spec: Any) -> dict[str, Any]:
    """Get all annotations, with the types of ``Item[int]``, also if it is a parent."""
    origin = get_origin(spec) or spec
    hints = get_type_hints(origin, include_extras=True)
    if not hasattr(origin, "__required_keys__"):
        return hints
    for base in get_original_bases(origin):
        parent = get_origin(base) or base
        if hasattr(parent, "__required_keys__"):
            general = get_type_hints(parent, include_extras=True)
            for name, annotation in _get_hints(base).items():
                if hints[name] == general[name]:  # The class did not write its own
                    hints[name] = annotation
    parameters = getattr(origin, "__parameters__", ())
    types = dict(zip(parameters, get_args(spec), strict=False))
    return {name: _fill(hint, types) for name, hint in hints.items()}


def get_fields(spec: Any) -> Mapping[str, Field]:
    """Read all annotations of a class, also those of ``total=False``."""
    try:
        return _read_fields(spec)
    except TypeError:  # ``FieldMeta`` in ``Item[...]`` has no hash
        return _read_fields.__wrapped__(spec)


@lru_cache(1024)
def _read_fields(spec: Any) -> Mapping[str, Field]:
    optional = getattr(get_origin(spec) or spec, "__optional_keys__", ())
    fields = {
        name: read_field(annotation) for name, annotation in _get_hints(spec).items()
    }
    return MappingProxyType(
        {
            name: replace(field, is_not_required=True) if name in optional else field
            for name, field in fields.items()
        }
    )


# The classes whose values are right for a type that is not their parent
_ACCEPTED: Final[Mapping[Any, tuple[type, ...]]] = {
    float: (float, int),
    complex: (complex, float, int),
    bytes: (bytes, bytearray, memoryview),
}


def has_type(value: Any, annotation: Any, known: Any = None) -> bool:
    """Check that the value has the type, also what is in a list or a dictionary.

    A type that is not a class, such as a protocol, is right for every value.
    """
    if type(value) is annotation:
        return True  # The usual case, and the fastest one
    known = {} if known is None else known
    if (key := id(annotation)) not in known:  # A list can have a million items
        known[key] = read_field(annotation), annotation
    field: Field = known[key][0]
    if value is None and field.is_optional:
        return True
    origin, args = field.origin, field.args
    if origin is UnionType:
        return type(value) in args or _has_any_type(value, annotation, args, known)
    if origin is Literal:
        # ``True == 1``, but it is another option
        return any(type(arg) is type(value) and arg == value for arg in args)
    if hasattr(origin, "__required_keys__"):  # A ``TypedDict`` of any library
        return isinstance(value, dict) and _has_keys(
            value, get_fields(field.type), known
        )
    if not isinstance(origin, type) or origin.__module__ == "typing":
        # ``Any`` and ``IO`` are classes, but values are not made of them
        return origin not in (Never, NoReturn)
    try:
        if not isinstance(value, _ACCEPTED.get(origin, origin)):
            # A form has files of Starlette, also for the subclass of FastAPI
            is_file = type(value).__name__ == "UploadFile"
            return is_file and issubclass(origin, type(value))
    except TypeError:  # A protocol
        return True
    return not args or _has_items(value, origin, args, known)


def _has_any_type(value: Any, union: Any, types: tuple[Any, ...], known: Any) -> bool:
    """Check the value once for each union, and remember the result if it has items.

    If two classes of a union contain the same union, every level would double the time.
    """
    if (key := (id(value), id(union))) in known:
        return bool(known[key][0])
    for type_ in types:  # Faster than ``any``
        if is_right := has_type(value, type_, known):
            break
    if isinstance(value, Collection) and len(value):
        # With both objects, because another one can get the id of a deleted one
        known[key] = is_right, value, union
    return is_right


def _has_keys(value: dict[str, Any], fields: Mapping[str, Field], known: Any) -> bool:
    """Check a ``TypedDict``. An application can store it all, so no other keys."""
    return value.keys() <= fields.keys() and all(
        fits(value[name], field, known) if name in value else field.is_not_required
        for name, field in fields.items()
    )


def fits(value: Any, field: Field, known: Any = None) -> bool:
    """Check the type of a value which is there."""
    return (value is None and field.is_optional) or has_type(value, field.type, known)


def _has_items(value: Any, origin: type, args: tuple[Any, ...], known: Any) -> bool:
    """Check the items of a collection of Python. Others can have any parameters."""
    if origin.__module__ not in ("builtins", "collections", "collections.abc"):
        return True
    if origin is tuple and args[-1] is not Ellipsis:
        pairs = zip(value, args, strict=False)
        return len(value) == len(args) and all(has_type(*x, known) for x in pairs)
    if len(args) == 2 and issubclass(origin, Mapping):
        key, item = args
        return all(
            has_type(k, key, known) and has_type(v, item, known)
            for k, v in value.items()
        )
    if origin in _COLLECTIONS or issubclass(origin, Collection):
        # An iterator can be read only once
        items = value if isinstance(value, Collection) else ()
        return all(has_type(item, args[0], known) for item in items)
    return True
