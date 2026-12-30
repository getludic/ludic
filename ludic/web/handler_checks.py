"""Warnings about handlers of requests, turned on by ``ludic.checks``."""

import inspect
import re
import warnings
from collections.abc import Callable, Container, Mapping
from dataclasses import is_dataclass
from datetime import date, datetime
from types import UnionType
from typing import Any, Final, is_typeddict

from starlette.convertors import PathConvertor, StringConvertor

from ludic.checks import (
    LudicWarning,
    PathValueWarning,
    UnfilledParameterWarning,
    warn_caller,
)

from .endpoints import METHODS
from .exceptions import NotFoundError
from .responses import _get_parameters, _read_path
from .routing import Route

_FORMS: Final = ("application/x-www-form-urlencoded", "multipart/form-data")
_QUERY: Final = re.compile(r"\?[\w.\[\]-]+=")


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


def check_query(
    handler: Callable[..., Any], filled: Mapping[str, Any], query: Container[str]
) -> None:
    """Warn if the query has a parameter that the handler takes, but does not get.

    The default value of a parameter can be there for another reason, so this waits for
    a request that really has it.
    """
    function: Any = inspect.unwrap(getattr(handler, "__func__", handler))
    if not inspect.isfunction(function):
        return
    known = _get_parameters(handler)
    for name, param in inspect.signature(handler).parameters.items():
        if name not in query or name.startswith("_") or known[name].is_from_query:
            continue
        if filled.get(name) is not None:  # A type that a text cannot be has ``None``
            continue
        if param.kind not in (param.POSITIONAL_OR_KEYWORD, param.KEYWORD_ONLY):
            continue
        missing = param.default is param.empty
        if missing and hasattr(handler, "__wrapped__"):
            continue  # The decorator can give it, and a default would open it to all
        result = "so the call fails" if missing else "so it has its default value"
        advice = (
            f'Write {name}: str = "" or another type that forms can convert, or read '
            "it from params: QueryParams."
        )
        if isinstance(type_ := known[name].annotation, UnionType):
            result = f"because a text cannot be {type_}"
            advice = "If it should come from there, read it from params: QueryParams."
        _warn(
            function,
            f"{function.__name__}() does not get {name!r} from the query of the URL, "
            f"{result}. {advice}",
            UnfilledParameterWarning,
        )


def check_body(
    handler: Callable[..., Any], request: Any, missing: str | None = None
) -> None:
    """Warn if a ``Parser`` gets JSON, or a value of the query is in the body."""
    function: Any = inspect.unwrap(getattr(handler, "__func__", handler))
    headers = request.headers
    type_ = headers.get("content-type", "").partition(";")[0].strip().lower()
    is_json = type_.endswith(("/json", "+json"))
    has_body = headers.get("content-length", "0") != "0"
    has_body = has_body or "transfer-encoding" in headers
    is_wrong = is_json or (missing and type_ in _FORMS)
    if not (is_wrong and has_body and inspect.isfunction(function)):
        return
    result = f"reads {missing!r} from the path or the query and not from the body."
    if not missing:
        result = (
            "gets an empty form, because Parser does not read JSON. In htmx, leave out "
            "the extension json-enc. In fetch, send body: new FormData(form) without a "
            "Content-Type."
        )
    advice = (
        f"JSON, write async def {function.__name__}(request: Request) and "
        "await request.json()."
        if is_json
        else f"a form, move {missing!r} to class Data(Attrs), and write "
        "data: Parser[Data] and data.validate()."
    )
    message = f"{function.__name__}() {result} For {advice}"
    _warn(function, message, UnfilledParameterWarning)


def explain_missing(handler: Callable[..., Any], error: TypeError) -> None:
    """Raise an error that says what to write if the call had too few arguments.

    Only the error of Python knows what a decorator gave, so the names are from there.
    """
    function = inspect.unwrap(getattr(handler, "__func__", handler))
    if not str(error).startswith(f"{getattr(function, '__qualname__', '')}() missing "):
        return
    messages, known = [], _get_parameters(handler)
    for name in re.findall(r"'(\w+)'", str(error)):
        type_ = known[name].field.type if name in known else None
        advice = "it. Write request: Request and get it in the handler."
        if is_typeddict(type_) or is_dataclass(type_) or hasattr(type_, "model_fields"):
            cls = getattr(type_, "__name__", type_)
            advice = (
                f"a class from the request. For a form, write class {cls}(Attrs), "
                f"{name}: Parser[{cls}] and {name}.validate()."
            )
        messages.append(
            f"{function.__name__}() needs {name!r}, and Ludic does not fill {advice}"
        )
    raise TypeError(" ".join(messages)) from error


def _has_text(value: Any) -> bool:
    """Check if Python writes the value as a person would, unlike a record or a list.

    The records of pydantic and Django have a text, but it is not for an address.
    """
    cls: Any = type(value)
    is_record = hasattr(cls, "model_fields") or hasattr(cls, "_meta")
    is_number = isinstance(value, int | float | complex)
    return is_number or not (is_record or cls.__str__ is object.__str__)


def _get_refusing_type(endpoint: Any, name: str, value: Any) -> Any:
    """Get the type of the handler that cannot read what the link writes.

    It is ``None`` if one of the methods can read it, or if that is not sure: only a
    function of the application knows, or it is a text, which a script can replace.
    """
    route = getattr(endpoint, "route", None)
    if isinstance(value, str) or not isinstance(route, Route):
        return None
    if type(route.param_convertors.get(name)) not in (StringConvertor, PathConvertor):
        return None
    handlers = [endpoint]
    if inspect.isclass(endpoint):
        handlers = [getattr(endpoint, method.lower(), None) for method in METHODS]
    refusing = None
    for handler in filter(None, handlers):
        type_ = None
        try:
            if (parameter := _get_parameters(handler).get(name)) is None:
                continue
            type_ = parameter.field.type
            if not parameter.field.functions:
                _read_path(name, parameter, str(value))
            return None
        except NotFoundError:
            refusing = type_
        except Exception:  # For example a class that is defined later
            return None
    return refusing


def check_path_params(endpoint: Any, params: Mapping[str, Any], written: str) -> None:
    """Warn about values that the handler does not get back from the address.

    They are ``None``, a whole object, a query, which belongs after the address, and a
    type that the handler cannot read, such as a ``datetime`` for a ``date``.

    Args:
        endpoint: The handler or its name.
        params: The parameters of the path.
        written: The path with them. An own convertor can write an object well.
    """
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
        elif not _has_text(value) and str(value) in written:
            advice = f'{name}["id"]' if isinstance(value, Mapping) else f"{name}.id"
            message = (
                f"The address has the whole {type(value).__name__} as {name!r}, and "
                "the handler cannot read that. Write what the handler reads, such as "
                f"{name}={advice}."
            )
        elif str(value) in written and (
            type_ := _get_refusing_type(endpoint, name, value)
        ):
            message = (
                f"The address has the text {str(value)!r} as {name!r}, and the handler "
                f"cannot read it as {getattr(type_, '__name__', type_)}, so the link "
                "leads to an error 404."
            )
            if type_ is date and isinstance(value, datetime):
                message += f" Write only the date, such as {name}=created_at.date()."
        else:
            continue
        warn_caller(message, PathValueWarning)
