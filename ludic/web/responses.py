import inspect
from collections.abc import Callable, Mapping
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from string.templatelib import Template
from types import NoneType, UnionType
from typing import (
    Annotated,
    Any,
    Literal,
    NewType,
    TypeAliasType,
    get_args,
    get_origin,
    get_type_hints,
)
from uuid import UUID

from starlette._utils import is_async_callable
from starlette.background import BackgroundTask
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

from ludic import checks
from ludic.base import BaseElement, call_with_context, render_element
from ludic.contexts import is_javascript
from ludic.elements import Blank
from ludic.format import RenderedHTML, format_source, get_source_language, is_expanded
from ludic.styles.linked import rendering_response
from ludic.types import AnyChildren, Nested, Safe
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


async def run_in_threadpool_safe[T, **P](
    func: Callable[P, T], *args: P.args, **kwargs: P.kwargs
) -> T:
    """Run a synchronous function in a thread pool.

    With t-strings in Python 3.14, we no longer need the FormatContext
    wrapper, simplifying this function significantly.
    """
    response: T = await run_in_threadpool(func, *args, **kwargs)
    return response


def _read_content(content: Any) -> Any:
    """Change an iterator to a list, so it can be read twice, and mark finished HTML."""
    if isinstance(content, RenderedHTML):
        return Safe(content)
    is_iterator = hasattr(type(content), "__next__") and is_expanded(type(content))
    return list(content) if is_iterator else content


async def call_handler(handler: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """Call the handler of a request, in a thread if it is not asynchronous.

    A generator runs there too, because it can wait for a database.
    """

    def read(response: Any) -> Any:
        if isinstance(response, tuple) and response:
            content = _read_content(response[0])
            # A named tuple stays as it is if there is nothing to read
            is_same = content is response[0]
            return response if is_same else (content, *response[1:])
        return _read_content(response)

    if is_async_callable(handler):
        return read(await handler(*args, **kwargs))
    return await run_in_threadpool_safe(lambda: read(handler(*args, **kwargs)))


def has_element(content: Any) -> bool:
    """Check if it is an element, a t-string or finished HTML, or a list with one."""
    if isinstance(content, list | tuple):
        return any(map(has_element, content))
    if is_javascript(content):  # It is safe, but it is not HTML
        return False
    return isinstance(content, BaseElement | Template | Safe)


def _read_items(content: Any) -> Any:
    """Change generators and other collections in the content to lists, at any depth."""
    if is_expanded(type(content)) and not isinstance(content, Template):
        return [_read_items(item) for item in content]
    return content


class _Content(Blank[Any]):
    """What a handler returned, kept as it is for a response with JavaScript or CSS."""

    def __init__(self, content: Any) -> None:
        content = _read_items(content)
        super().__init__(content)
        self.content = content


def has_template(content: Any) -> bool:
    """Check if there is a t-string in what a handler returned, also in a list."""
    if isinstance(content, _Content):
        content = content.content
    if isinstance(content, list):
        return any(map(has_template, content))
    return isinstance(content, Template)


def get_element(content: Any, accepts_empty: bool = True) -> BaseElement | None:
    """Get what to render for an element, a t-string, `Safe` or a list of elements.

    Args:
        content: What a handler returned, without the status and the headers.
        accepts_empty: Whether a list without anything to render is an empty page.

    Returns:
        The element, or None if the content is something else.
    """
    if isinstance(content, BaseElement):
        return content
    is_empty = (
        accepts_empty
        and isinstance(content, list)
        and not any(item is not None for item in content)
    )
    if is_empty or (
        isinstance(content, list | Template | Safe) and has_element(content)
    ):
        return _Content(content)
    return None


def is_from_htmx(request: Request | WebSocket) -> bool:
    return request.headers.get("HX-Request") == "true"


def get_empty_response(
    request: Request | WebSocket,
    status_code: int | None = None,
    headers: Headers | None = None,
) -> Response:
    """Get the response for a handler that returned None.

    The status is 204, for which htmx leaves the page as it is. A ``DELETE`` request
    from htmx gets 200, so the empty response replaces what was deleted.
    """
    if not status_code:
        is_deleted = request.scope.get("method") == "DELETE" and is_from_htmx(request)
        status_code = 200 if is_deleted else 204
    return Response(status_code=status_code, headers=headers)


def extract_response_status_headers[T](
    raw_response: T, status_code: int | None = None, headers: Headers | None = None
) -> tuple[T, int | None, Headers | None]:
    """Extracts status code and headers from response if it is a tuple."""
    if isinstance(raw_response, tuple):
        match raw_response:
            case (_, Mapping() as headers_only):
                headers = ds.Headers(headers_only)
            case (_, int() | None as status_code):
                pass
            case (_, int() | None as status_code, Mapping() | None as all_headers):
                headers = ds.Headers(all_headers)
            case _:
                types = ", ".join(type(item).__name__ for item in raw_response)
                raise ValueError(
                    f"Invalid response tuple: ({types}). Return (element, status), "
                    "(element, headers) or (element, status, headers) in this order, "
                    "and Blank(...) for several elements."
                )
        raw_response = raw_response[0]

    return raw_response, status_code, headers


def create_response(
    content: Any,
    request: Request | WebSocket,
    status_code: int | None = None,
    headers: Headers | None = None,
) -> Response:
    """Create the response for what a handler returned, without its status and headers.

    Handlers of requests and of exceptions use it, so they can return the same things.
    """
    response: Response
    if (element := get_element(content)) is not None:
        # The handler can return the same element again, so the request must not stay in
        # its context. The element is rendered when the response is created.
        response, _ = call_with_context(
            element,
            lambda: LudicResponse(
                element, status_code=status_code or 200, headers=headers
            ),
            {"request": request},
        )
    elif isinstance(content, str | bool | int | float):
        response = PlainTextResponse(
            str(content), status_code=status_code or 200, headers=headers
        )
    elif isinstance(content, Response):
        response = content
    elif content is None:
        response = get_empty_response(request, status_code, headers)
    else:
        raise ValueError(
            f"Invalid response type: {type(content)}. Return an element, a "
            "t-string, a list of elements, a text, None or a Response, such as "
            "JSONResponse(...) for data."
        )

    return response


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
    raw_response = await call_handler(handler, **handler_kw)
    raw_response, status_code, headers = extract_response_status_headers(
        raw_response, status_code, headers
    )

    return create_response(raw_response, request, status_code, headers)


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
    if isinstance(type_, UnionType):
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
            elif isinstance(
                origin := get_origin(annotation) or annotation, type
            ) and issubclass(origin, BaseParser):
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

    # They are on only during development, see ``ludic.checks``.
    if BaseElement._init_element is not checks._init_element and request.query_params:
        from .handler_checks import check_query

        check_query(handler, handler_kwargs, request.query_params)

    return handler_kwargs


class LudicResponse(HTMLResponse):
    """Response with an element, a t-string, a text or a list of them.

    A text is escaped, like among the children of an element. The result of
    ``to_html()`` is HTML. Bytes are sent as they are, because they are already encoded.

    With a content type of JavaScript, JSON or CSS, the values of a t-string are data
    in this language. With others, they are escaped for HTML, which is not safe in a
    script. Browsers would run such a response in ``<script src>`` if somebody forgot
    the type, so it has the header ``X-Content-Type-Options: nosniff``.
    """

    def __init__(
        self,
        content: Nested[AnyChildren | None] | bytes | memoryview = None,
        status_code: int = 200,
        headers: Mapping[str, str] | None = None,
        media_type: str | None = None,
        background: BackgroundTask | None = None,
    ) -> None:
        type_ = Headers(headers).get("content-type") or media_type or self.media_type
        self._type = type_ or ""
        content = _read_items(content)
        super().__init__(content, status_code, headers, media_type, background)
        if has_template(content) and get_source_language(self._type) is None:
            self.headers.setdefault("x-content-type-options", "nosniff")

    def render(self, content: Nested[AnyChildren | None] | bytes | memoryview) -> bytes:
        if isinstance(content, bytes | memoryview):
            return bytes(content)
        if isinstance(content, RenderedHTML):
            return content.encode("utf-8")
        source = content.content if isinstance(content, _Content) else content
        if is_expanded(type(source)):
            text = format_source(source, self._type)
            if text is not None:
                return text.encode("utf-8")
        element: Any = content if hasattr(content, "to_html") else Blank(content)
        with rendering_response():
            return render_element(element).encode("utf-8")
