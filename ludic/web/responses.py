import inspect
from collections.abc import Callable
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from types import NoneType, UnionType
from typing import (
    Annotated,
    Any,
    Literal,
    NewType,
    ParamSpec,
    TypeAliasType,
    TypeVar,
    Union,
    get_args,
    get_origin,
    get_type_hints,
)
from uuid import UUID

from starlette._utils import is_async_callable
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import FormData, Headers, QueryParams
from starlette.requests import Request
from starlette.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
    StreamingResponse,
)
from starlette.websockets import WebSocket

from ludic.base import BaseElement, call_with_context, render_element
from ludic.web import datastructures as ds
from ludic.web.parsers import BaseParser

__all__ = (
    "LudicResponse",
    "Response",
    "HTMLResponse",
    "JSONResponse",
    "PlainTextResponse",
    "FileResponse",
    "StreamingResponse",
    "RedirectResponse",
)

T = TypeVar("T")
P = ParamSpec("P")


async def run_in_threadpool_safe(
    func: Callable[P, T], *args: P.args, **kwargs: P.kwargs
) -> T:
    def func_wrapped(*args: P.args, **kwargs: P.kwargs) -> T:
        with BaseElement.formatter:
            return func(*args, **kwargs)

    response: T = await run_in_threadpool(func_wrapped, *args, **kwargs)
    return response


def extract_response_status_headers(
    raw_response: T, status_code: int | None = None, headers: Headers | None = None
) -> tuple[T, int | None, Headers | None]:
    """Extracts status code and headers from response if it is a tuple."""
    if isinstance(raw_response, tuple):
        if len(raw_response) == 2:
            raw_response, status_or_headers = raw_response
            if isinstance(status_or_headers, dict):
                headers = ds.Headers(status_or_headers)
            else:
                status_code = status_or_headers
        elif len(raw_response) == 3:
            raw_response, status_code, headers = raw_response
            headers = ds.Headers(headers)
        else:
            raise ValueError(f"Invalid response tuple: {raw_response}")

    return raw_response, status_code, headers


async def prepare_response(
    handler: Callable[..., Any],
    request: Request,
    status_code: int | None = None,
    headers: Headers | None = None,
) -> Response:
    """Prepares response for the given handler and request.

    Args:
        handler: The handler to prepare the response for.
        request: The request to prepare the response for.
        status_code: The status code to use for the response.
        headers: The headers to use for the response.

    Returns:
        The prepared response.
    """
    handler_kw = await extract_from_request(handler, request)
    is_async = is_async_callable(handler)

    if is_async:
        with BaseElement.formatter:
            raw_response = await handler(**handler_kw)
    else:
        raw_response = await run_in_threadpool_safe(handler, **handler_kw)

    raw_response, status_code, headers = extract_response_status_headers(
        raw_response, status_code, headers
    )

    response: Response
    if isinstance(raw_response, BaseElement):
        # The handler can return the same element again, so the request must not stay in
        # its context. The element is rendered when the response is created.
        response, _ = call_with_context(
            raw_response,
            lambda: LudicResponse(
                raw_response, status_code=status_code or 200, headers=headers
            ),
            {"request": request},
        )
    elif isinstance(raw_response, str | bool | int | float):
        response = PlainTextResponse(
            str(raw_response), status_code=status_code or 200, headers=headers
        )
    elif isinstance(raw_response, Response):
        response = raw_response
    elif raw_response is None:
        response = Response(status_code=status_code or 204, headers=headers)
    else:
        raise ValueError(f"Invalid response type: {type(raw_response)}")

    return response


def _can_be_text(type_: Any) -> bool:
    """Check if a text from the query can stand for a value of the type."""
    if isinstance(type_, NewType):
        return _can_be_text(type_.__supertype__)
    if isinstance(type_, TypeAliasType):
        try:
            return _can_be_text(type_.__value__)
        except Exception:  # For example a name that only type checkers know
            return False
    if get_origin(type_) is Annotated:
        return _can_be_text(type_.__origin__)
    if get_origin(type_) in (UnionType, Union):
        return any(map(_can_be_text, get_args(type_)))
    if isinstance(type_, type) and issubclass(type_, str | Enum):
        return True
    types = (int, float, bool, Decimal, date, datetime, time, UUID, Any, object)
    return get_origin(type_) is Literal or type_ in types


async def extract_from_request(  # noqa
    handler: Callable[..., Any],
    request: Request | WebSocket,
) -> dict[str, Any]:
    """Extracts parameters for given handler from the request.

    This function scans the signature of the handler and tries to extract
    the parameters from the request. It passes them to the handler as
    keyword arguments.
    """
    parameters = inspect.signature(handler).parameters
    handler_kwargs: dict[str, Any] = {}
    type_hints = get_type_hints(handler)

    # Only those that the handler declares. ``**kwargs`` does not get the others.
    for key, value in request.path_params.items():
        if key in parameters:
            handler_kwargs[key] = value

    for name, param in parameters.items():
        annotation = type_hints.get(name, param.annotation)
        # Defensive: skip if annotation is inspect._empty
        if annotation is inspect._empty:
            continue
        try:
            # Defensive: issubclass only if annotation is a class
            if isinstance(request, WebSocket):
                if isinstance(annotation, type) and issubclass(annotation, WebSocket):
                    handler_kwargs[name] = request
            elif (
                (origin := get_origin(annotation)) is not None
                and isinstance(origin, type)
                and issubclass(origin, BaseParser)
            ):
                # The request is closed with its files after the response is sent.
                handler_kwargs[name] = annotation(await request.form())
            elif isinstance(annotation, UnionType):
                args = get_args(annotation)
                # Defensive: Only allow Optional[X] (X | NoneType)
                if not (args and len(args) == 2 and args[1] is NoneType):
                    raise TypeError(
                        f"Request handler has an invalid signature: {annotation!r}"
                    )
                # A path parameter wins. A missing query parameter is None unless the
                # handler declares a default, which applies when nothing is passed.
                is_text = _can_be_text(args[0])
                value = request.query_params.get(name) if is_text else None
                if name not in handler_kwargs and (
                    value is not None or param.default is param.empty
                ):
                    handler_kwargs[name] = value
            elif isinstance(annotation, type) and issubclass(annotation, FormData):
                handler_kwargs[name] = await request.form()
            elif isinstance(annotation, type) and issubclass(annotation, Request):
                handler_kwargs[name] = request
            elif isinstance(annotation, type) and issubclass(annotation, QueryParams):
                handler_kwargs[name] = request.query_params
            elif isinstance(annotation, type) and issubclass(annotation, Headers):
                handler_kwargs[name] = request.headers
        except Exception as exc:
            raise TypeError(
                f"Error extracting parameter '{name}' "
                f"with annotation {annotation!r}: {exc}"
            ) from exc

    return handler_kwargs


class LudicResponse(HTMLResponse):
    """Response class for Ludic components."""

    def render(self, content: BaseElement) -> bytes:
        return render_element(content).encode("utf-8")
