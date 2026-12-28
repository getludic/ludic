import functools
import inspect
from collections.abc import Callable, Coroutine, Iterable, Iterator
from string.templatelib import Template
from types import UnionType
from typing import Annotated, Any, TypeAliasType, get_args, get_origin

from fastapi import Depends, Request
from fastapi._compat import lenient_issubclass
from fastapi.datastructures import Default, DefaultPlaceholder
from fastapi.dependencies.utils import get_typed_return_annotation
from fastapi.routing import APIRoute
from fastapi.utils import is_body_allowed_for_status_code
from starlette.datastructures import Headers
from starlette.responses import Response
from starlette.routing import get_name

from ludic.base import BaseElement
from ludic.types import Safe
from ludic.web.requests import Request as LudicRequest
from ludic.web.responses import (
    LudicResponse,
    call_handler,
    extract_response_status_headers,
    get_element,
    get_empty_response,
    has_element,
    is_from_htmx,
)

_RESPONSE = "ludic.response"


async def _remember_response(request: Request, response: Response) -> None:
    """Remember the response in which the handler and dependencies set headers."""
    request.scope[_RESPONSE] = response


_REMEMBER_RESPONSE = Depends(_remember_response)


class _HandlerResponse(LudicResponse):
    """HTML or None from a handler, which is completed in ``LudicRoute._complete``."""

    def __init__(
        self,
        element: BaseElement | None,
        status_code: int | None,
        headers: Headers | None,
        default_status: int | None,
    ) -> None:
        self.is_none = element is None
        self.returned_status = status_code
        self.returned_headers = headers
        default_status = default_status or (204 if self.is_none else 200)
        super().__init__(element, status_code or default_status, headers)


def _get_types(annotation: Any) -> Iterator[Any]:
    """Get the types of a union, and of the content if it is in a tuple."""
    if isinstance(annotation, TypeAliasType):
        yield from _get_types(annotation.__value__)
    elif (origin := get_origin(annotation)) is Annotated:
        yield from _get_types(annotation.__origin__)
    elif origin is UnionType:
        for type_ in get_args(annotation):
            yield from _get_types(type_)
    elif origin is tuple and (args := get_args(annotation)):
        yield from _get_types(args[0])  # The others are a status and headers
    else:
        yield annotation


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


def function_wrapper[**P](
    handler: Callable[..., Any], status_code: int | None = None
) -> Callable[P, Any]:
    """Wraps endpoints to ensure responses are formatted as LudicResponse objects.

    This function determines whether the handler is asynchronous or synchronous and
    executes it accordingly. If the handler returns an element, a t-string or a list
    of elements, it wraps the response in a LudicResponse object. They can also be in a
    tuple with a status code, headers or both, like in a LudicApp.

    An empty list is JSON and ``None`` is ``null``, as usual in FastAPI, unless the
    return type of the handler says that it returns HTML. For a request from htmx,
    ``None`` is always an empty response, see `LudicRoute`.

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

    @functools.wraps(handler)
    async def wrapped_endpoint(*args: P.args, **kwargs: P.kwargs) -> Any:
        content = raw_response = await call_handler(handler, *args, **kwargs)
        status = headers = None
        if isinstance(raw_response, tuple) and (
            has_element(raw_response)
            or (returns_html and raw_response[:1] in ((None,), ([],)))
        ):
            content, status, headers = extract_response_status_headers(raw_response)

        element = get_element(content, accepts_empty=returns_list)
        if element is not None or (content is None and returns_html):
            return _HandlerResponse(element, status, headers, status_code)
        return raw_response

    # ``__wrapped__`` can also come from a decorator of the user.
    wrapped_endpoint.__dict__["ludic_handler"] = handler
    return wrapped_endpoint


class LudicRoute(APIRoute):
    """Custom Route class for FastAPI that integrates Ludic framework response handling.

    This class ensures that endpoints returning elements, t-strings and lists of
    elements are properly wrapped in `LudicResponse`. The return type can be a
    union, such as ``Form | RedirectResponse``. If a response model is not explicitly
    provided, it infers the return type annotation from the endpoint function.

    For a request from htmx, ``None`` is an empty response and not ``null``, which htmx
    would write into the page. Its status is 200 for ``DELETE``, so that htmx removes
    what was deleted, and 204 otherwise, unless the route has its own status.

    Headers, cookies and a status that the handler or a dependency sets in a parameter
    ``response: Response`` are in the response, as for data. What the handler returns in
    a tuple wins over them.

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
        if isinstance(response_model, DefaultPlaceholder):
            return_annotation = get_typed_return_annotation(endpoint)
            if is_base_element(return_annotation) or any(
                lenient_issubclass(type_, Response)
                for type_ in _get_types(return_annotation)
            ):
                response_model = None
            else:
                response_model = return_annotation

        name = get_name(endpoint) if name is None else name
        wrapped_route = endpoint

        is_method = inspect.ismethod(endpoint)  # It cannot have attributes
        if inspect.isfunction(endpoint) or is_method:
            wrapped_route = function_wrapper(endpoint, status_code=status_code)
        if getattr(endpoint, "route", None) is None and not is_method:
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

        async def custom_route_handler(request: Request) -> Response:
            request = LudicRequest(request.scope, request.receive)
            return self._complete(request, await original_route_handler(request))

        return custom_route_handler

    def _complete(self, request: Request, response: Response) -> Response:
        """Add what the handler and dependencies set in the parameter ``response``.

        FastAPI does that only for data. This also gets an empty response if the handler
        returned None and htmx would show ``null``.
        """
        given: Response = request.scope[_RESPONSE]
        given_headers = given.raw_headers
        result: Response = response

        if isinstance(response, _HandlerResponse):
            headers = response.returned_headers
            status = response.returned_status or given.status_code or self.status_code
            if response.is_none or not is_body_allowed_for_status_code(status):
                result = get_empty_response(request, status, headers)
            else:
                result.status_code = status or 200
                content_type = given.headers.get("content-type")
                if content_type and "content-type" not in (headers or {}):
                    result.headers["content-type"] = content_type
        else:
            is_null = getattr(response, "body", None) == b"null"
            is_json = response.headers.get("content-type") == "application/json"
            if not (is_null and is_json and is_from_htmx(request)):
                return response
            has_status = given.status_code or self.status_code
            is_default = not has_status and response.status_code == 200
            result = get_empty_response(
                request, None if is_default else response.status_code
            )
            given_headers = response.raw_headers  # They are already there

        names = {name for name, _ in result.raw_headers} - {b"set-cookie"}
        names |= {b"content-length", b"content-type"}
        result.raw_headers += [item for item in given_headers if item[0] not in names]
        result.background = response.background
        return result
