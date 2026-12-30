from typing import Final
from weakref import WeakSet

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.types import ASGIApp

from ludic.checks import check_if_debug
from ludic.web.exception_handlers import get_status, wrap_exception_handler
from ludic.web.middleware import add_linked_styles

from .routing import LudicRoute

_APPS: Final[WeakSet[FastAPI]] = WeakSet()


def _get_status(exc: Exception) -> int:
    return 422 if isinstance(exc, RequestValidationError) else get_status(exc)


def add_ludic(app: FastAPI) -> None:
    """Let the functions of a FastAPI application return elements.

    Call it before the first route::

        app = FastAPI()
        add_ludic(app)

    - A route can return an element, see :class:`LudicRoute`. Everything else is still
      JSON. A router needs the class by itself: ``APIRouter(route_class=LudicRoute)``.
    - Pages link to their styles, see :class:`ludic.web.LinkedStyles`. A middleware
      with a login does not stop the styles, whatever was added first.
    - An exception handler can return the same as a route. The status is the one of the
      exception. Its parameters are filled by their types, and ``Request`` from
      ``ludic.web`` has ``url_path_for`` for a function::

          @app.exception_handler(404)
          def not_found(request: Request) -> tuple[HtmlPage, int]: ...

      Exceptions without a handler of your own are JSON as always.
    - With ``FastAPI(debug=True)``, there are warnings about mistakes in pages, see
      :func:`ludic.checks.check_attributes`.
    """
    if app in _APPS:
        return
    if app.middleware_stack is not None:
        raise RuntimeError("Call add_ludic(app) before the application starts.")
    _APPS.add(app)
    check_if_debug(app.debug)
    if not issubclass(app.router.route_class, LudicRoute):
        app.router.route_class = LudicRoute
    build = app.build_middleware_stack

    def build_middleware_stack() -> ASGIApp:
        """Build it from what was added until the start, and leave that as it is."""
        check_if_debug(app.debug)
        middleware, handlers = app.user_middleware, app.exception_handlers
        app.user_middleware = add_linked_styles(middleware)
        app.exception_handlers = {
            key: wrap_exception_handler(handler, app, _get_status)
            for key, handler in handlers.items()
        }
        try:
            return build()
        finally:
            app.user_middleware, app.exception_handlers = middleware, handlers

    app.build_middleware_stack = build_middleware_stack  # type: ignore[method-assign]
