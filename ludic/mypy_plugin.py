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
    FuncDef,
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
    TypeVarType,
    UnpackType,
    get_proper_type,
    has_type_vars,
)

T = TypeVar("T")
CB = Callable[[T], None] | None

BASE_ELEMENT = "ludic.base.BaseElement"
GLOBAL_ATTRS = "ludic.attrs.GlobalAttrs"

BLACKLISTED_ELEMENTS = {
    "ludic.components.Component",
    "ludic.components.ComponentStrict",
    "ludic.web.endpoints.Endpoint",
}


def is_component_base(info: TypeInfo) -> bool:
    """Check if this is a subclass of a Ludic element."""
    return info.fullname in (
        "ludic.elements.Element",
        "ludic.elements.ElementStrict",
        "ludic.components.Component",
        "ludic.components.ComponentStrict",
    )


def _find_valid_base(node: TypeInfo) -> Instance | None:
    for base in node.bases:
        if not hasattr(base, "type") or not isinstance(base.type, TypeInfo):
            continue
        if not hasattr(base, "args") or not isinstance(base.args, list | tuple):
            continue
        if is_component_base(base.type) and any(
            not isinstance(arg, TypeVarType) for arg in base.args
        ):
            return base
    return None


def _extract_args_type(ctx: ClassDefContext, base: Instance) -> Type | None:  # noqa
    if not hasattr(base, "type") or not isinstance(base.type, TypeInfo):
        ctx.api.fail(f"Base class {base} does not have a valid TypeInfo.", ctx.cls)
        return None
    if not hasattr(base, "args") or not isinstance(base.args, list | tuple):
        ctx.api.fail(f"Base class {base} does not have valid args.", ctx.cls)
        return None
    if not hasattr(base.type, "name"):
        ctx.api.fail(f"Base class {base} type does not have a name attribute.", ctx.cls)
        return None
    if len(base.args) == 0:
        ctx.api.fail(f"Base class {base} has no type arguments.", ctx.cls)
        return None
    try:
        match base.type.name:
            case "Element" | "Component":
                arg = base.args[0]
                if isinstance(arg, Type):
                    return arg
                ctx.api.fail(
                    f"Base class {base} first arg is not a Type.",
                    ctx.cls,
                )
                return None
            case "ElementStrict" | "ComponentStrict":
                if len(base.args) < 1:
                    ctx.api.fail(
                        f"Base class {base} does not have enough type arguments.",
                        ctx.cls,
                    )
                    return None
                tuple_instance = ctx.api.builtin_type("builtins.tuple")
                return UnpackType(
                    TupleType(
                        list(base.args[:-1]),
                        tuple_instance,
                    )
                )
            case _:
                return None
    except Exception as exc:
        ctx.api.fail(f"Error processing base class {base}: {exc}", ctx.cls)
        return None


def _extract_kwargs_type(ctx: ClassDefContext, base: Instance) -> Type | None:
    if len(base.args) == 0:
        ctx.api.fail(f"Base class {base} has no type arguments for kwargs.", ctx.cls)
        return None
    try:
        last_arg = base.args[-1]
        if isinstance(last_arg, TypeVarType):
            return AnyType(TypeOfAny.special_form)
        return last_arg
    except Exception as exc:
        ctx.api.fail(
            f"Error processing kwargs type for base class {base}: {exc}",
            ctx.cls,
        )
        return None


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


class LudicPlugin(Plugin):
    def get_base_class_hook(self, fullname: str) -> "CB[ClassDefContext]":
        sym = self.lookup_fully_qualified(fullname)
        if sym and isinstance(sym.node, TypeInfo):
            if is_component_base(sym.node):
                return add_init_hook
        return None

    def get_function_signature_hook(
        self, fullname: str
    ) -> Callable[[FunctionSigContext], FunctionLike] | None:
        sym = self.lookup_fully_qualified(fullname)
        # Names defined in a function cannot be looked up. mypy does not call this
        # hook at all for a class passed as an argument, such as ``cls``.
        if sym is None or (
            isinstance(sym.node, TypeInfo) and sym.node.has_base(BASE_ELEMENT)
        ):
            return self.check_unpacked_mappings
        return None

    def check_unpacked_mappings(self, ctx: FunctionSigContext) -> FunctionLike:
        """Report a mapping unpacked with ``**`` once instead of for each attribute.

        mypy compares the type of its values with every attribute that the call does
        not pass in another way. The attributes with an incompatible type become
        ``Any`` for this call, so mypy still checks everything else in it.
        """
        signature, call = ctx.default_signature, ctx.context
        if (
            not signature.unpack_kwargs
            or not isinstance(call, CallExpr)
            or ARG_STAR2 not in call.arg_kinds
            or not signature.is_type_obj()
            or not signature.type_object().has_base(BASE_ELEMENT)
        ):
            return signature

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
                    f"declare it as {self._suggest_attrs(signature)}",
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


def add_init_hook(ctx: ClassDefContext) -> None:
    """Add a dummy __init__() to a model and record it is generated."""
    node = ctx.cls.info
    if "__init__" in node.names or node.fullname in BLACKLISTED_ELEMENTS:
        return
    base = _find_valid_base(node)
    if base is None:
        return
    args_type = _extract_args_type(ctx, base)
    if args_type is None:
        return
    kwargs_type = _extract_kwargs_type(ctx, base)
    if kwargs_type is None:
        return
    args_var = Var("args", args_type)
    args_arg = Argument(
        variable=args_var,
        type_annotation=args_type,
        initializer=None,
        kind=ARG_STAR,
    )
    kwargs_var = Var("kwargs", kwargs_type)
    kwargs_arg = Argument(
        variable=kwargs_var,
        type_annotation=kwargs_type,
        initializer=None,
        kind=ARG_STAR2,
    )
    add_method(ctx, "__init__", [args_arg, kwargs_arg], NoneTyp())
    _unpack_kwargs(node)
    ctx.cls.info.metadata.setdefault("ludic", {})["generated_init"] = True


def plugin(version: str) -> type[LudicPlugin]:
    return LudicPlugin
