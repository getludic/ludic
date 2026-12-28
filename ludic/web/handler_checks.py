"""Warnings about handlers of requests, turned on by ``ludic.checks``."""

import inspect
import warnings
from collections.abc import Callable, Container
from typing import Any

from ludic.checks import LudicWarning


class UnfilledParameterWarning(LudicWarning):
    """A request has a query parameter that the handler does not get."""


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
    code, scope = function.__code__, function.__globals__
    for name, param in inspect.signature(handler).parameters.items():
        if name in filled or name not in query:
            continue
        if param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
            continue
        missing = param.default is param.empty
        result = "so the call fails" if missing else "so it has its default value"
        warnings.warn_explicit(
            f"{function.__name__}() does not get {name!r} from the query of the URL, "
            f"{result}. Write {name}: str | None = None and convert the text.",
            UnfilledParameterWarning,
            code.co_filename,
            code.co_firstlineno,
            scope.get("__name__"),
            scope.setdefault("__warningregistry__", {}),
        )
