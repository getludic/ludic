import inspect
from collections.abc import Callable, Collection
from typing import Any

from starlette import routing
from starlette.exceptions import HTTPException
from starlette.responses import PlainTextResponse, Response
from starlette.routing import Host
from starlette.types import ASGIApp, Receive, Scope, Send

from ludic import checks
from ludic.attrs import Attrs
from ludic.base import BaseElement

from .endpoints import Endpoint, HTTPEndpoint
from .requests import Request
from .responses import prepare_response

__all__ = (
    "Host",
    "Mount",
    "Route",
    "Router",
)


class Mount(routing.Mount):
    """Mount class for Ludic components."""

    def matches(self, scope: Scope) -> tuple[routing.Match, Scope]:
        match, child_scope = super().matches(scope)
        if match == routing.Match.FULL and self.name:
            outer = scope.get("partial_mount")
            child_scope["partial_mount"] = (
                f"{outer}:{self.name}" if outer else self.name
            )
        return match, child_scope


class _FunctionHandler:
    def __init__(self, handler: Callable[..., Any]) -> None:
        self.ludic_handler = handler

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        request = Request(scope, receive)
        try:
            response = await prepare_response(self.ludic_handler, request)
            await response(scope, receive, send)
        finally:
            await request.close()  # The uploaded files


class _EndpointHandler:
    def __init__(self, handler: type[Endpoint[Attrs]]) -> None:
        self.ludic_handler = handler
        self._allowed_methods = [
            method
            for method in ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS")
            if getattr(self.ludic_handler, method.lower(), None) is not None
        ]

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        request = Request(scope, receive)
        handler_name = (
            "get"
            if request.method == "HEAD" and not hasattr(self.ludic_handler, "head")
            else request.method.lower()
        )
        handler: Callable[..., Any] = getattr(
            self.ludic_handler, handler_name, self.method_not_allowed(scope)
        )
        try:
            response = await prepare_response(handler, request)
            await response(scope, receive, send)
        finally:
            await request.close()  # The uploaded files

    def method_not_allowed(self, scope: Scope) -> Callable[..., Any]:
        # If we're running inside a starlette application then raise an
        # exception, so that the configurable exception handler can deal with
        # returning the response. For plain ASGI apps, just return the response.
        headers = {"Allow": ", ".join(self._allowed_methods)}

        async def make_response(request: Request) -> Response:
            if "app" in scope:
                raise HTTPException(status_code=405, headers=headers)
            return PlainTextResponse(
                "Method Not Allowed", status_code=405, headers=headers
            )

        return make_response


class Route(routing.Route):
    def __init__(
        self,
        path: str,
        endpoint: Callable[..., Any],
        *,
        name: str | None = None,
        **kwargs: Any,
    ) -> None:
        name = routing.get_name(endpoint) if name is None else name
        wrapped_route = endpoint
        is_method = inspect.ismethod(endpoint)  # It cannot have attributes
        if inspect.isfunction(endpoint) or is_method:
            wrapped_route = _FunctionHandler(endpoint)
        elif inspect.isclass(endpoint) and issubclass(endpoint, Endpoint):
            wrapped_route = _EndpointHandler(endpoint)
        if getattr(endpoint, "route", None) is None and not is_method:
            endpoint.route = self  # type: ignore
        super().__init__(path, wrapped_route, name=name, **kwargs)

        # They are on only during development, see ``ludic.checks``.
        if (
            self.param_convertors
            and BaseElement._init_element is not checks._init_element
        ):
            self._check_handlers(endpoint)

    def _check_handlers(self, endpoint: Any) -> None:
        from .handler_checks import check_path

        handlers: list[Any] = [endpoint]
        if inspect.isclass(endpoint):
            if not issubclass(endpoint, Endpoint | HTTPEndpoint):
                return
            methods = ("get", "head", "post", "put", "patch", "delete", "options")
            handlers = [
                getattr(endpoint, name) for name in methods if hasattr(endpoint, name)
            ]
        for handler in handlers:
            check_path(handler, self.path, self.param_convertors)


class Router(routing.Router):
    def add_route(
        self,
        path: str,
        endpoint: Callable[..., Any],
        methods: Collection[str] | None = None,
        name: str | None = None,
        include_in_schema: bool = True,
    ) -> None:
        route = Route(
            path,
            endpoint=endpoint,
            methods=methods,
            name=name,
            include_in_schema=include_in_schema,
        )
        self.routes.append(route)

    def mount(self, path: str, app: ASGIApp, name: str | None = None) -> None:
        self.routes.append(Mount(path, app=app, name=name))
