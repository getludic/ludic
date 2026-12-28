import inspect
import warnings
from annotationlib import Format
from collections.abc import AsyncGenerator, Callable, Mapping, Sequence
from contextlib import asynccontextmanager
from functools import wraps
from types import UnionType
from typing import Any, Literal, get_args, get_type_hints

from starlette._utils import get_route_path, is_async_callable
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.requests import HTTPConnection, Request
from starlette.responses import Response
from starlette.routing import BaseRoute
from starlette.types import ASGIApp, Lifespan, Receive, Scope, Send
from starlette.websockets import WebSocket

from ludic.attrs import Attrs
from ludic.checks import check_attributes
from ludic.styles.linked import (
    app_serves_styles,
    find_styles,
    remember_startup_styles,
)

from .addresses import find_address, quote_address
from .datastructures import URLPath
from .endpoints import Endpoint
from .responses import (
    call_handler,
    create_response,
    extract_response_status_headers,
)
from .routing import Router


def _build_lifespan(
    on_startup: Sequence[Callable[[], Any]],
    on_shutdown: Sequence[Callable[[], Any]],
) -> Lifespan[Any]:
    @asynccontextmanager
    async def lifespan(app: Any) -> AsyncGenerator[None]:
        for handler in on_startup:
            if is_async_callable(handler):
                await handler()
            else:
                handler()
        yield
        for handler in on_shutdown:
            if is_async_callable(handler):
                await handler()
            else:
                handler()

    return lifespan


class _StylesMiddleware:
    """Serves the styles that the pages link to, see :mod:`ludic.styles.linked`."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope["method"] not in ("GET", "HEAD")
            or (styles := find_styles(get_route_path(scope))) is None
        ):
            await self.app(scope, receive, send)
            return

        # Not public, because the middleware of the user can add a cookie.
        cache = "private, max-age=31536000, immutable"
        response = Response(
            styles.css,
            media_type="text/css",
            headers={"Cache-Control": cache if styles.is_exact else "no-store"},
        )
        if scope["method"] == "HEAD":
            response.body = b""
        await response(scope, receive, send)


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


class LudicApp(Starlette):
    """Starlette application with Ludic adoption.

    Example:

        async def homepage(request: Request) -> html:
            return html(...)

        app = LudicApp(debug=True)
        app.add_route("/", homepage)

    You can also use a method decorator to register a Ludic endpoint:

        @app.get("/")
        async def homepage(request: Request) -> button:
            return button(...)

    The pages returned from handlers link to the styles of the loaded components,
    which the app serves on a path starting with ``/_ludic/styles/``. The path must be
    available to everyone who can see a page, also through a middleware that checks
    the login. With ``link_styles=False``, every page contains the styles instead.

    A page still contains the styles when another process of the app might not have
    them: with a theme created with arguments, unless it was the default one when the
    app started, and with components imported after the start. It is the same for an
    app mounted in FastAPI or Starlette. In nested apps, the outer one serves them.
    """

    router: Router

    def __init__[TCallable: Callable[..., Any], AppType: Starlette](
        self,
        debug: bool = False,
        routes: Sequence[BaseRoute] | None = None,
        middleware: Sequence[Middleware] | None = None,
        exception_handlers: Mapping[Any, TCallable] | None = None,
        on_startup: Sequence[Callable[[], Any]] | None = None,
        on_shutdown: Sequence[Callable[[], Any]] | None = None,
        lifespan: Lifespan[AppType] | None = None,
        link_styles: bool = True,
    ) -> None:
        super().__init__(debug, middleware=middleware)
        self.link_styles = link_styles
        if debug:
            check_attributes()

        for key, value in (exception_handlers or {}).items():
            self.add_exception_handler(key, value)

        if (on_startup or on_shutdown) and lifespan is not None:
            raise AssertionError(
                "Use either 'lifespan' or 'on_startup'/'on_shutdown', not both."
            )

        if on_startup or on_shutdown:
            warnings.warn(
                "The on_startup and on_shutdown parameters are deprecated, "
                "use lifespan instead.",
                DeprecationWarning,
                stacklevel=2,
            )
            lifespan = _build_lifespan(on_startup or (), on_shutdown or ())

        self.router = Router(routes, lifespan=lifespan)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        is_mounted = "app" in scope
        if not is_mounted:
            remember_startup_styles()

        if scope["type"] != "http" or (is_mounted and self.link_styles):
            await super().__call__(scope, receive, send)
            return

        root_path = scope.get("root_path", "") if self.link_styles else None
        with app_serves_styles(root_path):
            await super().__call__(scope, receive, send)

    def build_middleware_stack(self) -> ASGIApp:
        """Build the middleware stack with the styles behind the user's middleware."""
        user_middleware = self.user_middleware
        self.user_middleware = [*user_middleware, Middleware(_StylesMiddleware)]
        try:
            return super().build_middleware_stack()
        finally:
            self.user_middleware = user_middleware

    def get[TCallable: Callable[..., Any]](
        self, path: str, **kwargs: Any
    ) -> Callable[[TCallable], TCallable]:
        """Register GET endpoint to the application."""
        return self.register_route(path, method="GET", **kwargs)

    def head[TCallable: Callable[..., Any]](
        self, path: str, **kwargs: Any
    ) -> Callable[[TCallable], TCallable]:
        """Register GET endpoint to the application."""
        return self.register_route(path, method="HEAD", **kwargs)

    def post[TCallable: Callable[..., Any]](
        self, path: str, **kwargs: Any
    ) -> Callable[[TCallable], TCallable]:
        """Register POST endpoint to the application."""
        return self.register_route(path, method="POST", **kwargs)

    def put[TCallable: Callable[..., Any]](
        self, path: str, **kwargs: Any
    ) -> Callable[[TCallable], TCallable]:
        """Register PUT endpoint to the application."""
        return self.register_route(path, method="PUT", **kwargs)

    def delete[TCallable: Callable[..., Any]](
        self, path: str, **kwargs: Any
    ) -> Callable[[TCallable], TCallable]:
        """Register DELETE endpoint to the application."""
        return self.register_route(path, method="DELETE", **kwargs)

    def patch[TCallable: Callable[..., Any]](
        self, path: str, **kwargs: Any
    ) -> Callable[[TCallable], TCallable]:
        """Register PATCH endpoint to the application."""
        return self.register_route(path, method="PATCH", **kwargs)

    def options[TCallable: Callable[..., Any]](
        self, path: str, **kwargs: Any
    ) -> Callable[[TCallable], TCallable]:
        """Register OPTIONS endpoint to the application."""
        return self.register_route(path, method="OPTIONS", **kwargs)

    def register_route[TCallable: Callable[..., Any]](
        self,
        path: str,
        method: Literal[
            "GET", "HEAD", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"
        ] = "GET",
        name: str | None = None,
        include_in_schema: bool = True,
    ) -> Callable[[TCallable], TCallable]:
        """Register an endpoint to the application."""

        def register(handler: TCallable) -> TCallable:
            self.add_route(
                path,
                handler,
                methods=[method],
                name=name,
                include_in_schema=include_in_schema,
            )
            return handler

        return register

    def endpoint[TEndpoint: Endpoint[Attrs]](
        self,
        path: str,
        name: str | None = None,
        include_in_schema: bool = True,
    ) -> Callable[[type[TEndpoint]], type[TEndpoint]]:
        """Register a Ludic class endpoint to the application."""

        def register(endpoint: type[TEndpoint]) -> type[TEndpoint]:
            self.add_route(
                path, endpoint, name=name, include_in_schema=include_in_schema
            )
            return endpoint

        return register

    def add_route(
        self,
        path: str,
        route: Callable[..., Any],
        methods: list[str] | None = None,
        name: str | None = None,
        include_in_schema: bool = True,
    ) -> None:
        """Add a Ludic endpoint to the application.

        The handler can return:

        - an element, or a t-string with elements in it, whose text is escaped,
        - a list or a generator of elements, for example rows of a table,
        - a text, which is HTML only if it is ``Safe``,
        - ``None`` for an empty response with 204, or with 200 for a ``DELETE`` request
          from htmx, so that htmx removes what was deleted,
        - one of these with a status, headers or both: ``return p("Gone"), 410``,
        - a response, for example ``JSONResponse({"hello": "world"})``.
        """
        super().add_route(
            path,
            route,
            methods=methods,
            name=name,
            include_in_schema=include_in_schema,
        )

    def url_path_for(
        self, endpoint: str | Callable[..., Any], /, **path_params: Any
    ) -> URLPath:
        """Get the URL path for an endpoint of this app or of an app mounted in it.

        The parameters are quoted, so a value always stays in its part of the path.

        Args:
            endpoint: The registered function, method or class, or the name of a route.
            **path_params: The path parameters.

        Returns:
            The URL path.
        """

        def find(params: dict[str, Any]) -> URLPath:
            if not isinstance(endpoint, str):
                return find_address(self.routes, endpoint, params)
            return self.router.url_path_for(endpoint, **params)

        return quote_address(endpoint, find, path_params)

    def add_exception_handler[TCallable: Callable[..., Any]](
        self,
        exc_class_or_status_code: int | type[Exception],
        handler: TCallable,
    ) -> None:
        """Add an exception handler to the application.

        Example:

            async def not_found(request: Request, exc: HTTPException):
                return Page(
                    Header("Page Could Not Be Found"),
                    Body(f"Here is the reason: {exc.detail}")
                )

            app.add_exception_handler(404, not_found)

        The handler can return the same as a handler of a request, see
        :meth:`add_route`. The status is the one of the exception, or 500 if it has
        none, unless the handler returns another one: ``return Page(...), 409``.

        It gets the request and the exception by the types of its parameters. Without
        types, it gets them in this order. A single parameter without a type is the
        exception, unless its name is ``request``.

        Args:
            exc_class_or_status_code: The exception class or status code.
            handler: The exception handler function.
        """

        @wraps(handler)
        async def wrapped_handler(request: Request | WebSocket, exc: Exception) -> Any:
            handler_kw = _get_exception_parameters(handler, request, exc)
            raw_response = await call_handler(handler, **handler_kw)
            if raw_response is None and isinstance(request, WebSocket):
                return None  # There can be nobody to send a response to
            content, status_code, headers = extract_response_status_headers(
                raw_response
            )
            if status_code is None:
                status_code = getattr(exc, "status_code", 500)
            return create_response(content, request, status_code, headers)

        self.exception_handlers[exc_class_or_status_code] = wrapped_handler

    def exception_handler[TCallable: Callable[..., Any]](
        self, exc_class_or_status_code: int | type[Exception]
    ) -> Callable[[TCallable], TCallable]:
        """Register an exception handler to the application.

        Example:

            @app.exception_handler(404)
            async def not_found(request: Request, exc: HTTPException):
                return Page(
                    Header("Page Could Not Be Found"),
                    Body(f"Here is the reason: {exc.detail}")
                )
        """

        def decorator(handler: TCallable) -> TCallable:
            self.add_exception_handler(exc_class_or_status_code, handler)
            return handler

        return decorator
