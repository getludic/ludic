"""Warnings about handlers of requests, turned on by ``ludic.checks``."""

import inspect
import os
import re
import warnings
from collections.abc import Callable, Container, Mapping
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from types import NoneType, UnionType
from typing import Annotated, Any, Final, get_args, get_origin, get_type_hints
from uuid import UUID

from starlette.convertors import Convertor, PathConvertor, StringConvertor

from ludic.checks import LudicWarning


class UnfilledParameterWarning(LudicWarning):
    """A request has a query parameter that the handler does not get."""


class PathParameterWarning(LudicWarning):
    """A handler declares a type, but it gets a text from the path."""


class PathValueWarning(LudicWarning):
    """A parameter of a path is probably a mistake: it is ``None`` or has a query."""


_LUDIC: Final = f"{Path(__file__).parents[1]}{os.sep}"
_QUERY: Final = re.compile(r"\?[\w.\[\]-]+=")
# What to write in the path. The other types have to be converted in the handler.
_PATH_TYPES: Final = {int: "int", float: "float", UUID: "uuid"}
_OTHER_TYPES: Final = (bool, Decimal, date, datetime, time)


def _warn(function: Any, message: str, category: type[LudicWarning]) -> None:
    """Warn at the place where the function is defined."""
    code, scope = function.__code__, function.__globals__
    warnings.warn_explicit(
        message,
        category,
        code.co_filename,
        code.co_firstlineno,
        scope.get("__name__"),
        scope.setdefault("__warningregistry__", {}),
    )


def _get_type(annotation: Any) -> Any:
    """Get the type without metadata and without ``None``."""
    if get_origin(annotation) is Annotated:
        return _get_type(get_args(annotation)[0])
    if get_origin(annotation) is UnionType:
        types = [arg for arg in get_args(annotation) if arg is not NoneType]
        return _get_type(types[0]) if len(types) == 1 else annotation
    return annotation


def check_path(
    handler: Callable[..., Any],
    path: str,
    convertors: Mapping[str, Convertor[Any]],
) -> None:
    """Warn if a parameter of the path is a text, but the handler wants another type."""
    function: Any = getattr(handler, "__func__", handler)
    # A decorator can convert the values before it calls the function
    if not inspect.isfunction(function) or hasattr(function, "__wrapped__"):
        return
    try:
        parameters = inspect.signature(function).parameters
        hints = get_type_hints(function, include_extras=True)
    except Exception:  # For example a class that is defined later
        return
    if any(name not in parameters for name in convertors):
        return  # The handler does not get any of them

    for name, convertor in convertors.items():
        type_ = _get_type(hints.get(name))
        if type(convertor) not in (StringConvertor, PathConvertor):
            continue
        if type_ in _PATH_TYPES:
            advice = f"Write {{{name}:{_PATH_TYPES[type_]}}} in the path."
        elif type_ in _OTHER_TYPES:
            advice = f"Write {name}: str and convert it."
        else:
            continue
        _warn(
            function,
            f"{function.__name__}() gets {name!r} from the path {path!r} as a text, "
            f"not as {type_.__name__}. {advice}",
            PathParameterWarning,
        )


def check_query(
    handler: Callable[..., Any], filled: Container[str], query: Container[str]
) -> None:
    """Warn if the query has a parameter that the handler takes, but does not get.

    The default value of a parameter can be there for another reason, so this waits for
    a request that really has it.
    """
    function: Any = inspect.unwrap(getattr(handler, "__func__", handler))
    if not inspect.isfunction(function):
        return
    for name, param in inspect.signature(handler).parameters.items():
        if name in filled or name not in query:
            continue
        if param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
            continue
        missing = param.default is param.empty
        result = "so the call fails" if missing else "so it has its default value"
        _warn(
            function,
            f"{function.__name__}() does not get {name!r} from the query of the URL, "
            f"{result}. Write {name}: str | None = None and convert the text.",
            UnfilledParameterWarning,
        )


def check_path_params(params: Mapping[str, Any]) -> None:
    """Warn about ``None`` and about a query, which belongs after the address."""
    for name, value in params.items():
        if value is None:
            message = (
                f"The address has {name}=None, so its path has the text 'None'. Is it "
                "an object that is not saved yet?"
            )
        elif isinstance(value, str) and (match := _QUERY.search(value)):
            path, query = value[: match.start()], value[match.start() :]
            message = (
                f"The address has {name}={value!r}, where the '?' is quoted, because "
                f"it is a part of the path. If {query!r} is a query, add it after the "
                f'address: f"{{request.url_path_for(..., {name}={path!r})}}{query}".'
            )
        else:
            continue
        warnings.warn(message, PathValueWarning, skip_file_prefixes=(_LUDIC,))
