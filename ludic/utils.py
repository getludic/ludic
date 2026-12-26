from collections.abc import Hashable, Mapping
from functools import lru_cache
from types import MappingProxyType
from typing import (
    Annotated,
    Any,
    get_args,
    get_origin,
    get_type_hints,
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

    for base in getattr(obj_or_type, "__orig_bases__", []):
        if issubclass(get_origin(base), BaseElement):
            return get_args(base)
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
        if get_origin(annotation) is not Annotated:
            continue
        for metadata in annotation.__metadata__:
            if isinstance(metadata, expected_type):
                result[name] = metadata
                break
        else:
            if default is not None:
                result[name] = default
    return result
