import inspect
import sys
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from itertools import takewhile
from typing import Any, Final
from weakref import WeakSet

from starlette._utils import get_route_path
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.requests import HTTPConnection
from starlette.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send

from ludic.link_checks import Unlinked, is_checked, warn_about_styles
from ludic.styles.linked import (
    app_serves_styles,
    find_styles,
    remember_startup_styles,
)

_IS_MOUNTED: Final = "ludic.is_mounted"

# The applications whose warning was given
_WARNED: Final[WeakSet[Any]] = WeakSet()


@contextmanager
def linking_styles(scope: Scope, link_styles: bool = True) -> Generator[None]:
    """Let the pages link to the styles, or not. The outer app does it for all in it."""
    # A mounted app is not the first one to get an event, so it does not know what was
    # loaded at the start
    if is_outer := "router" not in scope:
        remember_startup_styles()
    elif scope.get("app"):
        scope[_IS_MOUNTED] = scope["app"]
    if scope["type"] != "http" or (link_styles and not is_outer):
        yield
    else:
        with app_serves_styles(scope.get("root_path", "") if link_styles else None):
            yield


class LinkedStyles:
    """Serves the styles of the loaded components, so that pages only link to them.

    Browsers load the styles once then, and not with every page. ``LudicApp`` does it by
    itself, and ``add_ludic(app)`` in FastAPI, both also in front of a middleware that
    checks the login. In Starlette, add this middleware::

        app.add_middleware(LinkedStyles)

    What is added later runs first. So add it after a middleware that checks the login,
    or let the paths starting with ``/_ludic/styles/`` through, and add
    ``GZipMiddleware`` after it. The styles are compressed also without that one, once
    for each file. If the app is mounted in another one, add it to that one, which then
    serves the styles for all apps in it.

    A page created by hand, for example for an e-mail, still contains its styles, and
    so does a page with ``Head(styles_url="")``. See also ``ludic.styles.linked``.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        with linking_styles(scope):
            if (
                scope["type"] != "http"
                or scope["method"] not in ("GET", "HEAD")
                or (styles := find_styles(get_route_path(scope))) is None
            ):
                await self.app(scope, receive, send)
                return

        accepted = HTTPConnection(scope).headers.getlist("accept-encoding")
        content, headers = styles.encode(",".join(accepted))
        response = Response(content, media_type=styles.media_type, headers=headers)
        if scope["method"] == "HEAD":
            response.body = b""
        await response(scope, receive, send)


def _is_gzip(middleware: Middleware) -> bool:
    cls: Any = middleware.cls
    return cls is GZipMiddleware


def add_linked_styles(middleware: Sequence[Middleware]) -> list[Middleware]:
    """Add the styles to the middleware of an application, so that a login can stay.

    The page with the login needs them too, so they are in front of all but
    ``GZipMiddleware``. Everything else that is not a file of Ludic goes on to the
    middleware of the application.
    """
    zips = [*takewhile(_is_gzip, middleware)]
    others = middleware[len(zips) :]
    styles = Middleware(LinkedStyles)
    # The inner one knows the path of the application if a middleware reads it from a
    # header of the proxy.
    return [*zips, styles, *others, styles] if others else [*zips, styles]


def _links_by_itself(app: Any) -> bool:
    """Check if the pages of the application link, unless it is in another one."""
    module = sys.modules.get("ludic.contrib.fastapi.applications")
    return (
        getattr(app, "link_styles", False)
        or (module is not None and app in module._APPS)
        or any(
            inspect.isclass(item.cls) and issubclass(item.cls, LinkedStyles)
            for item in getattr(app, "user_middleware", ())
        )
    )


def _get_repair(app: Any, scope: Scope) -> str | None:
    """Get the line that lets the pages of the application link to their styles."""
    line = "app.add_middleware(LinkedStyles), with LinkedStyles from ludic.web"
    if _links_by_itself(app):
        # A page of an error in the outermost middleware does not link either
        if scope.get(_IS_MOUNTED) is not app:
            return None
        return f"Add this line to the application in which this one is mounted: {line}."
    if any(cls.__module__.startswith("fastapi.") for cls in type(app).__mro__):
        repair = "Add this line before the first route: add_ludic(app), with add_ludic "
        repair += "from ludic.contrib.fastapi."
    else:
        repair = f"Add this line after any other middleware: {line}. Or put "
        repair += "Middleware(LinkedStyles) first in Starlette(middleware=[...])."
    if "app_root_path" in scope:
        repair += " If the application is mounted in another one, add it to that one."
    return repair


def warn_if_unlinked(unlinked: Unlinked, scope: Scope) -> None:
    """Warn once for each application that its pages contain the styles."""
    app = scope.get("app")
    if app is None or app in _WARNED or not is_checked(getattr(app, "debug", False)):
        return
    if "hx-request" in HTTPConnection(scope).headers:
        return
    if repair := _get_repair(app, scope):
        _WARNED.add(app)
        code = getattr(inspect.unwrap(scope.get("endpoint", app)), "__code__", None)
        if code:  # The response can be created after the handler, outside of its code
            file, line = code.co_filename, code.co_firstlineno
            unlinked = unlinked._replace(file=file, line=line)
        warn_about_styles(unlinked, repair)
