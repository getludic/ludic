import itertools
from collections.abc import Callable
from typing import Any

from starlette.datastructures import URL, URLPath
from starlette.requests import Request as BaseRequest
from starlette.routing import NoMatchFound, Router

from .addresses import find_address, quote_address


def join_mounts(prefix: str, suffix: str) -> str:
    """Join mount prefixes and suffixes.

    Args:
        prefix: The prefix to join.
        suffix: The suffix to join.
    """
    prefixes = prefix.split(":")
    suffixes = suffix.split(":")

    for part in prefixes:
        if suffixes and suffixes[0] == part:
            suffixes.pop(0)

    return ":".join(itertools.chain(prefixes, suffixes))


class Request(BaseRequest):
    def url_path_for(
        self, endpoint: str | Callable[..., Any], /, **path_params: Any
    ) -> URLPath:
        """Get URL path for an endpoint.

        A function, a method or a class gets its own address, also if it is in another
        app that is mounted together with this one. A name works as in Starlette.

        The parameters are quoted, so a value always stays in its part of the path. Add
        a query after the address: ``f"{request.url_path_for(items)}?page=2"``.

        Args:
            endpoint: The registered function, method or class, or the name of a route.
            **path_params: URL path parameters.

        Returns:
            The URL path.
        """
        return quote_address(
            endpoint, lambda params: self._find_path(endpoint, params), path_params
        )

    def _find_path(
        self, endpoint: str | Callable[..., Any], path_params: dict[str, Any]
    ) -> URLPath:
        router: Router = self.scope["router"]

        if not isinstance(endpoint, str):
            root_path: str = self.scope.get("root_path", "")
            outer_path = self.scope.get("app_root_path", root_path)
            mounted_at = root_path.removeprefix(outer_path)
            return find_address(router.routes, endpoint, path_params, mounted_at)

        try:
            return router.url_path_for(endpoint, **path_params)
        except NoMatchFound as e:
            if partial_mount := self.scope.get("partial_mount"):
                return router.url_path_for(
                    join_mounts(partial_mount, endpoint),
                    **path_params,
                )
            else:
                raise e

    def url_for(self, endpoint: str | Callable[..., Any], /, **path_params: Any) -> URL:
        """Get URL for an endpoint.

        Args:
            endpoint: The registered function, method or class, or the name of a route.
            **path_params: URL path parameters.

        Returns:
            The URL.
        """
        url_path = self.url_path_for(endpoint, **path_params)
        return url_path.make_absolute_url(base_url=self.base_url)
