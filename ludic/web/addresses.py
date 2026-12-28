"""Finds the address of a handler, see ``Request.url_path_for``.

Two modules can have a function of the same name, so the name is not enough. This walks
through the routes and compares the handlers themselves.
"""

import inspect
import operator
from collections.abc import Iterable, Iterator, Mapping
from typing import Any, Final, NamedTuple

from starlette.datastructures import URLPath
from starlette.routing import (
    BaseRoute,
    Host,
    Mount,
    NoMatchFound,
    Route,
    WebSocketRoute,
    get_name,
    replace_params,
)

type _Routes = Iterable[Any]
type _Mounts = tuple[Mount | Host, ...]

_ROUTES: Final = (Route, WebSocketRoute)
_MOUNTS: Final = (Mount, Host)
_HANDLER: Final = "ludic_handler"  # Set by the wrappers of handlers in Ludic
_NOTHING: Final[dict[str, Any]] = {}
_check_context: Final = operator.attrgetter(
    "endpoint", "name", "path_format", "param_convertors", "url_path_for"
)


class HandlerAddressError(NoMatchFound):
    """The handler has no address, or its path needs other parameters."""

    def __init__(self, message: str) -> None:
        Exception.__init__(self, message)


class _Place(NamedTuple):
    """A route with the mounts around it, from the outer one."""

    route: Any
    mounts: _Mounts

    @property
    def path(self) -> str:
        return "".join([*map(_get_format, self.mounts), self.route.path_format])

    @property
    def mount_params(self) -> list[str]:
        return [
            name
            for mount in self.mounts
            for name in mount.param_convertors
            if name != "path" or isinstance(mount, Host)
        ]

    @property
    def params(self) -> list[str]:
        """The names of parameters, twice if two parts of the path have the same one."""
        return [*self.mount_params, *self.route.param_convertors]

    def fits(self, params: Mapping[str, Any]) -> bool:
        return sorted(self.params) == sorted(params)

    def build(self, name: str, params: Mapping[str, Any]) -> tuple[str, URLPath]:
        """Get the path of the mounts and the whole address."""
        if not self.mounts:
            return "", self.route.url_path_for(name, **params)
        prefix, host, rest = "", "", {**params}
        for mount in self.mounts:
            convertors = mount.param_convertors
            part, rest = replace_params(_get_format(mount), convertors, rest)
            if isinstance(mount, Host):
                host = part
            else:
                prefix += part
        url = self.route.url_path_for(name, **rest)
        return prefix, URLPath(prefix + url, url.protocol, host or url.host)


def _get_format(mount: Mount | Host) -> str:
    if isinstance(mount, Host):
        return mount.host_format
    return mount.path_format.removesuffix("/{path}")


def _get_included(route: Any) -> list[Any]:
    """Get the routes of a router included in FastAPI, which does not copy them.

    FastAPI does not document it, so the list is empty if it looks different.
    """
    try:
        contexts = [*route.effective_route_contexts()]
        for context in contexts:
            context.starlette_route or _check_context(context)
    except (AttributeError, TypeError):
        return []
    return [context.starlette_route or context for context in contexts]


def _unwrap(handler: Any) -> Iterator[Any]:
    """Get the handler and the functions inside of its decorators."""
    while handler is not None:
        yield handler
        # Not the one of a parent class
        handler = getattr(handler, "__dict__", _NOTHING).get("__wrapped__")


def _walk(
    routes: _Routes,
    handler: Any,
    mounts: _Mounts = (),
    *,
    included: bool = False,
    inside: bool = False,
) -> Iterator[_Place]:
    """Get the places of the handler, or of unknown containers if it is ``None``.

    Args:
        routes: The routes to look into.
        handler: The handler to find.
        mounts: The mounts around the routes.
        included: The routes come from an included router of FastAPI.
        inside: Look also inside of the decorators of the registered handlers.
    """
    is_method = inspect.ismethod(handler)  # Every access to it creates a new object
    for route in routes:
        if isinstance(route, _ROUTES) or included and not isinstance(route, _MOUNTS):
            found = route.endpoint
            while _HANDLER in (own := getattr(found, "__dict__", _NOTHING)):
                found = own[_HANDLER]
            if handler is not None and (
                found is handler
                or is_method
                and found == handler
                or inside
                and any(item == handler for item in _unwrap(found))
            ):
                yield _Place(route, mounts)
        elif isinstance(route, _MOUNTS):
            inner = route.routes or ()
            yield from _walk(inner, handler, (*mounts, route), inside=inside)
        elif contexts := _get_included(route):
            yield from _walk(contexts, handler, mounts, included=True, inside=inside)
        elif handler is None and isinstance(route, BaseRoute):
            yield _Place(route, mounts)


def _find_places(routes: _Routes, handler: Any) -> Iterator[_Place]:
    """Get the places of the handler.

    If it is not registered, a decorator can be only around it or only around the
    registered one: ``app.get("/")(login_required(index))``.
    """
    found = False
    for item in _unwrap(handler):
        for place in _walk(routes, item):
            found = True
            yield place
        if found:
            return
    yield from _walk(routes, handler, inside=True)


def _find_by_name(
    routes: _Routes, handler: Any, params: Mapping[str, Any]
) -> URLPath | None:
    """Ask the containers that are not known, which can find only a name."""
    route = getattr(handler, "route", None)
    name = route.name if isinstance(route, Route) else get_name(handler)
    for place in _walk(routes, None):
        if {*place.mount_params} <= params.keys():
            try:
                return place.build(name, params)[1]
            except NoMatchFound:
                pass
    return None


def _join(names: Iterable[str], empty: str) -> str:
    *start, last = [*names] or [empty]
    return f"{', '.join(start)} and {last}" if start else last


def find_address(
    routes: _Routes, handler: Any, params: Mapping[str, Any], mounted_at: str = ""
) -> URLPath:
    """Get the address of the handler.

    Args:
        routes: The routes of the outer app.
        handler: The function, method or class that is registered in some of them.
        params: The parameters of the path.
        mounted_at: The path of the mounted app that handles the request.
    """
    places, others = _find_places(routes, handler), []
    for place in places:
        if place.fits(params):
            break
        others.append(place)
    else:
        if others:
            needs = " or ".join(
                f"at {place.path}, so it needs {_join(place.params, 'no parameters')},"
                for place in others
            )
            got = _join(params, "none")
            raise HandlerAddressError(f"{get_name(handler)} is {needs} but got {got}.")
        if address := _find_by_name(routes, handler, params):
            return address
        raise HandlerAddressError(
            f"{get_name(handler)} from {getattr(handler, '__module__', None)} is not "
            "registered in the app that handles the request or in an app mounted in it."
        )

    first = place.build(place.route.name, params)
    if not mounted_at or not place.mounts:
        return first[1]

    # The same app can be mounted more than once. The request should stay in its place.
    same = [
        other.build(other.route.name, params)
        for other in places
        if other.route is place.route and other.fits(params)
    ]
    return max(
        [first, *same],
        key=lambda item: (
            len(item[0]) if f"{mounted_at}/".startswith(f"{item[0]}/") else -1
        ),
    )[1]


def select_params(
    routes: _Routes, handler: Any, params: Mapping[str, Any]
) -> dict[str, Any]:
    """Get only the parameters that are in the path of the handler."""
    names: list[str] | None = None
    for place in _find_places(routes, handler):
        if params.keys() >= {*place.params}:
            names = place.params
            break
        names = names or place.params
    return {key: params[key] for key in params if names is None or key in names}
