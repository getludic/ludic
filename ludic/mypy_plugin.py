"""This module is designed specifically for use with the mypy plugin."""

from collections.abc import Callable
from typing import TypeVar

from mypy.argmap import map_actuals_to_formals
from mypy.errorcodes import ARG_TYPE
from mypy.maptype import map_instance_to_supertype
from mypy.messages import format_type_bare
from mypy.nodes import (
    ARG_STAR,
    ARG_STAR2,
    Argument,
    CallExpr,
    ConditionalExpr,
    DictExpr,
    Expression,
    FuncDef,
    OpExpr,
    StrExpr,
    TypeInfo,
    Var,
)
from mypy.plugin import ClassDefContext, FunctionSigContext, Plugin
from mypy.plugins.common import add_method
from mypy.subtypes import is_subtype
from mypy.types import (
    AnyType,
    CallableType,
    FunctionLike,
    Instance,
    NoneTyp,
    TupleType,
    Type,
    TypedDictType,
    TypeOfAny,
    UninhabitedType,
    UnionType,
    UnpackType,
    get_proper_type,
    has_type_vars,
)
from mypy.types_utils import remove_optional
from mypy.typevars import fill_typevars

T = TypeVar("T")
CB = Callable[[T], None] | None

ELEMENT = "ludic.elements.Element"
ELEMENT_STRICT = "ludic.elements.ElementStrict"
BASE_ELEMENT = "ludic.base.BaseElement"
GLOBAL_ATTRS = "ludic.attrs.GlobalAttrs"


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
        child = element.args[0]
        if isinstance(get_proper_type(child), UninhabitedType):  # NoChildren
            return child
        # The same as ``ludic.types.Nested``
        inner = ctx.api.named_type("typing.Sequence", [child])
        item = UnionType.make_union([child, inner])
        sequence = ctx.api.named_type("typing.Sequence", [item])
        generator = ctx.api.named_type("typing.Iterator", [item])
        return UnionType.make_union([child, sequence, generator])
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


def _get_mapping_value_type(type_: Type) -> Type | None:
    """Get the type of the values of a mapping such as ``dict[str, str]``.

    A TypedDict is not one, because it has a type for each key.
    """
    proper_type = get_proper_type(type_)
    if isinstance(proper_type, Instance):
        for info in proper_type.type.mro:
            if info.fullname == "typing.Mapping":
                return map_instance_to_supertype(proper_type, info).args[1]
    return None


def _get_written_dicts(expr: Expression) -> list[DictExpr]:
    """Get the dictionaries written in a call, also with ``if`` or ``and``."""
    if isinstance(expr, DictExpr):
        return [expr]
    if isinstance(expr, ConditionalExpr):
        branches = [expr.if_expr, expr.else_expr]
    elif isinstance(expr, OpExpr) and expr.op in ("and", "or"):
        branches = [expr.left, expr.right]
    else:
        return []
    return [found for branch in branches for found in _get_written_dicts(branch)]


def _without_none(signature: CallableType, call: CallExpr) -> CallableType:
    """Do not expect ``None`` where a dictionary with known keys is written.

    For ``CSSProperties | None``, mypy only says that ``dict[str, str]`` is wrong. For
    ``CSSProperties``, it says which key.
    """
    attrs = get_proper_type(signature.arg_types[-1])
    assert isinstance(attrs, TypedDictType)
    changed: dict[str, Type] = {}
    for name, arg in zip(call.arg_names, call.args, strict=True):
        if name in attrs.items and isinstance(arg, DictExpr):
            expected = get_proper_type(attrs.items[name])
            if isinstance(expected, UnionType):
                rest = get_proper_type(remove_optional(expected))
                if isinstance(rest, TypedDictType):
                    changed[name] = rest
    if not changed:
        return signature
    items = [changed.get(name, type_) for name, type_ in attrs.items.items()]
    arg_types = [*signature.arg_types[:-1], attrs.copy_modified(item_types=items)]
    return signature.copy_modified(arg_types=arg_types)


def _with_free_names(signature: CallableType, call: CallExpr) -> CallableType:
    """Accept ``data_id`` like ``dataset`` and ``hx_on_click`` like ``hx_on``.

    A TypedDict cannot say that all names with a prefix are allowed, so the names used
    in the call are added to it.
    """
    attrs = get_proper_type(signature.arg_types[-1])
    assert isinstance(attrs, TypedDictType)
    dataset = attrs.items.get("dataset") if "classes" in attrs.items else None
    types = {
        "data_": dataset and _get_mapping_value_type(remove_optional(dataset)),
        "hx_on_": attrs.items.get("hx_on"),
    }
    items: dict[str, Type] = {**attrs.items}
    for name in filter(None, call.arg_names):
        for prefix, type_ in types.items():
            if type_ and name.startswith(prefix):
                items.setdefault(name, UnionType.make_union([type_, NoneTyp()]))
    if len(items) == len(attrs.items):
        return signature
    changed = TypedDictType(
        items, attrs.required_keys, attrs.readonly_keys, attrs.fallback
    )
    return signature.copy_modified(arg_types=[*signature.arg_types[:-1], changed])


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

    def get_function_signature_hook(
        self, fullname: str
    ) -> Callable[[FunctionSigContext], FunctionLike] | None:
        sym = self.lookup_fully_qualified(fullname)
        # Names defined in a function cannot be looked up. mypy does not call this
        # hook at all for a class passed as an argument, such as ``cls``.
        if sym is None or (
            isinstance(sym.node, TypeInfo) and sym.node.has_base(BASE_ELEMENT)
        ):
            return self.check_dicts
        return None

    def check_dicts(self, ctx: FunctionSigContext) -> FunctionLike:
        """Accept names with a prefix and improve the messages about dictionaries."""
        signature, call = ctx.default_signature, ctx.context
        if (
            not signature.unpack_kwargs
            or not isinstance(call, CallExpr)
            or not signature.is_type_obj()
            or not signature.type_object().has_base(BASE_ELEMENT)
        ):
            return signature
        signature = _with_free_names(_without_none(signature, call), call)
        if ARG_STAR2 in call.arg_kinds:
            return self._check_unpacked_mappings(ctx, signature, call)
        return signature

    def _check_unpacked_mappings(
        self, ctx: FunctionSigContext, signature: CallableType, call: CallExpr
    ) -> CallableType:
        """Report a mapping unpacked with ``**`` once instead of for each attribute.

        mypy compares the type of its values with every attribute that the call does
        not pass in another way. The attributes with an incompatible type become
        ``Any`` for this call, so mypy still checks everything else in it.
        """
        # mypy needs the types of the unpacked arguments to know what they fill in.
        types = {
            index: ctx.api.get_expression_type(call.args[index])
            for index, kind in enumerate(call.arg_kinds)
            if kind.is_star()
        }
        expanded = signature.with_unpacked_kwargs()
        actuals = map_actuals_to_formals(
            call.arg_kinds,
            call.arg_names,
            expanded.arg_kinds,
            expanded.arg_names,
            types.__getitem__,
        )
        arg_types = list(expanded.arg_types)

        for index, type_ in types.items():
            value_type = _get_mapping_value_type(type_)
            if call.arg_kinds[index] != ARG_STAR2 or value_type is None:
                continue
            incompatible = [
                formal
                for formal, expected in enumerate(expanded.arg_types)
                if index in actuals[formal]
                # The type is not known yet, so leave it to mypy.
                and not has_type_vars(expected)
                and not is_subtype(value_type, expected, options=self.options)
            ]
            if incompatible:
                ctx.api.fail(
                    f'Argument {index + 1} to "{signature.type_object().name}" has '
                    f'incompatible type "**{format_type_bare(type_, self.options)}"; '
                    f"declare it as {self._suggest_attrs(signature)}"
                    f"{self._suggest_none(signature, call.args[index])}",
                    call.args[index],
                    code=ARG_TYPE,
                )
            for formal in incompatible:
                arg_types[formal] = AnyType(TypeOfAny.from_error)

        return expanded.copy_modified(arg_types=arg_types)

    def _suggest_attrs(self, signature: CallableType) -> str:
        """Suggest types for a dict with some attributes of the element."""
        attrs = get_proper_type(signature.arg_types[-1])
        assert isinstance(attrs, TypedDictType)
        name = attrs.fallback.type.name
        if attrs.fallback.type.fullname.startswith("ludic."):
            # The same TypedDict without t-strings and None
            name = name.removeprefix("_").removesuffix("Of")
        sym = self.lookup_fully_qualified(GLOBAL_ATTRS)
        if (
            name != "GlobalAttrs"
            and sym is not None
            and isinstance(sym.node, TypeInfo)
            and sym.node.typeddict_type is not None
            and sym.node.typeddict_type.items.keys() <= attrs.items.keys()
        ):
            return f'"{name}", or as "GlobalAttrs" if all its attributes are global'
        return f'"{name}"'

    def _suggest_none(self, signature: CallableType, arg: Expression) -> str:
        """Suggest ``None`` instead of a dict that is only there to leave something out.

        The attributes of a component do not have to accept it.
        """
        attrs = get_proper_type(signature.arg_types[-1])
        assert isinstance(attrs, TypedDictType)
        for written in _get_written_dicts(arg):
            for key, value in written.items:
                name = key.value if isinstance(key, StrExpr) else ""
                expected = attrs.items.get(name)
                if expected and is_subtype(NoneTyp(), expected, options=self.options):
                    text = "..."
                    if isinstance(value, StrExpr) and value.value.isidentifier():
                        text = f'"{value.value}"'
                    return (
                        ", or leave an attribute out with None: "
                        f"{name}={text} if ... else None"
                    )
        return ""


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
