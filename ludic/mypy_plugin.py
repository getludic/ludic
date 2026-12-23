"""This module is designed specifically for use with the mypy plugin."""

from collections.abc import Callable
from typing import TypeVar

from mypy.maptype import map_instance_to_supertype
from mypy.nodes import ARG_STAR, ARG_STAR2, Argument, FuncDef, TypeInfo, Var
from mypy.plugin import ClassDefContext, Plugin
from mypy.plugins.common import add_method
from mypy.types import (
    AnyType,
    CallableType,
    Instance,
    NoneTyp,
    TupleType,
    Type,
    TypedDictType,
    TypeOfAny,
    UnpackType,
    get_proper_type,
)
from mypy.typevars import fill_typevars

T = TypeVar("T")
CB = Callable[[T], None] | None

ELEMENT = "ludic.elements.Element"
ELEMENT_STRICT = "ludic.elements.ElementStrict"


def _find_element_base(node: TypeInfo) -> TypeInfo | None:
    """Find ``Element`` or ``ElementStrict`` among all the bases of the class."""
    for info in node.mro[1:]:
        if info.fullname in (ELEMENT, ELEMENT_STRICT):
            return info
    return None


def _inherits_custom_init(node: TypeInfo) -> bool:
    """Check if the class inherits an ``__init__`` written by hand.

    Such an ``__init__`` can have a different signature than the type arguments
    suggest, so it must not be replaced with a generated one.
    """
    owner = next(info for info in node.mro[1:] if "__init__" in info.names)
    return owner.fullname not in (
        ELEMENT,
        ELEMENT_STRICT,
    ) and not _has_generated_init(owner)


def _has_generated_init(node: TypeInfo) -> bool:
    return bool(node.metadata.get("ludic", {}).get("generated_init"))


def _get_children_type(ctx: ClassDefContext, element: Instance) -> Type:
    if element.type.fullname == ELEMENT:
        return element.args[0]
    fallback = ctx.api.named_type("builtins.tuple")
    return UnpackType(TupleType(list(element.args[:-1]), fallback))


def _get_attrs_type(element: Instance) -> Type:
    """Get the type of the attributes, or ``Any`` when they are not known yet.

    They are not known in a generic base class such as ``Endpoint``, where they are
    still a type variable. Its subclasses fill them in.
    """
    attrs = element.args[-1]
    if isinstance(get_proper_type(attrs), TypedDictType):
        return attrs
    return AnyType(TypeOfAny.special_form)


def _unpack_kwargs(node: TypeInfo) -> None:
    """Mark ``**kwargs`` of the generated ``__init__`` as ``Unpack[TypedDict]``.

    mypy does this itself for classes defined in a module, but it reports
    an ``UnpackType`` in a class defined in a function as an error.
    """
    func = node.names["__init__"].node
    if isinstance(func, FuncDef) and isinstance(func.type, CallableType):
        if isinstance(get_proper_type(func.type.arg_types[-1]), TypedDictType):
            func.type = func.type.copy_modified(unpack_kwargs=True)


class LudicPlugin(Plugin):
    def get_base_class_hook(self, fullname: str) -> CB[ClassDefContext]:
        sym = self.lookup_fully_qualified(fullname)
        if (
            sym is not None
            and isinstance(sym.node, TypeInfo)
            and not (sym.node.has_base(ELEMENT) or sym.node.has_base(ELEMENT_STRICT))
        ):
            return None
        # A class defined in a function cannot be looked up and a type alias does not
        # tell its bases here, so the hook also checks the bases itself.
        return add_init_hook


def add_init_hook(ctx: ClassDefContext) -> None:
    """Add an ``__init__`` with the types of the children and the attributes.

    The types are the type arguments of ``Element`` or ``ElementStrict`` as seen from
    the class, no matter how many classes, generic or not, are in between.
    """
    node = ctx.cls.info
    base = _find_element_base(node)
    instance = fill_typevars(node)
    if base is None or isinstance(instance, TupleType) or _inherits_custom_init(node):
        return
    # The hook can run repeatedly for the same class. The types may have been
    # incomplete the last time, so the generated ``__init__`` is replaced.
    if "__init__" in node.names and not _has_generated_init(node):
        return

    element = map_instance_to_supertype(instance, base)
    args_type = _get_children_type(ctx, element)
    kwargs_type = _get_attrs_type(element)
    args = [
        Argument(Var("args", args_type), args_type, None, ARG_STAR),
        Argument(Var("kwargs", kwargs_type), kwargs_type, None, ARG_STAR2),
    ]
    add_method(ctx, "__init__", args, NoneTyp())
    _unpack_kwargs(node)
    node.metadata.setdefault("ludic", {})["generated_init"] = True


def plugin(version: str) -> type[LudicPlugin]:
    return LudicPlugin
