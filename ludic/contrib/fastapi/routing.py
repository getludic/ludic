import functools
import inspect
from collections.abc import (
    AsyncIterator,
    Callable,
    Coroutine,
    Iterable,
    Iterator,
    Mapping,
)
from contextlib import suppress
from contextvars import ContextVar
from string.templatelib import Template
from types import NoneType, UnionType
from typing import Annotated, Any, TypeAliasType, get_args, get_origin

from fastapi import Depends, Request, routing
from fastapi._compat import lenient_issubclass
from fastapi.datastructures import Default, DefaultPlaceholder
from fastapi.dependencies.utils import (
    get_typed_return_annotation,
    get_typed_signature,
)
from fastapi.routing import APIRoute
from fastapi.utils import is_body_allowed_for_status_code
from starlette.datastructures import Headers
from starlette.responses import HTMLResponse, JSONResponse, Response
from starlette.routing import get_name

from ludic.base import BaseElement
from ludic.format import get_source_language
from ludic.types import Safe
from ludic.web.function_checks import reading_at_start
from ludic.web.parsers import BaseParser, read_class
from ludic.web.requests import Request as LudicRequest
from ludic.web.responses import (
    LudicResponse,
    call_handler,
    extract_response_status_headers,
    get_element,
    get_empty_response,
    get_sent_query,
    has_element,
    has_template,
    is_from_htmx,
)

_RESPONSE = "ludic.response"


async def _remember_response(request: Request, response: Response) -> None:
    """Remember the response in which the handler and dependencies set headers."""
    request.scope[_RESPONSE] = response


_REMEMBER_RESPONSE = Depends(_remember_response)


# The request of the route, which FastAPI does not give to the handler
_REQUEST: ContextVar[Request | None] = ContextVar("request", default=None)
_IS_NONE = "ludic.is_none"
_SOURCE_TYPE = "ludic.source_type"
_NOSNIFF = "x-content-type-options"


def _create_response(
    request: Request | None,
    element: BaseElement | None,
    status_code: int | None,
    headers: Headers | None,
    route_status: int | None,
) -> Response:
    """Create the response with HTML, or an empty one if the element is None.

    It has the headers, cookies and the status that the handler and dependencies set in
    the parameter ``response``. FastAPI adds them only to data. What the handler
    returned in a tuple wins over them.

    A t-string has the type of the response class if that is JavaScript or CSS.
    Browsers run a script with the type of HTML too, so its values must be data.
    """
    if request is None:  # Called in a test, or by a route class with its own handler
        status_code = status_code or route_status
        if element is None:
            return Response(status_code=status_code or 204, headers=headers)
        return LudicResponse(element, status_code or 200, headers)

    given: Response = request.scope[_RESPONSE]
    status_code = status_code or given.status_code or route_status
    result: Response
    if element is None or not is_body_allowed_for_status_code(status_code):
        result = get_empty_response(request, status_code, headers)
    else:
        # The values of a t-string are written for this type, so it cannot come later
        content_type = given.headers.get("content-type")
        class_type = request.scope[_SOURCE_TYPE] if has_template(element) else None
        media_type = content_type or class_type
        result = LudicResponse(element, status_code or 200, headers, media_type)
        if content_type and "content-type" not in (headers or {}):
            result.headers["content-type"] = content_type
        # The one of `LudicResponse` must not win over the one of the application
        if _NOSNIFF in given.headers and _NOSNIFF not in (headers or {}):
            del result.headers[_NOSNIFF]

    names = {name for name, _ in result.raw_headers} - {b"set-cookie"}
    names |= {b"content-length", b"content-type"}
    result.raw_headers += [item for item in given.raw_headers if item[0] not in names]
    return result


def _get_source_type(route: APIRoute) -> str | None:
    """Get the media type of the response class if it is JavaScript or CSS.

    The class can also come from a router or the application. New versions of FastAPI
    have it in a context while they create the handler, and older ones in the route.
    """
    context = getattr(routing, "_effective_route_context_var", None)
    effective: Any = context.get() if context else None
    is_own = getattr(effective, "original_route", None) is route
    cls: Any = effective.response_class if is_own else route.response_class
    if isinstance(cls, DefaultPlaceholder):
        cls = cls.value
    media_type = getattr(cls, "media_type", None) or ""
    return media_type if get_source_language(media_type) in ("js", "css") else None


def _get_members(annotation: Any) -> Iterator[Any]:
    """Get the types of a union, or the type itself."""
    if isinstance(annotation, TypeAliasType):
        yield from _get_members(annotation.__value__)
    elif (origin := get_origin(annotation)) is Annotated:
        yield from _get_members(annotation.__origin__)
    elif origin is UnionType:
        for type_ in get_args(annotation):
            yield from _get_members(type_)
    else:
        yield annotation


def _get_types(annotation: Any) -> Iterator[Any]:
    """Get the types of a union, and of the content if it is in a tuple."""
    for type_ in _get_members(annotation):
        if get_origin(type_) is tuple and (args := get_args(type_)):
            yield from _get_types(args[0])  # The others are a status and headers
        else:
            yield type_


def _is_none_with_status(type_: Any) -> bool:
    """Check if it is a tuple of None with a status or headers."""
    args = get_args(type_) if get_origin(type_) is tuple else ()
    return len(args) > 1 and args[0] in (None, NoneType)


def _has_status_or_headers(response: tuple[Any, ...]) -> bool:
    """Check if there is a real status, headers or both after the content."""
    match response[1:]:
        case (Mapping(),):
            return True
        case (int() as status,) | (int() as status, Mapping()):
            return 200 <= status <= 599
    return False


def _is_list_of_elements(type_: Any) -> bool:
    is_list = lenient_issubclass(get_origin(type_), Iterable)
    return is_list and any(map(is_base_element, get_args(type_)[:1]))


def is_base_element(type_: Any) -> bool:
    """Check if a handler with this return type can return HTML.

    That is an element, a t-string, `Safe` or a list of them, also in a union or in a
    tuple.
    """
    return any(
        lenient_issubclass(get_origin(item) or item, (BaseElement, Template, Safe))
        or _is_list_of_elements(item)
        for item in _get_types(type_)
    )


def _is_only_html(annotation: Any) -> bool:
    """Check if a handler with this return type sends no data, but a page or nothing.

    A response of the user can be in the union too.
    """
    return is_base_element(annotation) and all(
        type_ in (None, NoneType)
        or lenient_issubclass(type_, Response)
        or is_base_element(type_)
        for type_ in _get_types(annotation)
    )


class _DescribedAsHTML(HTMLResponse):
    """The default class of a route that returns elements, for OpenAPI.

    An element is already a response when FastAPI gets it. If the handler returns data
    in spite of its return type, they are JSON as always.
    """

    def __new__(cls, content: Any, **kwargs: Any) -> Any:
        return JSONResponse(content, **kwargs)


def _read_form(handler: Callable[..., Any], name: str, parser: Any) -> Any:
    """Create a dependency that makes the parser from the form of the request."""
    with reading_at_start(handler, name):
        read_class(parser)

    async def read(request: Request) -> AsyncIterator[Any]:
        if (query := get_sent_query(request)) is not None:
            yield parser(query)
            return
        async with request.form() as form:  # Closes the files after the response
            yield parser(form)

    return Depends(read)


def _fill_parsers(handler: Callable[..., Any]) -> inspect.Signature | None:
    """Get the signature in which FastAPI fills parsers from the form.

    It is None if there is nothing to fill. A parser with a dependency of the user, in
    ``Annotated`` or as the default, stays as it is.
    """
    signature = get_typed_signature(handler)
    parameters = [
        parameter.replace(
            annotation=Annotated[Any, _read_form(handler, parameter.name, annotation)]
        )
        if parameter.default is parameter.empty
        and lenient_issubclass(get_origin(annotation) or annotation, BaseParser)
        else parameter
        for parameter in signature.parameters.values()
        for annotation in [parameter.annotation]
    ]
    if parameters == [*signature.parameters.values()]:
        return None
    return signature.replace(
        parameters=parameters, return_annotation=get_typed_return_annotation(handler)
    )


def function_wrapper[**P](
    handler: Callable[..., Any], status_code: int | None = None
) -> Callable[P, Any]:
    """Wraps endpoints to ensure responses are formatted as LudicResponse objects.

    This function determines whether the handler is asynchronous or synchronous and
    executes it accordingly. If the handler returns an element, a t-string or a list
    of elements, it wraps the response in a LudicResponse object. They can also be in a
    tuple with a status code, headers or both, like in a LudicApp.

    An empty list is JSON and ``None`` is ``null``, as usual in FastAPI, unless the
    return type of the handler says that it returns HTML. For a request from htmx, an
    empty response replaces ``null``, see `LudicRoute`, and also ``None, 204`` of a
    handler without a return type.

    Args:
        handler (Callable[..., Any]): The FastAPI endpoint handler function.
        status_code (int | None, optional): The HTTP status code of the route.
            Defaults to 200, or to 204 for an empty response.

    Returns:
        Callable[P, Any]: A wrapped function that ensures proper response handling.
    """
    annotation = get_typed_return_annotation(handler)
    returns_html = is_base_element(annotation)
    returns_list = any(map(_is_list_of_elements, _get_types(annotation)))
    returns_none = any(map(_is_none_with_status, _get_members(annotation)))
    has_no_type = annotation in (None, Any)

    def is_response(result: tuple[Any, ...], is_htmx: bool) -> bool:
        """Check if a tuple is a response with a status or headers, and not data."""
        if has_element(result):
            return True
        if result[:1] == ([],):
            return returns_html
        if not result or result[0] is not None:
            return False
        return (
            returns_html
            or returns_none
            or (has_no_type and is_htmx and _has_status_or_headers(result))
        )

    @functools.wraps(handler)
    async def wrapped_endpoint(*args: P.args, **kwargs: P.kwargs) -> Any:
        request = _REQUEST.get()
        content = raw_response = await call_handler(handler, *args, **kwargs)
        status = headers = None
        is_htmx = request is not None and is_from_htmx(request)
        is_empty = content is None and returns_html
        if isinstance(raw_response, tuple) and is_response(raw_response, is_htmx):
            content, status, headers = extract_response_status_headers(raw_response)
            is_empty = content is None

        element = get_element(content, accepts_empty=returns_list)
        if element is None and not is_empty:
            if request is not None and is_htmx and raw_response is None:
                request.scope[_IS_NONE] = True  # See `LudicRoute.get_route_handler`
            return raw_response
        return _create_response(request, element, status, headers, status_code)

    # ``__wrapped__`` can also come from a decorator of the user.
    wrapped_endpoint.__dict__["ludic_handler"] = handler
    if signature := _fill_parsers(handler):
        wrapped_endpoint.__dict__["__signature__"] = signature
    return wrapped_endpoint


def _is_handler(endpoint: Callable[..., Any]) -> bool:
    """Check if it is a function, a method, a partial or an object with ``__call__``."""
    if inspect.isroutine(endpoint):
        return True
    call = endpoint.func if isinstance(endpoint, functools.partial) else endpoint
    # FastAPI calls a class, and it streams the items of a generator
    return not inspect.isclass(call) and not any(
        inspect.isgeneratorfunction(item) or inspect.isasyncgenfunction(item)
        for item in (call, type(call).__call__)
    )


class LudicRoute(APIRoute):
    """Custom Route class for FastAPI that integrates Ludic framework response handling.

    This class ensures that endpoints returning elements, t-strings and lists of
    elements are properly wrapped in `LudicResponse`. The return type can be a
    union, such as ``Form | RedirectResponse``. If a response model is not explicitly
    provided, it infers the return type annotation from the endpoint function.

    For a request from htmx, ``None`` is an empty response and not ``null``, which htmx
    would write into the page. Its status is 200 for ``DELETE``, so that htmx removes
    what was deleted, and 204 otherwise, unless the route has its own status. The same
    goes for ``None`` in a tuple with a status or headers. With a return type such as
    ``tuple[None, int]``, it is an empty response for all requests.

    A parameter such as ``data: Parser[OrderAttrs]`` or ``data: ListParser[OrderAttrs]``
    gets the form of the request, like in a ``LudicApp``, also one with
    ``method="get"``.

    Headers, cookies and a status that the handler or a dependency sets in a parameter
    ``response: Response`` are in the response, as for data. What the handler returns in
    a tuple wins over them.

    With a response class for JavaScript or CSS, the values of a t-string are data in
    this language, and the response has this type. An element is always HTML.

    If the return type is an element, the documentation of the API says ``text/html``.

    Args:
        path (str): The API route path.
        endpoint (Callable[..., Any]): The FastAPI endpoint function.
        response_model (Any, optional): The response model for OpenAPI documentation.
            Defaults to None.
        name (str | None, optional): The route name. Defaults to None.
        status_code (int | None, optional): The HTTP status code. Defaults to None.
        **kwargs (Any): Additional parameters for APIRoute.
    """

    def __init__(
        self,
        path: str,
        endpoint: Callable[..., Any],
        *,
        response_model: Any = Default(None),  # noqa
        name: str | None = None,
        status_code: int | None = None,
        **kwargs: Any,
    ) -> None:
        return_annotation = get_typed_return_annotation(endpoint)
        response_class = kwargs.get("response_class", Default(None))
        has_default_class = isinstance(response_class, DefaultPlaceholder)
        if isinstance(response_model, DefaultPlaceholder):
            if is_base_element(return_annotation) or any(
                lenient_issubclass(type_, Response)
                for type_ in _get_types(return_annotation)
            ):
                response_model = None
            elif all(map(_is_none_with_status, _get_members(return_annotation))):
                response_model = None
                # The usual class would describe the response as JSON in OpenAPI
                if has_default_class:
                    kwargs["response_class"] = Response
            else:
                response_model = return_annotation
        if response_model is None and has_default_class and _is_handler(endpoint):
            if _is_only_html(return_annotation):
                # Still a default, so the class of a router or the application wins
                kwargs["response_class"] = Default(_DescribedAsHTML)

        name = get_name(endpoint) if name is None else name
        wrapped_route = endpoint

        if _is_handler(endpoint):
            wrapped_route = function_wrapper(endpoint, status_code=status_code)
        if getattr(endpoint, "route", None) is None:
            with suppress(AttributeError):  # A method cannot have attributes
                endpoint.route = self  # type: ignore

        dependencies = list(kwargs.pop("dependencies", None) or [])
        if _REMEMBER_RESPONSE not in dependencies:  # It is there in included routers
            dependencies.append(_REMEMBER_RESPONSE)

        super().__init__(
            path,
            wrapped_route,
            response_model=response_model,
            name=name,
            status_code=status_code,
            dependencies=dependencies,
            **kwargs,
        )

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        original_route_handler = super().get_route_handler()
        source_type = _get_source_type(self)

        async def custom_route_handler(request: Request) -> Response:
            request = LudicRequest(request.scope, request.receive)
            request.scope[_SOURCE_TYPE] = source_type
            token = _REQUEST.set(request)
            try:
                response = await original_route_handler(request)
            finally:
                _REQUEST.reset(token)

            # FastAPI checked the model, and another class than JSON has no ``null``
            is_null = getattr(response, "body", None) == b"null"  # A stream has no body
            if not (is_null and request.scope.get(_IS_NONE)):
                return response

            status = request.scope[_RESPONSE].status_code or self.status_code
            empty = get_empty_response(request, status)
            empty.raw_headers += [
                item
                for item in response.raw_headers
                if item[0] not in (b"content-length", b"content-type")
            ]
            empty.background = response.background
            return empty

        return custom_route_handler
