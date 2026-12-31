import warnings
from collections.abc import AsyncGenerator, Callable, Mapping, Sequence
from contextlib import asynccontextmanager
from typing import Any, Literal

from starlette._utils import is_async_callable
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.routing import BaseRoute
from starlette.types import ASGIApp, Lifespan, Receive, Scope, Send

from ludic.attrs import Attrs
from ludic.checks import check_if_debug

from .addresses import find_address, quote_address
from .datastructures import URLPath
from .endpoints import Endpoint
from .exception_handlers import wrap_exception_handler
from .middleware import add_linked_styles, linking_styles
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
    which the app serves on a path starting with ``/_ludic/styles/``. A middleware that
    checks the login does not stop them, and they are compressed also without
    ``GZipMiddleware``. With ``link_styles=False``, every page contains the styles
    instead.

    A page still contains the styles when another process of the app might not have
    them: with a theme or a component created after the start. It is the same for an
    app mounted in FastAPI or Starlette without :class:`ludic.web.LinkedStyles`. In
    nested apps, the outer one serves them.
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
        check_if_debug(debug)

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
        with linking_styles(scope, self.link_styles):
            await super().__call__(scope, receive, send)

    def build_middleware_stack(self) -> ASGIApp:
        """Build the middleware stack with the styles in front of a login."""
        check_if_debug(self.debug)
        user_middleware = self.user_middleware
        if self.link_styles:
            self.user_middleware = add_linked_styles(user_middleware)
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
        wrapped_handler = wrap_exception_handler(handler, self)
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
