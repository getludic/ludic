from collections.abc import Callable
from inspect import iscoroutinefunction, markcoroutinefunction
from typing import Any

from django.http import HttpRequest, HttpResponse
from django.urls import get_resolver, get_script_prefix

from ludic.styles.linked import (
    app_serves_styles,
    find_styles,
    remember_startup_styles,
)


class LudicMiddleware:
    """It does nothing, and nobody needs it any more.

    Older versions of Ludic needed it, so it can stay in the settings, in any place. For
    links to the styles, see :class:`LinkedStyles`.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response: HttpResponse = self.get_response(request)
        return response


class LinkedStyles:
    """Serves the styles of the loaded components, so that pages only link to them.

    Browsers load the styles once then, and not with every page. Add it to the settings
    before a middleware that checks the login, and after ``GZipMiddleware``::

        MIDDLEWARE = [
            "django.middleware.security.SecurityMiddleware",
            "ludic.contrib.django.LinkedStyles",
            ...
        ]

    The styles have paths starting with ``/_ludic/styles/``, after the prefix of the
    application if it has one. They are compressed also without ``GZipMiddleware``, once
    for each file. A page in a ``LudicResponse`` links to them. A page created by hand,
    for example for an e-mail, still contains its styles, and so does a page with
    ``Head(styles_url="")``. See also ``ludic.styles.linked``.
    """

    sync_capable = True
    async_capable = True

    def __init__(self, get_response: Callable[[HttpRequest], Any]) -> None:
        self.get_response = get_response
        self.is_async = iscoroutinefunction(get_response)
        if self.is_async:
            markcoroutinefunction(self)
        # Django imports the views with the first request, which is too late: with
        # threads, another request could load more components in the meantime
        _ = get_resolver().url_patterns
        remember_startup_styles()

    def __call__(self, request: HttpRequest) -> Any:
        if self.is_async:
            return self._call_async(request)
        with app_serves_styles(get_script_prefix()):
            return _serve(request) or self.get_response(request)

    async def _call_async(self, request: HttpRequest) -> Any:
        with app_serves_styles(get_script_prefix()):
            return _serve(request) or await self.get_response(request)


def _serve(request: HttpRequest) -> HttpResponse | None:
    if request.method not in ("GET", "HEAD"):
        return None
    if (styles := find_styles(request.path_info)) is None:
        return None
    content, headers = styles.encode(request.headers.get("Accept-Encoding", ""))
    type_ = f"{styles.media_type}; charset=utf-8"
    return HttpResponse(content, type_, headers=headers)
