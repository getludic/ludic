"""Reads what the annotations of a ``TypedDict`` say about its keys."""

from collections.abc import Callable, Mapping
from functools import lru_cache, reduce
from operator import or_
from types import MappingProxyType, NoneType, UnionType
from typing import (
    Annotated,
    Any,
    Final,
    Literal,
    NamedTuple,
    NotRequired,
    ReadOnly,
    Required,
    TypeAliasType,
    get_args,
    get_origin,
    get_type_hints,
)

TRUE_TEXTS: Final = ("true", "1", "on", "yes", "y", "t")
FALSE_TEXTS: Final = ("false", "0", "off", "no", "n", "f")


def is_true(text: str) -> bool:
    """Read a text from a form as a ``bool``. An empty one is ``False``."""
    return text.strip().lower() not in ("", *FALSE_TEXTS)


class Field(NamedTuple):
    """What the annotation of one key says."""

    type: Any
    """The type without ``None``, or the whole annotation if it is something else."""

    metadata: tuple[Any, ...]
    is_optional: bool = False
    """The annotation is ``X | None``."""

    is_not_required: bool = False

    @property
    def function(self) -> Callable[[Any], Any] | None:
        """The function in the metadata that gets the value.

        ``FieldMeta`` and ``ColumnMeta`` without a function count only if there is no
        other one.
        """
        functions: list[Callable[[Any], Any]] = [*filter(callable, self.metadata)]
        if len(functions) < 2:
            return functions[0] if functions else None
        return next((f for f in functions if not _only_describes(f)), functions[0])

    @property
    def can_be_empty(self) -> bool:
        """The key can be missing or ``None``."""
        return self.is_optional or self.is_not_required


def _is_never(annotation: Any) -> bool:
    """Check if it is ``N`` of a class in ``ludic.attrs``.

    The attributes of a component have ``Never`` there. Only elements have ``None``.
    """
    return getattr(annotation, "__bound__", None) == Literal[None]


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
        elif isinstance(annotation, TypeAliasType):
            annotation = annotation.__value__
        elif origin is UnionType and any(map(_is_never, get_args(annotation))):
            types = [arg for arg in get_args(annotation) if not _is_never(arg)]
            annotation = reduce(or_, types)
        else:
            break

    if origin is UnionType:
        types = [arg for arg in get_args(annotation) if arg is not NoneType]
        if len(types) == 1 and len(get_args(annotation)) == 2:
            field = read_field(types[0])
            metadata = (*field.metadata, *metadata)
            return Field(field.type, metadata, True, is_not_required)
    return Field(annotation, metadata, False, is_not_required)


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


@lru_cache
def get_fields(spec: Any) -> Mapping[str, Field]:
    """Read all annotations of a class, also those of ``total=False``."""
    optional = getattr(spec, "__optional_keys__", ())
    fields = {
        name: read_field(annotation)
        for name, annotation in get_type_hints(spec, include_extras=True).items()
    }
    return MappingProxyType(
        {
            name: field._replace(is_not_required=True) if name in optional else field
            for name, field in fields.items()
        }
    )


def is_plain(function: Any) -> bool:
    """Check if it is metadata of a field or a column without its own function.

    ``FieldMeta`` and ``ColumnMeta`` can be called, but without a ``parser`` they only
    describe how the value is shown.
    """
    if function is None:
        return True
    if not hasattr(function, "parser") or function.parser is not None:
        return False
    kind = getattr(function, "kind", None)
    return is_plain(kind) if callable(kind) else True


def _only_describes(function: Any) -> bool:
    """Check if it is ``FieldMeta`` or ``ColumnMeta`` that has nothing to run.

    A subclass can have its own method, which is a function like any other.
    """
    metas = filter(callable, (function, getattr(function, "kind", None)))
    methods = [
        getattr(type(meta), name, None)
        for meta in metas
        for name in ("parse", "__call__")
    ]
    return is_plain(function) and all(
        getattr(method, "__module__", None)
        in ("ludic.catalog.forms", "ludic.catalog.tables")
        for method in methods
    )
