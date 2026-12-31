"""Calls exception handlers, for ``LudicApp`` and for FastAPI with ``add_ludic``."""

import inspect
from annotationlib import Format
from collections.abc import Awaitable, Callable
from functools import wraps
from types import UnionType
from typing import Any, get_args, get_type_hints

from starlette.applications import Starlette
from starlette.requests import HTTPConnection, Request
from starlette.websockets import WebSocket

from .requests import Request as LudicRequest
from .responses import (
    call_handler,
    create_response,
    extract_response_status_headers,
)


def _has_type(annotation: Any, type_: type[Any]) -> bool:
    is_union = isinstance(annotation, UnionType)
    return any(
        isinstance(item, type) and issubclass(item, type_)
        for item in (get_args(annotation) if is_union else (annotation,))
    )


def _get_exception_parameters(
    handler: Callable[..., Any], request: Request | WebSocket, exc: Exception
) -> dict[str, Any]:
    """Get the request and the exception for the parameters of a handler."""
    # A name that is imported only for type checkers must not hide the exception
    signature = inspect.signature(handler, annotation_format=Format.FORWARDREF)
    hints = get_type_hints(handler, format=Format.FORWARDREF)

    result: dict[str, Any] = {}
    others: list[str] = []
    for name, param in signature.parameters.items():
        annotation = hints.get(name, param.annotation)
        if _has_type(annotation, Exception):
            result[name] = exc
        elif _has_type(annotation, HTTPConnection):
            result[name] = request
        elif param.default is param.empty and param.kind not in (
            param.VAR_POSITIONAL,
            param.VAR_KEYWORD,
        ):
            others.append(name)

    if len(others) == 1:
        (name,) = others
        has_exc = any(value is exc for value in result.values())
        is_request = has_exc or (not result and name == "request")
        result[name] = request if is_request else exc
    else:
        result.update(zip(others, (request, exc), strict=False))
    return result


def get_status(exc: Exception) -> int:
    """Get the status of the exception, or 500 if it has none that can be sent.

    An error of a client for another service can have ``None`` or a text there.
    """
    status = getattr(exc, "status_code", None)
    return status if isinstance(status, int) and 100 <= status <= 599 else 500


def wrap_exception_handler(
    handler: Callable[..., Any],
    app: Starlette,
    get_status: Callable[[Exception], int] = get_status,
) -> Callable[[Any, Any], Awaitable[Any]]:
    """Let an exception handler of the app return the same as one of a request.

    See :meth:`ludic.web.LudicApp.add_exception_handler` for what it gets and returns.
    """

    @wraps(handler)
    async def wrapped_handler(request: Request | WebSocket, exc: Exception) -> Any:
        if type(request) is Request:
            # The error can come from a middleware, before the router is known
            request.scope.setdefault("router", app.router)
            request = LudicRequest(request.scope, request.receive)
        handler_kw = _get_exception_parameters(handler, request, exc)
        raw_response = await call_handler(handler, **handler_kw)
        if raw_response is None and isinstance(request, WebSocket):
            return None  # There can be nobody to send a response to
        content, status_code, headers = extract_response_status_headers(raw_response)
        if status_code is None:
            status_code = get_status(exc)
        return create_response(content, request, status_code, headers)

    return wrapped_handler
