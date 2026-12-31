from collections.abc import Hashable, Iterator, Mapping
from functools import cache, lru_cache
from numbers import Number
from types import MappingProxyType, get_original_bases
from typing import (
    Any,
    Final,
    Never,
    Unpack,
    get_args,
    get_origin,
    get_type_hints,
)

from ludic.annotations import read_field

# The start of these ends a paragraph.
NOT_IN_P: Final = frozenset(
    "address article aside blockquote details dialog div dl fieldset figcaption figure "
    "footer form h1 h2 h3 h4 h5 h6 header hgroup hr main menu nav ol p pre search "
    "section table ul".split()
)


@lru_cache
def get_element_generic_args(obj_or_type: Hashable) -> tuple[type, ...] | None:
    """Get the generic arguments of the element class.

    Args:
        obj_or_type (Any): The element to get the generic arguments of.

    Returns:
        dict[str, Any] | None: The generic arguments or :obj:`None`.
    """
    from ludic.base import BaseElement

    if hints := getattr(obj_or_type, "__annotations__", None):
        children = hints.get("children")
        attrs = hints.get("attrs")
        if attrs and children:
            return (children, attrs)

    for cls in getattr(obj_or_type, "__mro__", ()):
        for base in vars(cls).get("__orig_bases__", ()):
            if issubclass(get_origin(base), BaseElement):
                return get_args(base)
        # A layout of the catalog is a ``Block`` with more attributes
        init: Any = getattr(vars(cls).get("__init__"), "__annotations__", {})
        if get_origin(attrs := init.get("attrs")) is Unpack:
            return (init.get("children"), *get_args(attrs))
    return None


def _get_children_types(cls: Any, args: tuple[Any, ...] = ()) -> Iterator[Any]:
    """Get the types of children that the class gives to its generic bases."""
    from ludic.base import BaseElement
    from ludic.elements import Element, ElementStrict

    params: tuple[Any, ...] = getattr(cls, "__parameters__", ())
    for base in get_original_bases(cls):
        origin = get_origin(base) or base
        if origin is BaseElement or not issubclass(origin, BaseElement):
            continue
        base_params: tuple[Any, ...] = getattr(base, "__parameters__", ())
        if args and base_params:  # The class fills in the types of the base
            if base_params == params:
                base = base[args]
            elif len(params) == len(args):
                known = dict(zip(params, args, strict=True))
                base = base[tuple(known[param] for param in base_params)]
        base_args = get_args(base)
        if origin is ElementStrict:
            yield base_args[:-1]
        elif origin is Element:
            yield base_args[:1]
        else:
            yield from _get_children_types(origin, base_args)


@cache
def never_has_children(cls: type[Any]) -> bool:
    """Check if the class of an element is declared without any children.

    Such an element is always empty, which does not say anything about it. If the types
    are not known for sure, the result is False.
    """
    if cls.void_element:
        return True
    types = [*_get_children_types(cls)]
    return bool(types) and all(type_ in ((), (Never,)) for type_ in types)


def get_tag(cls: Any) -> str | None:
    """Get the name of the element that a component says it renders."""
    from ludic.base import BaseElement

    seen = set()
    while isinstance(cls, type) and issubclass(cls, BaseElement) and cls not in seen:
        if not cls._is_component:
            return cls.html_name
        seen.add(cls)
        try:
            cls = cls.render.__annotations__.get("return")  # type: ignore[attr-defined]
        except Exception:  # It can be a name that is there only for type checkers
            return None
    return None


@lru_cache
def get_element_attrs_annotations(
    obj_or_type: Hashable, include_extras: bool = False
) -> dict[str, Any]:
    """Get the annotations of the element.

    Args:
        obj_or_type (Hashable): The element to get the annotations of.
        include_extras (bool): Whether to include extra annotation info.

    Returns:
        dict[str, Any]: The attributes' annotations of the element.
    """
    if (args := get_element_generic_args(obj_or_type)) is not None:
        # Generic attributes such as ``GlobalAttrsOf[AttrText]`` have them on the class.
        spec = get_origin(args[-1]) or args[-1]
        return get_type_hints(spec, include_extras=include_extras)
    return {}


@lru_cache
def get_spec_metadata[T](spec: type[Any], expected_type: type[T]) -> Mapping[str, T]:
    """Get the metadata of the given type from the annotations of a class.

    Resolving the annotations is slow and the result depends only on the class.

    Args:
        spec (type[Any]): The class with the annotations.
        expected_type (type[T]): The type of the metadata.
    """
    annotations = get_type_hints(spec, include_extras=True)
    metadata = get_annotations_metadata_of_type(annotations, expected_type)
    return MappingProxyType(metadata)


def get_annotations_metadata_of_type[T](
    annotations: dict[str, Any],
    expected_type: type[T],
    default: T | None = None,
) -> dict[str, T]:
    """Get the metadata of the annotations with the given type.

    Args:
        annotations (dict[str, Any]): The annotations.
        expected_type (Any): The expected type.
        default (Any, optional): The default type.

    Returns:
        dict[str, Any]: The metadata.
    """
    result: dict[str, T] = {}
    for name, annotation in annotations.items():
        # The metadata can be inside of ``NotRequired`` and others too
        all_metadata = read_field(annotation).metadata
        for metadata in all_metadata:
            if isinstance(metadata, expected_type):
                result[name] = metadata
                break
        else:
            if all_metadata and default is not None:
                result[name] = default
    return result


def has_only_repr(value: Any) -> bool:
    """Check if ``str(value)`` is only the ``repr`` made for programmers."""
    cls: Any = type(value)
    return cls is bytes or (
        cls.__str__ is object.__str__
        and value is not None
        and not isinstance(value, Number)
        and not hasattr(value, "to_html")
        and not hasattr(value, "__html__")
    )
